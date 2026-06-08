"""Assess whether a task can advance — custody, cue quality, platform fit."""

from __future__ import annotations

from typing import Any

from uci_common.commlink_mapping import (
    CommlinkPlatformMapping,
    comm_subsystem_blocks_strike,
    is_comm_subsystem_key,
    platform_has_usable_comms,
)
from uci_common.gw_messages import PlatformStatusReport

STRIKE_ROLES = frozenset({"STRIKE", "SEAD", "CAS", "MARITIME_STRIKE"})
ISR_ROLES = frozenset({"ISR", "ISR_COLLECTION", "RECON"})

# Semi-major axis above this (nm) blocks strike-class tasking until imagery refines Fix.
DEFAULT_MAX_STRIKE_CUE_SEMI_MAJOR_NM = 5.0
DEFAULT_MIN_STRIKE_CONFIDENCE = 0.5


def assess_platform_comm_for_role(
    platform: PlatformStatusReport | None,
    role: str,
    *,
    mapping: CommlinkPlatformMapping | None = None,
) -> list[str]:
    if platform is None:
        return []
    mapping = mapping or CommlinkPlatformMapping.load()
    if role not in mapping.strike_roles_require_comms and role not in STRIKE_ROLES:
        return []
    subs = platform.subsystems or {}
    comm_entries = {k: v for k, v in subs.items() if is_comm_subsystem_key(k)}
    if not comm_entries:
        return []
    if not platform_has_usable_comms(subs, mapping):
        return ["comm_unavailable"]
    if any(comm_subsystem_blocks_strike(v) for v in comm_entries.values()):
        return ["reservation_pending"]
    if any(v == "DEGRADED" for v in comm_entries.values()) and role in STRIKE_ROLES:
        return ["satcom_degraded"]
    return []


def assess_task_readiness(
    *,
    task: dict[str, Any],
    target_entity_id: str,
    role: str,
    entity: dict[str, Any] | None,
    cues: list[dict[str, Any]],
    entity_meta: dict[str, Any] | None = None,
    kill_chain: dict[str, Any] | None = None,
    lifecycle_state: str | None = None,
    platform: PlatformStatusReport | None = None,
    comm_mapping: CommlinkPlatformMapping | None = None,
    max_cue_semi_major_nm: float = DEFAULT_MAX_STRIKE_CUE_SEMI_MAJOR_NM,
    min_strike_confidence: float = DEFAULT_MIN_STRIKE_CONFIDENCE,
) -> tuple[list[str], bool]:
    """
    Return (blocking_reasons, is_actionable).

    ISR / imagery collection may proceed with large error ellipses; strike roles may not.
    """
    entity_meta = entity_meta or {}
    kill_chain = kill_chain or {}
    lc = lifecycle_state or task.get("lifecycle_state") or task.get("status", "NEW")

    if lc in ("EXECUTED", "COMPLETE"):
        return [], True
    if lc == "ABORTED":
        return ["aborted"], False

    blocking: list[str] = []
    task_kind = task.get("task_kind", "")
    is_isr = role in ISR_ROLES or task_kind in ISR_ROLES

    if is_isr:
        return [], True

    if role in STRIKE_ROLES or task_kind == "STRIKE":
        ent_conf = None
        if entity:
            ent_conf = entity.get("confidence")
        if ent_conf is None:
            ent_conf = entity_meta.get("confidence")
        if ent_conf is not None and float(ent_conf) < min_strike_confidence:
            blocking.append("confidence_too_low")

        if not entity and not entity_meta.get("lat"):
            pos = entity_meta.get("initialPosition") or {}
            if not pos.get("lat"):
                blocking.append("no_custody")

        target_cues = [c for c in cues if c.get("target_entity_id") == target_entity_id]
        if target_cues:
            max_major = max(float(c.get("semi_major_nm") or 0) for c in target_cues)
            if max_major > max_cue_semi_major_nm:
                blocking.append("ellipse_too_large")

        phase = kill_chain.get("phase", "Find")
        if phase in ("Find",) and "no_custody" not in blocking and not entity:
            blocking.append("kill_chain_not_fixed")

        blocking.extend(assess_platform_comm_for_role(platform, role, mapping=comm_mapping))

    return blocking, len(blocking) == 0


def queue_status(task: dict[str, Any]) -> str:
    """Human-readable queue bucket for grids and tests."""
    lc = task.get("lifecycle_state") or task.get("status", "NEW")
    reasons = task.get("blocking_reasons") or []
    if lc in ("EXECUTED", "COMPLETE"):
        return "complete"
    if lc == "ABORTED":
        return "aborted"
    if reasons or lc == "QUEUED":
        return "blocked"
    if lc in ("NEW", "ANALYZING"):
        return "pending"
    if lc in ("ASSIGNMENT", "ASSIGNED", "ACCEPTED", "IN_PROGRESS"):
        return "active"
    return "other"
