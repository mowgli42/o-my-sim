"""UI view-model builders for fusion and tasking datagrids."""

from __future__ import annotations

from typing import Any

from uci_common.task_readiness import assess_task_readiness, queue_status
from uci_common.tst_policy import enrich_task_tst_fields

TASK_LIFECYCLE_ORDER = ["NEW", "QUEUED", "ANALYZING", "ASSIGNMENT", "ACCEPTED", "EXECUTED", "ABORTED"]

LIFECYCLE_FROM_STATUS = {
    "NEW": "NEW",
    "QUEUED": "QUEUED",
    "ANALYZING": "ANALYZING",
    "ASSIGNMENT": "ASSIGNMENT",
    "ASSIGNED": "ASSIGNMENT",
    "ACCEPTED": "ACCEPTED",
    "IN_PROGRESS": "ACCEPTED",
    "EXECUTED": "EXECUTED",
    "COMPLETE": "EXECUTED",
    "ABORTED": "ABORTED",
}


def normalize_lifecycle(task: dict[str, Any]) -> str:
    lc = task.get("lifecycle_state") or task.get("status", "NEW")
    return LIFECYCLE_FROM_STATUS.get(lc, lc)


def build_fusion_rows(
    *,
    correlation_events: list[dict[str, Any]],
    entities: list[dict[str, Any]],
    cues: list[dict[str, Any]],
    raw_tracks: list[dict[str, Any]],
    limit: int = 500,
) -> list[dict[str, Any]]:
    """Merge correlation events, raw tracks, and signal cues into sortable grid rows."""
    entity_by_id = {e["entity_id"]: e for e in entities}
    rows: list[dict[str, Any]] = []

    for ev in correlation_events:
        eid = ev.get("entity_id", "")
        ent = entity_by_id.get(eid, {})
        rows.append(
            {
                "row_id": f"corr-{ev.get('track_id')}-{ev.get('sim_minutes')}",
                "kind": "CORRELATION",
                "event_type": ev.get("event_type", ""),
                "source_feed": ev.get("source_feed", ""),
                "track_id": ev.get("track_id", ""),
                "entity_id": eid,
                "score": ev.get("score"),
                "sim_minutes": ev.get("sim_minutes", 0),
                "summary": f"{ev.get('event_type')} · {ev.get('source_feed')}",
                "entity": ent,
                "signal": None,
                "track": None,
            }
        )

    for tr in raw_tracks:
        rows.append(
            {
                "row_id": f"raw-{tr.get('track_id')}",
                "kind": "RAW_TRACK",
                "event_type": "RAW",
                "source_feed": tr.get("source_feed", ""),
                "track_id": tr.get("track_id", ""),
                "entity_id": tr.get("entity_id", ""),
                "score": tr.get("track_quality"),
                "sim_minutes": tr.get("sim_minutes", 0),
                "summary": f"Raw · {tr.get('domain', '')} · {tr.get('platform_type', '')}",
                "entity": entity_by_id.get(tr.get("entity_id", ""), {}),
                "signal": None,
                "track": tr,
            }
        )

    for cue in cues:
        rows.append(
            {
                "row_id": f"sig-{cue.get('report_id', '')}",
                "kind": "SIGNAL",
                "event_type": cue.get("type", "SIGNAL_CUE"),
                "source_feed": cue.get("source_feed", "SAT"),
                "track_id": cue.get("report_id", ""),
                "entity_id": cue.get("target_entity_id", ""),
                "score": cue.get("confidence"),
                "sim_minutes": cue.get("sim_minutes", 0),
                "summary": f"Signal · {cue.get('type', 'cue')}",
                "entity": entity_by_id.get(cue.get("target_entity_id", ""), {}),
                "signal": cue,
                "track": None,
            }
        )

    rows.sort(key=lambda r: float(r.get("sim_minutes") or 0), reverse=True)
    return rows[:limit]


def build_task_rows(
    *,
    tasks: list[dict[str, Any]],
    kill_chains: list[dict[str, Any]],
    platforms: list[dict[str, Any]],
    entities: list[dict[str, Any]] | None = None,
    cues: list[dict[str, Any]] | None = None,
    entity_meta: dict[str, dict[str, Any]] | None = None,
    hvt_by_id: dict[str, dict[str, Any]] | None = None,
    sim_minutes: float = 0.0,
) -> list[dict[str, Any]]:
    """Enrich tasks with lifecycle phase and kill-chain context for tasking grid."""
    kc_by_target = {k.get("target_entity_id"): k for k in kill_chains}
    plat_by_id = {p["platform_id"]: p for p in platforms}
    entity_by_id = {e["entity_id"]: e for e in (entities or [])}
    entity_meta = entity_meta or {}
    cues = cues or []
    rows: list[dict[str, Any]] = []

    for t in tasks:
        lc = normalize_lifecycle(t)
        eid = t.get("target_entity_id", "")
        kc = kc_by_target.get(eid, {})
        plat = plat_by_id.get(t.get("assigned_platform_id", ""), {})
        ent = entity_by_id.get(eid)
        meta = entity_meta.get(eid, {})
        blocking = list(t.get("blocking_reasons") or [])
        actionable = t.get("is_actionable")
        if not blocking and lc not in ("EXECUTED", "ABORTED"):
            blocking, actionable = assess_task_readiness(
                task=t,
                target_entity_id=eid,
                role=t.get("role", ""),
                entity=ent,
                cues=cues,
                entity_meta=meta,
                kill_chain=kc,
                lifecycle_state=lc,
            )
        row = enrich_task_tst_fields(
            {
                "task_id": t.get("task_id", ""),
                "target_entity_id": eid,
                "target_name": t.get("target_name", eid),
                "role": t.get("role", ""),
                "task_kind": t.get("task_kind", ""),
                "assigned_platform_id": t.get("assigned_platform_id", ""),
                "platform_callsign": plat.get("callsign", ""),
                "lifecycle_state": lc,
                "legacy_status": t.get("status", ""),
                "priority": t.get("priority", 0),
                "cost_nm": t.get("cost_nm"),
                "assigned_at_sim": t.get("assigned_at_sim"),
                "kill_chain_phase": kc.get("phase", "—"),
                "notes": t.get("notes", kc.get("notes", "")),
                "bda_result": t.get("bda_result", ""),
                "history": t.get("lifecycle_history", []),
                "blocking_reasons": blocking,
                "is_actionable": actionable if actionable is not None else len(blocking) == 0,
                "queue_status": queue_status({**t, "blocking_reasons": blocking, "lifecycle_state": lc}),
            },
            entity_meta=(entity_meta or {}).get(eid, {}),
            sim_minutes=sim_minutes,
            hvt=(hvt_by_id or {}).get(eid),
        )
        rows.append(row)

    def sort_key(r: dict[str, Any]) -> tuple[int, float]:
        try:
            idx = TASK_LIFECYCLE_ORDER.index(r.get("lifecycle_state", "NEW"))
        except ValueError:
            idx = 99
        return (idx, -float(r.get("assigned_at_sim") or 0))

    rows.sort(key=sort_key)
    return rows
