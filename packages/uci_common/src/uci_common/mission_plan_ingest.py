"""Persist MissionPlan / RoutePlan and apply published waypoints to the sim.

JSON companion ``o-my.mission-plan.routes/v1`` is valid until XML MissionPlan
ingest is authoritative. Never invent ``PROX-*`` waypoint names.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROUTES_V1_SCHEMA = "o-my.mission-plan.routes/v1"


@dataclass
class IngestedWaypoint:
    name: str
    latitude: float
    longitude: float
    altitude_feet: float = 20000.0
    associated_task_id: str = ""


@dataclass
class IngestedRoutePlan:
    route_plan_id: str
    platform_id: str
    route_name: str
    pattern: str = "transit"
    waypoints: list[IngestedWaypoint] = field(default_factory=list)
    speed_kts: float = 420.0
    leg_minutes: float = 25.0
    callsign: str = ""
    aircraft_type: str = ""
    assigned_task_ids: list[str] = field(default_factory=list)


@dataclass
class IngestedTask:
    task_id: str
    target_entity_id: str
    assigned_platform_id: str
    role: str = ""
    priority: int = 3
    latitude: float = 0.0
    longitude: float = 0.0


@dataclass
class PersistedMissionPlan:
    mission_plan_id: str
    system_id: str = ""
    scenario_id: str = ""
    route_plans: dict[str, IngestedRoutePlan] = field(default_factory=dict)
    tasks: dict[str, IngestedTask] = field(default_factory=dict)
    route_plan_ids: list[str] = field(default_factory=list)
    task_plan_ids: list[str] = field(default_factory=list)
    threat_entity_ids: list[str] = field(default_factory=list)
    activated: bool = False
    activated_at_sim_minutes: float = 0.0
    in_mission_retask: bool = False
    platform_execution_state: dict[str, str] = field(default_factory=dict)
    route_plan_versions: dict[str, int] = field(default_factory=dict)
    cancelled_task_ids: set[str] = field(default_factory=set)


def _waypoint_from_dict(wp: dict[str, Any]) -> IngestedWaypoint:
    name = str(wp.get("name") or wp.get("Name") or wp.get("id") or wp.get("Id") or "")
    if not name:
        raise ValueError("Waypoint missing published name/id")
    # Published names only — never mint PROX-* (or any) fix names here.
    return IngestedWaypoint(
        name=name,
        latitude=float(wp.get("lat", wp.get("Latitude", 0))),
        longitude=float(wp.get("lon", wp.get("Longitude", 0))),
        altitude_feet=float(wp.get("altitudeFeet", wp.get("AltitudeFeet", wp.get("alt", 20000)))),
        associated_task_id=str(wp.get("associated_task_id") or wp.get("AssociatedTaskID") or ""),
    )


def route_plan_to_scenario_route(rp: IngestedRoutePlan) -> dict[str, Any]:
    """Map an ingested RoutePlan to the scenario ``route`` shape used by platform_routes."""
    if not rp.waypoints:
        raise ValueError(f"RoutePlan {rp.route_plan_id} has no waypoints")
    for wp in rp.waypoints:
        if not wp.name:
            raise ValueError("Waypoint missing published name")
    alt = rp.waypoints[0].altitude_feet
    return {
        "pattern": rp.pattern or "transit",
        "name": rp.route_name,
        "altitudeFeet": alt,
        "speedKts": rp.speed_kts,
        "legMinutes": rp.leg_minutes,
        "loop": False,
        "waypoints": [
            {
                "name": wp.name,
                "lat": wp.latitude,
                "lon": wp.longitude,
                "altitudeFeet": wp.altitude_feet,
                "associatedTaskId": wp.associated_task_id,
            }
            for wp in rp.waypoints
        ],
    }


class MissionPlanStore:
    """In-memory MissionPlan persistence for the publisher stack."""

    def __init__(self) -> None:
        self._plans: dict[str, PersistedMissionPlan] = {}
        self._active_id: str = ""

    @property
    def active(self) -> PersistedMissionPlan | None:
        if not self._active_id:
            return None
        return self._plans.get(self._active_id)

    def get(self, mission_plan_id: str) -> PersistedMissionPlan | None:
        return self._plans.get(mission_plan_id)

    def clear(self) -> None:
        self._plans.clear()
        self._active_id = ""

    def ingest_routes_v1(self, bundle: dict[str, Any], *, activate: bool = True) -> PersistedMissionPlan:
        schema = bundle.get("schema", "")
        if schema and schema != ROUTES_V1_SCHEMA:
            raise ValueError(f"Unsupported routes schema: {schema}")

        mission_plan_id = str(
            bundle.get("mission_plan_id")
            or bundle.get("MissionPlanID")
            or bundle.get("missionPlanId")
            or ""
        )
        scenario_id = str(bundle.get("scenario_id") or bundle.get("scenarioId") or "")
        if not mission_plan_id:
            if not scenario_id:
                raise ValueError("routes/v1 bundle requires mission_plan_id or scenario_id")
            mission_plan_id = f"MP-{scenario_id}"

        plan = PersistedMissionPlan(
            mission_plan_id=mission_plan_id,
            system_id=str(bundle.get("system_id") or bundle.get("SystemID") or "o-my-mission-plan"),
            scenario_id=scenario_id,
            threat_entity_ids=[str(x) for x in (bundle.get("threat_entity_ids") or bundle.get("ThreatEntityID") or [])],
        )

        for rec in bundle.get("routes") or []:
            if rec.get("status") == "NO-GO":
                continue
            launch = rec.get("launch") or {}
            if launch.get("publish") is False:
                continue
            platform_id = str(rec.get("aircraft_id") or rec.get("platform_id") or rec.get("PlatformID") or "")
            if not platform_id:
                continue
            wps = [_waypoint_from_dict(wp) for wp in (rec.get("waypoints") or [])]
            if not wps:
                continue
            route_name = str(rec.get("route_name") or rec.get("RouteName") or f"ROUTE-{platform_id}")
            route_plan_id = str(rec.get("route_plan_id") or rec.get("RoutePlanID") or f"RP-{platform_id}")
            rp = IngestedRoutePlan(
                route_plan_id=route_plan_id,
                platform_id=platform_id,
                route_name=route_name,
                pattern=str(rec.get("pattern") or "transit"),
                waypoints=wps,
                speed_kts=float(rec.get("speed_kts") or rec.get("speedKts") or 420),
                leg_minutes=float(rec.get("leg_minutes") or rec.get("legMinutes") or 25),
                callsign=str(rec.get("callsign") or ""),
                aircraft_type=str(rec.get("aircraft_type") or ""),
                assigned_task_ids=[str(t) for t in (rec.get("assigned_task_ids") or [])],
            )
            plan.route_plans[platform_id] = rp
            plan.route_plan_ids.append(route_plan_id)
            plan.route_plan_versions[platform_id] = 1

        for raw in bundle.get("tasks") or []:
            task = IngestedTask(
                task_id=str(raw.get("task_id") or raw.get("TaskID") or ""),
                target_entity_id=str(raw.get("target_entity_id") or raw.get("TargetEntityID") or ""),
                assigned_platform_id=str(
                    raw.get("assigned_platform_id") or raw.get("AssignedPlatformID") or ""
                ),
                role=str(raw.get("role") or raw.get("Role") or ""),
                priority=int(raw.get("priority") or raw.get("Priority") or 3),
                latitude=float(raw.get("lat") or raw.get("Latitude") or 0),
                longitude=float(raw.get("lon") or raw.get("Longitude") or 0),
            )
            if not task.task_id:
                continue
            plan.tasks[task.task_id] = task
            if task.task_id not in plan.task_plan_ids:
                plan.task_plan_ids.append(task.task_id)

        self._plans[mission_plan_id] = plan
        if activate:
            plan.activated = True
            self._active_id = mission_plan_id
        return plan

    def ingest_route_plan_dict(self, raw: dict[str, Any], *, mission_plan_id: str = "") -> IngestedRoutePlan:
        """Persist a single RoutePlan-shaped dict (bus or XML-mapped)."""
        platform_id = str(raw.get("platform_id") or raw.get("PlatformID") or "")
        route_plan_id = str(raw.get("route_plan_id") or raw.get("RoutePlanID") or f"RP-{platform_id}")
        route_name = str(raw.get("route_name") or raw.get("RouteName") or route_plan_id)
        wps_raw = raw.get("waypoints") or raw.get("Waypoint") or []
        waypoints = [_waypoint_from_dict(wp if isinstance(wp, dict) else {}) for wp in wps_raw]
        rp = IngestedRoutePlan(
            route_plan_id=route_plan_id,
            platform_id=platform_id,
            route_name=route_name,
            pattern=str(raw.get("pattern") or raw.get("Pattern") or "transit"),
            waypoints=waypoints,
            speed_kts=float(raw.get("speed_kts") or raw.get("SpeedKts") or 420),
            leg_minutes=float(raw.get("leg_minutes") or raw.get("LegMinutes") or 25),
        )
        mp_id = mission_plan_id or self._active_id
        if not mp_id:
            mp_id = str(raw.get("mission_plan_id") or raw.get("MissionPlanID") or "MP-UNKNOWN")
            self._plans.setdefault(
                mp_id,
                PersistedMissionPlan(mission_plan_id=mp_id, activated=True),
            )
            self._active_id = mp_id
        plan = self._plans[mp_id]
        plan.route_plans[platform_id] = rp
        if route_plan_id not in plan.route_plan_ids:
            plan.route_plan_ids.append(route_plan_id)
        return rp

    def load_routes_file(self, path: str | Path, *, activate: bool = True) -> PersistedMissionPlan:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return self.ingest_routes_v1(data, activate=activate)

    def apply_to_scenario(
        self,
        scenario: dict[str, Any],
        *,
        mission_plan_id: str = "",
        start_sim_minutes: float | None = None,
    ) -> list[str]:
        """Overwrite matching coalition platform routes with ingested transit waypoints.

        Returns platform IDs that were updated. Does not invent platforms or PROX-* fixes.
        """
        plan = self.get(mission_plan_id) if mission_plan_id else self.active
        if plan is None:
            return []

        by_id = {p["platformId"]: p for p in scenario.get("coalitionPlatforms", [])}
        by_callsign = {
            str(p.get("callsign", "")).upper(): p for p in scenario.get("coalitionPlatforms", []) if p.get("callsign")
        }
        epoch = (
            float(start_sim_minutes)
            if start_sim_minutes is not None
            else float(plan.activated_at_sim_minutes)
        )
        updated: list[str] = []
        for platform_id, rp in plan.route_plans.items():
            plat = by_id.get(platform_id)
            if plat is None and rp.callsign:
                plat = by_callsign.get(rp.callsign.upper())
            if plat is None:
                continue
            route = route_plan_to_scenario_route(rp)
            route["startSimMinutes"] = epoch
            plat["route"] = route
            if plan.activated:
                plat["missionPlanId"] = plan.mission_plan_id
            else:
                plat.pop("missionPlanId", None)
            updated.append(plat["platformId"])
        return updated

    def handle_activation(
        self,
        mission_plan_id: str,
        command: str,
        *,
        sim_minutes: float = 0.0,
    ):
        """Process ACTIVATE/DEACTIVATE. Always returns an ActivationStatus (Command-2)."""
        from uci_common.mission_plan_messages import MissionPlanActivationStatus

        cmd = (command or "ACTIVATE").strip().upper()
        plan = self.get(mission_plan_id)

        if cmd == "ACTIVATE":
            if plan is None:
                return MissionPlanActivationStatus(
                    mission_plan_id=mission_plan_id or "UNKNOWN",
                    accepted=False,
                    state="REJECTED",
                    reason="MissionPlan not found",
                    correlation_id=mission_plan_id,
                )
            if not plan.route_plans:
                return MissionPlanActivationStatus(
                    mission_plan_id=mission_plan_id,
                    accepted=False,
                    state="REJECTED",
                    reason="MissionPlan has no RoutePlans",
                    correlation_id=mission_plan_id,
                )
            plan.activated = True
            plan.activated_at_sim_minutes = float(sim_minutes)
            plan.in_mission_retask = False
            plan.platform_execution_state = {pid: "EXECUTING" for pid in plan.route_plans}
            self._active_id = mission_plan_id
            return MissionPlanActivationStatus(
                mission_plan_id=mission_plan_id,
                accepted=True,
                state="EXECUTING",
                correlation_id=mission_plan_id,
            )

        if cmd == "DEACTIVATE":
            if plan is None:
                return MissionPlanActivationStatus(
                    mission_plan_id=mission_plan_id or "UNKNOWN",
                    accepted=False,
                    state="REJECTED",
                    reason="MissionPlan not found",
                    correlation_id=mission_plan_id,
                )
            plan.activated = False
            for pid in list(plan.platform_execution_state):
                plan.platform_execution_state[pid] = "ABORTED"
            if self._active_id == mission_plan_id:
                self._active_id = ""
            return MissionPlanActivationStatus(
                mission_plan_id=mission_plan_id,
                accepted=True,
                state="EXECUTING",
                reason="DEACTIVATED",
                correlation_id=mission_plan_id,
            )

        return MissionPlanActivationStatus(
            mission_plan_id=mission_plan_id or "UNKNOWN",
            accepted=False,
            state="REJECTED",
            reason=f"Unknown command: {command}",
            correlation_id=mission_plan_id,
        )

    def route_duration_minutes(self, platform_id: str, *, mission_plan_id: str = "") -> float:
        plan = self.get(mission_plan_id) if mission_plan_id else self.active
        if plan is None:
            return 0.0
        rp = plan.route_plans.get(platform_id)
        if rp is None or len(rp.waypoints) < 2:
            return 0.0
        return (len(rp.waypoints) - 1) * rp.leg_minutes

    def coarse_execution_statuses(self, sim_minutes: float):
        """Per-platform coarse EXECUTING/COMPLETE/ABORTED (deviation scoring is o-my)."""
        from uci_common.mission_plan_messages import MissionPlanExecutionStatus

        plan = self.active
        if plan is None or not plan.activated:
            # Still emit ABORTED for recently deactivated platforms if tracked on last plan
            return []

        out: list[MissionPlanExecutionStatus] = []
        elapsed = max(0.0, float(sim_minutes) - float(plan.activated_at_sim_minutes))
        for platform_id, rp in plan.route_plans.items():
            prior = plan.platform_execution_state.get(platform_id, "EXECUTING")
            if prior == "ABORTED":
                state = "ABORTED"
            else:
                duration = max(0.0, (len(rp.waypoints) - 1) * rp.leg_minutes)
                state = "COMPLETE" if duration > 0 and elapsed >= duration else "EXECUTING"
            plan.platform_execution_state[platform_id] = state
            out.append(
                MissionPlanExecutionStatus(
                    mission_plan_id=plan.mission_plan_id,
                    platform_id=platform_id,
                    state=state,
                    in_mission_retask=plan.in_mission_retask,
                    deviation_severity="NONE",
                    correlation_id=plan.mission_plan_id,
                )
            )
        return out

    def mission_plan_id_for(self, platform_id: str) -> str:
        plan = self.active
        if plan is None:
            return ""
        if platform_id in plan.route_plans and plan.activated:
            return plan.mission_plan_id
        return ""

    def route_name_for(self, platform_id: str) -> str:
        plan = self.active
        if plan is None or not plan.activated:
            return ""
        rp = plan.route_plans.get(platform_id)
        return rp.route_name if rp else ""

    def target_entity_id(self, task_id: str) -> str:
        plan = self.active
        if plan is None:
            return ""
        task = plan.tasks.get(task_id)
        return task.target_entity_id if task else ""

    def handle_task_command(self, cmd) -> tuple:
        """Persist in-mission TaskCommand without rewriting RoutePlan. Returns (TaskStatusMsg, plan)."""
        from uci_common.gw_messages import TaskStatusMsg

        mp_id = cmd.mission_plan_id or self._active_id
        plan = self.get(mp_id) if mp_id else self.active
        if plan is None:
            return (
                TaskStatusMsg(
                    task_id=cmd.task_id,
                    status="ABORTED",
                    reason="MissionPlan not found",
                    platform_id=cmd.platform_id,
                    mission_plan_id=mp_id or "",
                ),
                None,
            )

        # Do not silently rewrite RoutePlan — only add/replace the task record.
        plan.tasks[cmd.task_id] = IngestedTask(
            task_id=cmd.task_id,
            target_entity_id=cmd.target_entity_id,
            assigned_platform_id=cmd.platform_id,
            role=cmd.role,
            latitude=float(cmd.latitude or 0),
            longitude=float(cmd.longitude or 0),
        )
        if cmd.task_id not in plan.task_plan_ids:
            plan.task_plan_ids.append(cmd.task_id)
        plan.cancelled_task_ids.discard(cmd.task_id)
        plan.in_mission_retask = True
        return (
            TaskStatusMsg(
                task_id=cmd.task_id,
                status="IN_PROGRESS",
                reason=cmd.reason or "TaskCommand accepted",
                platform_id=cmd.platform_id,
                mission_plan_id=plan.mission_plan_id,
            ),
            plan,
        )

    def handle_task_cancel(self, cmd):
        from uci_common.mission_plan_messages import TaskCancelCommandStatus

        mp_id = cmd.mission_plan_id or self._active_id
        plan = self.get(mp_id) if mp_id else self.active
        if plan is None:
            return TaskCancelCommandStatus(
                command_id=cmd.command_id,
                task_id=cmd.task_id,
                accepted=False,
                reason="MissionPlan not found",
                mission_plan_id=mp_id or "",
                correlation_id=mp_id or cmd.command_id,
            )
        plan.cancelled_task_ids.add(cmd.task_id)
        plan.in_mission_retask = True
        return TaskCancelCommandStatus(
            command_id=cmd.command_id,
            task_id=cmd.task_id,
            accepted=True,
            reason=cmd.reason or "cancelled",
            mission_plan_id=plan.mission_plan_id,
            correlation_id=plan.mission_plan_id,
        )

    def handle_route_modification(self, req):
        """Replace platform RoutePlan with a new version. Returns (status, new IngestedRoutePlan|None)."""
        from uci_common.mission_plan_messages import RouteModificationRequestStatus

        plan = self.get(req.mission_plan_id)
        if plan is None:
            return (
                RouteModificationRequestStatus(
                    request_id=req.request_id,
                    mission_plan_id=req.mission_plan_id,
                    platform_id=req.platform_id,
                    accepted=False,
                    reason="MissionPlan not found",
                    correlation_id=req.mission_plan_id,
                ),
                None,
            )
        if not req.waypoints:
            return (
                RouteModificationRequestStatus(
                    request_id=req.request_id,
                    mission_plan_id=req.mission_plan_id,
                    platform_id=req.platform_id,
                    accepted=False,
                    reason="RouteModificationRequest missing waypoints",
                    correlation_id=req.mission_plan_id,
                ),
                None,
            )

        prior = plan.route_plans.get(req.platform_id)
        base_id = req.route_plan_id or (prior.route_plan_id if prior else f"RP-{req.platform_id}")
        root_id = base_id.rsplit("-v", 1)[0] if "-v" in base_id else base_id
        version = plan.route_plan_versions.get(req.platform_id, 1) + 1
        plan.route_plan_versions[req.platform_id] = version
        new_id = f"{root_id}-v{version}"

        waypoints = [
            IngestedWaypoint(
                name=str(wp.get("name") or wp.get("id") or f"WP-{i}"),
                latitude=float(wp.get("lat", wp.get("Latitude", 0))),
                longitude=float(wp.get("lon", wp.get("Longitude", 0))),
                altitude_feet=float(wp.get("altitudeFeet", wp.get("AltitudeFeet", 20000))),
            )
            for i, wp in enumerate(req.waypoints)
        ]
        route_name = req.route_name or (prior.route_name if prior else f"ROUTE-{req.platform_id}")
        new_rp = IngestedRoutePlan(
            route_plan_id=new_id,
            platform_id=req.platform_id,
            route_name=route_name,
            pattern="transit",
            waypoints=waypoints,
            speed_kts=prior.speed_kts if prior else 420.0,
            leg_minutes=prior.leg_minutes if prior else 25.0,
            callsign=prior.callsign if prior else "",
            aircraft_type=prior.aircraft_type if prior else "",
            assigned_task_ids=list(prior.assigned_task_ids) if prior else [],
        )
        plan.route_plans[req.platform_id] = new_rp
        if new_id not in plan.route_plan_ids:
            plan.route_plan_ids.append(new_id)
        plan.in_mission_retask = True

        status = RouteModificationRequestStatus(
            request_id=req.request_id,
            mission_plan_id=plan.mission_plan_id,
            platform_id=req.platform_id,
            accepted=True,
            new_route_plan_id=new_id,
            route_plan_version=version,
            correlation_id=plan.mission_plan_id,
        )
        return status, new_rp


_STORE: MissionPlanStore | None = None


def get_mission_plan_store() -> MissionPlanStore:
    global _STORE
    if _STORE is None:
        _STORE = MissionPlanStore()
    return _STORE
