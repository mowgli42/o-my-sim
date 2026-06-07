"""Rule-only mission advisor — missed targets, ISR auto-assign, strike suggestions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from uci_common.advisor_state import AdvisorWorldState
from uci_common.fkcm import AWAITING_TASKING_SIM_MINUTES
from uci_common.task_readiness import STRIKE_ROLES, assess_task_readiness

ISR_ROLES = frozenset({"ISR", "ISR_COLLECTION", "RECON"})


@dataclass
class AdvisorAction:
    kind: str  # "assign_isr" | "suggest_strike"
    target_entity_id: str
    role: str
    priority: int
    reason: str
    rule_id: str
    target_name: str = ""
    platform_id: str = ""
    dedup_key: str = ""


def evaluate_rules(
    state: AdvisorWorldState,
    *,
    auto_isr: bool = True,
    suggest_strike: bool = True,
) -> list[AdvisorAction]:
    """Evaluate all Phase-A rules against current world state."""
    actions: list[AdvisorAction] = []

    if auto_isr:
        actions.extend(_rules_isr(state))
    if suggest_strike:
        actions.extend(_rules_strike_suggestions(state))

    out: list[AdvisorAction] = []
    for a in actions:
        key = a.dedup_key or f"{a.rule_id}:{a.target_entity_id}:{a.role}"
        if state.should_emit(key):
            out.append(a)
    return out


def _rules_isr(state: AdvisorWorldState) -> list[AdvisorAction]:
    actions: list[AdvisorAction] = []
    platform = state.pick_isr_platform() or "COAL-E3-01"

    for eid, kc in state.kill_chains.items():
        phase = kc.get("phase", "Find")
        if phase not in ("Find", "Fix"):
            continue
        if state.has_open_isr_task(eid):
            continue
        ent = state.entity_for(eid)
        name = kc.get("target_name", eid)
        actions.append(
            AdvisorAction(
                kind="assign_isr",
                target_entity_id=eid,
                role="ISR",
                priority=int(kc.get("priority", 2) if isinstance(kc.get("priority"), int) else 2),
                reason=f"Find/Fix without ISR custody — auto imagery collection on {name}",
                rule_id="isr_find_fix",
                target_name=name,
                platform_id=platform,
                dedup_key=f"isr_find_fix:{eid}",
            )
        )

    for eid, ent in state.entities.items():
        if eid in state.kill_chains:
            continue
        if not eid.startswith("HVT-") and not eid.startswith("POPUP-"):
            continue
        if ent.get("affiliation") != "OPFOR":
            continue
        kc = state.kill_chains.get(eid, {"phase": "Find", "target_name": eid})
        if kc.get("phase") not in ("Find", "Fix"):
            continue
        if state.has_open_isr_task(eid):
            continue
        if float(ent.get("confidence") or 0) >= 0.75:
            continue
        actions.append(
            AdvisorAction(
                kind="assign_isr",
                target_entity_id=eid,
                role="ISR",
                priority=2,
                reason="Low-confidence OPFOR entity — recommend ISR collection",
                rule_id="isr_low_confidence",
                target_name=kc.get("target_name", eid),
                platform_id=platform,
                dedup_key=f"isr_low_conf:{eid}",
            )
        )

    for tid, task in state.tasks.items():
        if task.get("lifecycle_state") != "QUEUED" and task.get("status") != "QUEUED":
            continue
        reasons = task.get("blocking_reasons") or []
        if "ellipse_too_large" not in reasons:
            continue
        eid = task.get("target_entity_id", "")
        if state.has_open_isr_task(eid):
            continue
        actions.append(
            AdvisorAction(
                kind="assign_isr",
                target_entity_id=eid,
                role="ISR",
                priority=1,
                reason="Strike task queued — error ellipse too large; ISR needed to refine fix",
                rule_id="isr_refine_ellipse",
                target_name=task.get("target_name", eid),
                platform_id=platform,
                dedup_key=f"isr_ellipse:{eid}",
            )
        )

    return actions


def _rules_strike_suggestions(state: AdvisorWorldState) -> list[AdvisorAction]:
    actions: list[AdvisorAction] = []
    sim = state.sim_minutes

    for eid, kc in state.kill_chains.items():
        phase = kc.get("phase", "Find")
        name = kc.get("target_name", eid)

        if eid.startswith("POPUP-") and phase == "Find":
            if not state.has_open_strike_task(eid):
                actions.append(
                    AdvisorAction(
                        kind="suggest_strike",
                        target_entity_id=eid,
                        role="STRIKE",
                        priority=1,
                        reason="Pop-up threat — no prior custody; recommend strike package after Fix",
                        rule_id="suggest_popup_strike",
                        target_name=name,
                        dedup_key=f"suggest_popup:{eid}",
                    )
                )
            continue

        if phase == "Target":
            active_id = kc.get("active_task_id", "")
            task = state.tasks.get(active_id, {})
            if task:
                assigned_at = float(task.get("assigned_at_sim", 0))
                if sim - assigned_at >= AWAITING_TASKING_SIM_MINUTES:
                    role = (task.get("role") or "STRIKE").upper()
                    actions.append(
                        AdvisorAction(
                            kind="suggest_strike",
                            target_entity_id=eid,
                            role=role,
                            priority=int(task.get("priority", 2)),
                            reason="Target phase — package assigned; confirm execution / wingman ack",
                            rule_id="suggest_awaiting_execution",
                            target_name=name,
                            dedup_key=f"suggest_exec:{eid}:{role}",
                        )
                    )

        if phase in ("Fix", "Track") and not state.has_open_strike_task(eid):
            ent = state.entity_for(eid)
            cues = [c for c in state.cues if c.get("target_entity_id") == eid]
            blocking, actionable = assess_task_readiness(
                task={"role": "STRIKE"},
                target_entity_id=eid,
                role="STRIKE",
                entity=ent,
                cues=cues,
                kill_chain=kc,
            )
            if actionable:
                preferred = _preferred_strike_role(eid, kc)
                actions.append(
                    AdvisorAction(
                        kind="suggest_strike",
                        target_entity_id=eid,
                        role=preferred,
                        priority=2,
                        reason=f"Actionable target in {phase} — no strike task queued",
                        rule_id="suggest_strike_ready",
                        target_name=name,
                        dedup_key=f"suggest_ready:{eid}:{preferred}",
                    )
                )
            elif "ellipse_too_large" in blocking:
                actions.append(
                    AdvisorAction(
                        kind="suggest_strike",
                        target_entity_id=eid,
                        role="STRIKE",
                        priority=2,
                        reason="Strike not actionable until ISR refines large error ellipse",
                        rule_id="suggest_strike_deferred",
                        target_name=name,
                        dedup_key=f"suggest_defer:{eid}",
                    )
                )

    return actions


def _preferred_strike_role(entity_id: str, kc: dict[str, Any]) -> str:
    notes = (kc.get("notes") or "").upper()
    if "NAV" in entity_id or "FAC" in notes or "MARITIME" in notes:
        return "MARITIME_STRIKE"
    if "SA6" in entity_id or "SAM" in notes or "SEAD" in notes:
        return "SEAD"
    if "ARMOR" in entity_id or "CAS" in notes:
        return "CAS"
    if "SCUD" in entity_id:
        return "STRIKE"
    return "STRIKE"


def action_to_isr_task_dict(action: AdvisorAction, sim_minutes: float) -> dict[str, Any]:
    task_id = f"ADV-ISR-{action.target_entity_id}-{uuid4().hex[:6].upper()}"
    return {
        "task_id": task_id,
        "target_entity_id": action.target_entity_id,
        "target_name": action.target_name,
        "assigned_platform_id": action.platform_id,
        "role": "ISR",
        "task_kind": "ISR_COLLECTION",
        "priority": action.priority,
        "status": "ASSIGNED",
        "lifecycle_state": "ASSIGNMENT",
        "assigned_at_sim": sim_minutes,
        "notes": action.reason,
        "proposed_by": "mission-advisor",
    }


def action_to_suggestion_dict(action: AdvisorAction, sim_minutes: float) -> dict[str, Any]:
    return {
        "suggestion_id": f"ADV-SUG-{uuid4().hex[:8].upper()}",
        "target_entity_id": action.target_entity_id,
        "target_name": action.target_name,
        "suggested_role": action.role,
        "priority": action.priority,
        "reason": action.reason,
        "rule_id": action.rule_id,
        "requires_approval": True,
        "sim_minutes": sim_minutes,
    }
