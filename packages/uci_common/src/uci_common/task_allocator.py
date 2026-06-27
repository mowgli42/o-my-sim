"""Task allocation — platform proximity + capability matching (FOLLOW_ON §5)."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Callable
from uuid import uuid4

from uci_common.gw_messages import (
    PlatformStatusReport,
    TaskAllocation,
    TaskStatusMsg,
    build_task_status_xml,
    build_task_xml,
)
from uci_common.commlink_mapping import CommlinkPlatformMapping
from uci_common.task_allocation_core import select_best_platform
from uci_common.task_readiness import STRIKE_ROLES, assess_platform_comm_for_role, assess_task_readiness
from uci_common.tst_policy import (
    enrich_task_tst_fields,
    promote_tst,
    resolve_role_for_target,
    seed_entity_meta_from_hvts,
    tst_state,
)
from uci_common.topics import TOPIC_TASK, TOPIC_TASK_STATUS

ROLE_CAPABILITIES: dict[str, set[str]] = {
    "CAP": {"CAP", "AIR_SUPERIORITY"},
    "SEAD": {"SEAD", "STRIKE"},
    "STRIKE": {"STRIKE", "MARITIME_STRIKE", "DEEP_STRIKE"},
    "DEEP_STRIKE": {"STRIKE", "DEEP_STRIKE"},
    "STRATEGIC_BOMB": {"STRIKE", "DEEP_STRIKE"},
    "STEALTH_STRIKE": {"STRIKE", "DEEP_STRIKE"},
    "CAS": {"CAS", "ARMOR_KILL"},
    "MARITIME_STRIKE": {"STRIKE", "MARITIME_STRIKE"},
    "ISR": {"ISR", "TRACK_FEED", "RECON"},
    "ISR_COLLECTION": {"ISR", "TRACK_FEED", "RECON"},
    "RECON": {"ISR", "TRACK_FEED"},
    "EW_SUPPORT": {"EW_SUPPORT"},
    "TANKER": {"TRACK_FEED"},
}

PublishFn = Callable[[str, str], None]


@dataclass
class TaskAllocatorState:
    tasks: dict[str, dict[str, Any]] = field(default_factory=dict)
    platforms: dict[str, PlatformStatusReport] = field(default_factory=dict)
    entities: dict[str, dict[str, Any]] = field(default_factory=dict)
    positions: dict[str, dict[str, float]] = field(default_factory=dict)
    cues: list[dict[str, Any]] = field(default_factory=list)
    entity_meta: dict[str, dict[str, Any]] = field(default_factory=dict)
    kill_chains: dict[str, dict[str, Any]] = field(default_factory=dict)
    sim_minutes: float = 0.0


class TaskAllocator:
    def __init__(
        self,
        scenario: dict[str, Any],
        *,
        publish: PublishFn | None = None,
        on_assigned: Callable[[str, str, str], None] | None = None,
    ) -> None:
        self._scenario = scenario
        self._publish = publish or (lambda _t, _x: None)
        self._on_assigned = on_assigned
        self._task_defaults = scenario.get("taskAllocationDefaults", {})
        self._hvt_by_id = {h["entityId"]: h for h in scenario.get("highValueTargets", [])}
        self._comm_mapping = CommlinkPlatformMapping.load()
        self.state = TaskAllocatorState()
        self.state.entity_meta = seed_entity_meta_from_hvts(scenario.get("highValueTargets", []))
        self._lock = threading.Lock()

    def set_sim_minutes(self, minutes: float) -> None:
        self.state.sim_minutes = minutes

    def update_platform(self, ps: PlatformStatusReport) -> None:
        self.state.platforms[ps.platform_id] = ps
        self.state.positions[ps.platform_id] = {"lat": ps.latitude, "lon": ps.longitude, "alt": 0}

    def update_entity(self, entity_id: str, ent: dict[str, Any]) -> None:
        self.state.entities[entity_id] = ent
        self.state.positions[entity_id] = {
            "lat": float(ent.get("latitude", 0)),
            "lon": float(ent.get("longitude", 0)),
            "alt": float(ent.get("altitude_feet", 0)),
        }

    def update_kill_chain(self, kc: dict[str, Any]) -> None:
        self.state.kill_chains[kc["target_entity_id"]] = kc

    def add_cue(self, cue: dict[str, Any]) -> None:
        self.state.cues.append(cue)
        if len(self.state.cues) > 25:
            self.state.cues.pop(0)

    def promote_time_sensitive(self, entity_id: str, *, trigger: str = "", window_minutes: float | None = None) -> None:
        hvt = self._hvt_by_id.get(entity_id)
        promote_tst(
            self.state.entity_meta,
            entity_id,
            sim_minutes=self.state.sim_minutes,
            window_minutes=window_minutes,
            trigger=trigger,
            hvt=hvt,
        )

    def request_task(self, target_entity_id: str, role: str, priority: int = 2) -> str:
        hvt = self._hvt_by_id.get(target_entity_id)
        meta = self.state.entity_meta.get(target_entity_id, {})
        role = resolve_role_for_target(requested_role=role, hvt=hvt, entity_meta=meta)
        tst = tst_state(meta, self.state.sim_minutes)
        if tst["is_time_sensitive"] or (hvt and hvt.get("timeSensitive")):
            priority = min(priority, 1)
        task_id = f"TSK-{uuid4().hex[:8].upper()}"
        target_name = hvt.get("name", target_entity_id) if hvt else target_entity_id
        with self._lock:
            self.state.tasks[task_id] = enrich_task_tst_fields(
                {
                "task_id": task_id,
                "target_entity_id": target_entity_id,
                "target_name": target_name,
                "assigned_platform_id": "",
                "role": role,
                "priority": priority,
                "status": "NEW",
                "lifecycle_state": "NEW",
                "lifecycle_history": [
                    {"state": "NEW", "sim_minutes": self.state.sim_minutes, "note": "CAOC task request"}
                ],
                "assigned_at_sim": self.state.sim_minutes,
                "cost_nm": 0,
                "notes": "Analyzing asset availability",
            },
                entity_meta=meta,
                sim_minutes=self.state.sim_minutes,
                hvt=hvt,
            )
        threading.Timer(0.4, lambda: self._finish_allocate(task_id, target_entity_id, role, priority)).start()
        return task_id

    def ingest_task(self, alloc: TaskAllocation) -> None:
        """External task (e.g. advisor ISR) — merge without re-publish."""
        hvt = self._hvt_by_id.get(alloc.target_entity_id)
        with self._lock:
            if alloc.task_id in self.state.tasks:
                return
            self.state.tasks[alloc.task_id] = {
                "task_id": alloc.task_id,
                "target_entity_id": alloc.target_entity_id,
                "target_name": hvt.get("name", alloc.target_entity_id) if hvt else alloc.target_entity_id,
                "assigned_platform_id": alloc.assigned_platform_id,
                "role": alloc.role,
                "priority": alloc.priority,
                "status": "ASSIGNED",
                "lifecycle_state": "ASSIGNMENT",
                "proposed_by": "external",
            }

    def ingest_task_status(self, ts: TaskStatusMsg) -> None:
        with self._lock:
            t = self.state.tasks.get(ts.task_id)
            if not t:
                return
            t["status"] = ts.status

    def _finish_allocate(self, task_id: str, target_entity_id: str, role: str, priority: int) -> None:
        with self._lock:
            pending = self.state.tasks.get(task_id)
            if not pending or pending.get("lifecycle_state") not in ("NEW", "ANALYZING"):
                return
            pending["lifecycle_state"] = "ANALYZING"
            pending["status"] = "ANALYZING"

        ent_dict = self.state.entities.get(target_entity_id)
        kc_dict = self.state.kill_chains.get(target_entity_id, {})
        reasons, actionable = assess_task_readiness(
            task=pending,
            target_entity_id=target_entity_id,
            role=role,
            entity=ent_dict,
            cues=list(self.state.cues),
            entity_meta=self.state.entity_meta.get(target_entity_id, {}),
            kill_chain=kc_dict,
        )
        if not actionable:
            with self._lock:
                t = self.state.tasks.get(task_id)
                if t:
                    t["lifecycle_state"] = "QUEUED"
                    t["status"] = "QUEUED"
                    t["blocking_reasons"] = reasons
                    t["is_actionable"] = False
                    t["notes"] = "Queued: " + ", ".join(reasons)
            return

        pos = self.state.positions.get(target_entity_id)
        if not pos:
            meta = self.state.entity_meta.get(target_entity_id, {})
            ip = meta.get("initialPosition") or {}
            pos = {"lat": ip.get("lat", 29.5), "lon": ip.get("lon", 47.5)}
        hvt = self._hvt_by_id.get(target_entity_id)
        target_type = str(
            self.state.entity_meta.get(target_entity_id, {}).get("target_type")
            or (hvt.get("type") if hvt else "")
        )
        best_pid, best_cost, comm_capable_candidates, _reject = select_best_platform(
            scenario=self._scenario,
            platforms=self.state.platforms,
            target_position=pos,
            role=role,
            target_type=target_type,
            entity_meta=self.state.entity_meta.get(target_entity_id),
            sim_minutes=self.state.sim_minutes,
            task_defaults=self._task_defaults,
            comm_mapping=self._comm_mapping,
        )

        if not best_pid:
            with self._lock:
                t = self.state.tasks.get(task_id)
                if t:
                    if comm_capable_candidates == 0 and role in self._comm_mapping.strike_roles_require_comms:
                        t["lifecycle_state"] = "QUEUED"
                        t["status"] = "QUEUED"
                        t["blocking_reasons"] = ["comm_unavailable"]
                        t["is_actionable"] = False
                        t["notes"] = "Queued: comm_unavailable"
                    else:
                        t["lifecycle_state"] = "ABORTED"
                        t["status"] = "ABORTED"
                        t["notes"] = "No suitable platform in range"
            return

        with self._lock:
            t = self.state.tasks[task_id]
            t["assigned_platform_id"] = best_pid
            t["status"] = "ASSIGNED"
            t["lifecycle_state"] = "ASSIGNMENT"
            t["cost_nm"] = round(best_cost, 1)
            t["notes"] = f"Allocated {role} → {best_pid}"
            t["is_actionable"] = True
            t["blocking_reasons"] = []
            hvt = self._hvt_by_id.get(target_entity_id)
            enriched = enrich_task_tst_fields(
                t,
                entity_meta=self.state.entity_meta.get(target_entity_id),
                sim_minutes=self.state.sim_minutes,
                hvt=hvt,
            )
            self.state.tasks[task_id] = enriched

        alloc = TaskAllocation(
            task_id=task_id,
            target_entity_id=target_entity_id,
            assigned_platform_id=best_pid,
            role=role,
            priority=priority,
        )
        self._publish(TOPIC_TASK, build_task_xml(alloc))
        self._publish(
            TOPIC_TASK_STATUS,
            build_task_status_xml(
                TaskStatusMsg(task_id=task_id, status="ASSIGNED", reason=f"Allocated at T+{self.state.sim_minutes:.0f}")
            ),
        )
        if self._on_assigned:
            self._on_assigned(task_id, target_entity_id, best_pid)
        threading.Timer(8.0, lambda: self._advance(task_id)).start()

    def _advance(self, task_id: str) -> None:
        with self._lock:
            t = self.state.tasks.get(task_id)
            if not t or t.get("lifecycle_state") == "EXECUTED":
                return
            t["status"] = "IN_PROGRESS"
            t["lifecycle_state"] = "ACCEPTED"
        self._publish(
            TOPIC_TASK_STATUS,
            build_task_status_xml(TaskStatusMsg(task_id=task_id, status="IN_PROGRESS", reason="Wingman ack")),
        )
        threading.Timer(10.0, lambda: self._complete(task_id)).start()

    def _complete(self, task_id: str) -> None:
        with self._lock:
            t = self.state.tasks.get(task_id)
            if not t:
                return
            t["status"] = "COMPLETE"
            t["lifecycle_state"] = "EXECUTED"
            t["bda_result"] = "Destroyed"
        self._publish(
            TOPIC_TASK_STATUS,
            build_task_status_xml(
                TaskStatusMsg(task_id=task_id, status="COMPLETE", reason="BDA: objective destroyed (sim)")
            ),
        )
