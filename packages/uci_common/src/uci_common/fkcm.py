"""F2T2EA Kill Chain Management (FKCM) target view model — per Open Arsenal FKCM spec."""

from __future__ import annotations

from typing import Any

F2T2EA_PHASES = ["Find", "Fix", "Track", "Target", "Engage", "Assess"]

PHASE_COLORS = {
    "Find": "#3b82f6",
    "Fix": "#eab308",
    "Track": "#22c55e",
    "Target": "#f97316",
    "Engage": "#ef4444",
    "Assess": "#a855f7",
}

STALE_SIM_MINUTES = 10.0
RECENT_SIM_MINUTES = 0.5
AWAITING_TASKING_SIM_MINUTES = 3.0


def build_fkcm_targets(
    *,
    sim_minutes: float,
    kill_chains: list[dict[str, Any]],
    entities: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    hvt_lookup: dict[str, dict[str, Any]] | None = None,
    entity_meta: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Merge kill-chain state, entities, and tasks into FKCM datagrid rows."""
    hvt_lookup = hvt_lookup or {}
    entity_meta = entity_meta or {}
    entity_by_id = {e["entity_id"]: e for e in entities}
    tasks_by_target: dict[str, list[dict[str, Any]]] = {}
    for t in tasks:
        eid = t.get("target_entity_id", "")
        tasks_by_target.setdefault(eid, []).append(t)

    rows: list[dict[str, Any]] = []
    seen: set[str] = set()

    for kc in kill_chains:
        eid = kc.get("target_entity_id", "")
        if not eid:
            continue
        seen.add(eid)
        rows.append(_row_for_target(eid, kc, entity_by_id, tasks_by_target, hvt_lookup, entity_meta, sim_minutes))

    # OPFOR entities with kill-chain drivers not yet in kill_chains list
    for eid, ent in entity_by_id.items():
        if eid in seen or ent.get("affiliation") != "OPFOR":
            continue
        if eid.startswith("HVT-") or eid in hvt_lookup:
            kc = {
                "target_entity_id": eid,
                "target_name": hvt_lookup.get(eid, {}).get("name", eid),
                "phase": "Find",
                "active_task_id": "",
                "notes": "Track custody establishing",
            }
            rows.append(_row_for_target(eid, kc, entity_by_id, tasks_by_target, hvt_lookup, entity_meta, sim_minutes))

    rows.sort(key=lambda r: (r.get("priority", 99), r.get("target_name", "")))
    return rows


def _row_for_target(
    eid: str,
    kc: dict[str, Any],
    entity_by_id: dict[str, dict[str, Any]],
    tasks_by_target: dict[str, list[dict[str, Any]]],
    hvt_lookup: dict[str, dict[str, Any]],
    entity_meta: dict[str, dict[str, Any]],
    sim_minutes: float,
) -> dict[str, Any]:
    ent = entity_by_id.get(eid, {})
    meta = entity_meta.get(eid, {})
    hvt = hvt_lookup.get(eid, {})
    phase = kc.get("phase", "Find")
    target_tasks = tasks_by_target.get(eid, [])
    active = next((t for t in target_tasks if t.get("status") not in ("COMPLETE", "ABORTED")), None)
    latest = target_tasks[-1] if target_tasks else None
    task = active or latest

    lat = ent.get("latitude") or meta.get("lat") or hvt.get("initialPosition", {}).get("lat", 0)
    lon = ent.get("longitude") or meta.get("lon") or hvt.get("initialPosition", {}).get("lon", 0)
    alt = ent.get("altitude_feet") or meta.get("alt", 0)

    classification = _classification(ent, hvt)
    bda_status = meta.get("bda_status") or _bda_from_phase(phase, task)
    last_upd = float(meta.get("last_updated_sim", sim_minutes))
    age = max(0.0, sim_minutes - last_upd)

    flags: list[str] = []
    if age <= RECENT_SIM_MINUTES:
        flags.append("recent_update")
    if age >= STALE_SIM_MINUTES:
        flags.append("stale_track")
    if phase == "Target" and task and task.get("status") == "ASSIGNED":
        assigned_at = float(task.get("assigned_at_sim", 0))
        if sim_minutes - assigned_at >= AWAITING_TASKING_SIM_MINUTES:
            flags.append("awaiting_tasking")
    if bda_status == "Miss":
        flags.append("bda_miss")

    task_status = "—"
    assigned_task = "—"
    if task:
        assigned_task = f"{task.get('role', '')} ({task.get('task_id', '')})"
        task_status = task.get("lifecycle_state") or task.get("status", "—")

    return {
        "target_id": eid,
        "track_id": ent.get("sources", [eid])[0] if ent.get("sources") else eid,
        "target_name": kc.get("target_name") or hvt.get("name", eid),
        "phase": phase,
        "phase_color": PHASE_COLORS.get(phase, "#94a3b8"),
        "classification": classification,
        "latitude": lat,
        "longitude": lon,
        "altitude_feet": alt,
        "confidence": ent.get("confidence"),
        "last_updated_sim": last_upd,
        "last_updated_label": _relative_label(age),
        "last_updated_tier": _age_tier(age),
        "task_id": task.get("task_id", "") if task else "",
        "assigned_task": assigned_task,
        "task_status": task_status,
        "assigned_platform_id": task.get("assigned_platform_id", "") if task else "",
        "bda_status": bda_status,
        "flags": flags,
        "notes": kc.get("notes", ""),
        "priority": int(hvt.get("priority", 5)),
        "platform_type": ent.get("platform_type") or hvt.get("type", ""),
        "domain": ent.get("domain", "GROUND"),
    }


def _classification(ent: dict[str, Any], hvt: dict[str, Any]) -> str:
    aff = ent.get("affiliation") or hvt.get("affiliation", "UNKNOWN")
    if aff == "OPFOR":
        return "Hostile"
    if aff == "COALITION":
        return "Friendly"
    return "Unknown"


def _bda_from_phase(phase: str, task: dict[str, Any] | None) -> str:
    if phase != "Assess":
        if phase == "Target" and task:
            return "Awaiting Tasking"
        return "—"
    if task and task.get("status") == "COMPLETE":
        return task.get("bda_result", "Destroyed")
    return "NoAssessment"


def _relative_label(age_min: float) -> str:
    if age_min < 0.05:
        return "just now"
    if age_min < 1:
        return f"{int(age_min * 60)}s ago"
    return f"{age_min:.1f}m ago"


def _age_tier(age_min: float) -> str:
    if age_min <= RECENT_SIM_MINUTES:
        return "recent"
    if age_min <= 5.0:
        return "aging"
    return "stale"
