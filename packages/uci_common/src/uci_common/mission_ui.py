"""Mission-thread and operator-focus view models (MITRE TCTF / DoD MASG aligned)."""

from __future__ import annotations

from typing import Any

from uci_common.tst_policy import tst_state

F2T2EA = ["Find", "Fix", "Track", "Target", "Engage", "Assess"]

FEED_LABELS = {
    "LINK16": "Link-16 tactical air",
    "AWACS": "AWACS surveillance",
    "AIS": "AIS naval surface",
    "MTI": "Ground MTI",
    "SAT": "SAT IMINT/SIGINT",
}


def build_mission_thread(
    *,
    sim_minutes: float,
    narrative: str,
    timeline: list[dict[str, Any]],
    fired_offsets: set[int],
    kill_chains: list[dict[str, Any]],
) -> dict[str, Any]:
    """Top-level mission thread: timeline events + F2T2EA phase distribution."""
    events: list[dict[str, Any]] = []
    for ev in sorted(timeline, key=lambda e: int(e.get("simOffsetMinutes", 0))):
        t = int(ev.get("simOffsetMinutes", 0))
        status = "past" if t in fired_offsets or sim_minutes >= t else "future"
        if status == "future" and sim_minutes >= t - 2:
            status = "imminent"
        events.append(
            {
                "sim_offset": t,
                "event_type": ev.get("event", ""),
                "narrative": ev.get("narrative", ""),
                "status": status,
                "feed_id": ev.get("feedId", ""),
                "entity_id": ev.get("entityId", ""),
            }
        )

    phase_counts = {ph: 0 for ph in F2T2EA}
    dominant_phase = "Find"
    for kc in kill_chains:
        ph = kc.get("phase", "Find")
        if ph in phase_counts:
            phase_counts[ph] += 1
    if phase_counts:
        dominant_phase = max(phase_counts.items(), key=lambda x: x[1])[0]

    return {
        "sim_minutes": sim_minutes,
        "narrative": narrative,
        "timeline_events": events[-12:],
        "f2t2ea_phases": F2T2EA,
        "phase_counts": phase_counts,
        "dominant_phase": dominant_phase,
    }


def build_entity_registry(
    *,
    entities: list[dict[str, Any]],
    fkcm_targets: list[dict[str, Any]],
    entity_meta: dict[str, dict[str, Any]],
    sim_minutes: float,
) -> list[dict[str, Any]]:
    """Track-centric registry: identity, kinematics, confidence, sources, kill-chain phase."""
    kc_by_id = {r["target_id"]: r for r in fkcm_targets}
    rows: list[dict[str, Any]] = []
    for ent in entities:
        eid = ent.get("entity_id", "")
        kc = kc_by_id.get(eid, {})
        meta = entity_meta.get(eid, {})
        last_upd = float(meta.get("last_updated_sim", sim_minutes))
        age = max(0.0, sim_minutes - last_upd)
        rows.append(
            {
                "entity_id": eid,
                "track_label": (ent.get("sources") or [eid])[0],
                "platform_type": ent.get("platform_type", ""),
                "domain": ent.get("domain", ""),
                "affiliation": ent.get("affiliation", ""),
                "latitude": ent.get("latitude"),
                "longitude": ent.get("longitude"),
                "altitude_feet": ent.get("altitude_feet", 0),
                "confidence": ent.get("confidence"),
                "sources": ent.get("sources", []),
                "kill_chain_phase": kc.get("phase", "—"),
                "last_updated_sim": last_upd,
                "staleness": "recent" if age < 1 else "aging" if age < 10 else "stale",
                "flags": kc.get("flags", []),
            }
        )
    rows.sort(key=lambda r: (0 if r["affiliation"] == "OPFOR" else 1, r.get("platform_type", "")))
    return rows[:500]


def build_feed_status(
    *,
    active_feeds: set[str],
    feed_counts: dict[str, int],
    scenario_feeds: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Sensor/source panel: which feeds are live and recent track volume."""
    feed_map = {f.get("feedId", ""): f for f in scenario_feeds}
    rows: list[dict[str, Any]] = []
    for fid, meta in feed_map.items():
        active = fid in active_feeds
        src = meta.get("type", fid)
        key = "LINK16" if "LINK16" in fid else "AWACS" if "AWACS" in fid else "AIS" if "AIS" in fid else "MTI" if "MTI" in fid else "SAT" if "SAT" in fid else src
        rows.append(
            {
                "feed_id": fid,
                "label": meta.get("description", fid)[:60],
                "type": src,
                "active": active,
                "tracks_last_tick": feed_counts.get(key, 0),
                "role": meta.get("threatPictureRole", ""),
            }
        )
    rows.sort(key=lambda r: (not r["active"], -r["tracks_last_tick"]))
    return rows


def build_attention_queue(
    *,
    fkcm_targets: list[dict[str, Any]],
    task_rows: list[dict[str, Any]],
    sim_minutes: float,
    entity_meta: dict[str, dict[str, Any]] | None = None,
    limit: int = 15,
) -> list[dict[str, Any]]:
    """Operator focus queue — time-sensitive threats, pop-ups, targets, and open tasks."""
    items: list[dict[str, Any]] = []
    entity_meta = entity_meta or {}
    for eid, meta in entity_meta.items():
        tst = tst_state(meta, sim_minutes)
        if tst["is_time_sensitive"]:
            remaining = tst.get("minutes_remaining")
            detail = f"TST window — {remaining:.1f} min remaining" if remaining is not None else "TST active"
            if tst.get("expired"):
                detail = "TST window EXPIRED — immediate action required"
            items.append(
                {
                    "id": f"tst-{eid}",
                    "priority": 0,
                    "kind": "TST",
                    "title": f"Time-sensitive: {eid}",
                    "detail": detail,
                    "sim_minutes": float(meta.get("tst_promoted_at_sim", sim_minutes)),
                    "entity_id": eid,
                    "urgency": -1 if not tst.get("expired") else -2,
                    "minutes_remaining": remaining,
                    "target_type": meta.get("target_type", ""),
                }
            )
        if meta.get("popup") and not tst["is_time_sensitive"]:
            items.append(
                {
                    "id": f"popup-{eid}",
                    "priority": 1,
                    "kind": "POPUP",
                    "title": f"Pop-up threat: {eid}",
                    "detail": "No prior custody — establish track and task",
                    "sim_minutes": float(meta.get("last_updated_sim", sim_minutes)),
                    "entity_id": eid,
                    "urgency": 0,
                }
            )
    for t in task_rows:
        lc = t.get("lifecycle_state", "")
        if t.get("is_time_sensitive") and lc in ("NEW", "QUEUED", "ANALYZING", "ASSIGNMENT"):
            rem = t.get("tst_minutes_remaining")
            items.append(
                {
                    "id": f"tst-task-{t.get('task_id')}",
                    "priority": 0,
                    "kind": "TST",
                    "title": f"TST task: {t.get('role')} → {t.get('target_name')}",
                    "detail": f"{t.get('target_type', '')} · {rem:.1f} min left · needs {t.get('required_weapon', '—')}"
                    if rem is not None
                    else f"{t.get('target_type', '')} · needs {t.get('required_weapon', '—')}",
                    "sim_minutes": t.get("assigned_at_sim", sim_minutes),
                    "entity_id": t.get("target_entity_id", ""),
                    "urgency": -1,
                    "minutes_remaining": rem,
                }
            )
        elif lc in ("NEW", "QUEUED", "ANALYZING", "ASSIGNMENT"):
            items.append(
                {
                    "id": f"task-{t.get('task_id')}",
                    "priority": int(t.get("priority", 5)),
                    "kind": "TASK",
                    "title": f"{t.get('role')} → {t.get('target_name')}",
                    "detail": f"Lifecycle {lc} · {", ".join(t.get('blocking_reasons') or []) or "—"} · F2T2EA {t.get('kill_chain_phase')}",
                    "sim_minutes": t.get("assigned_at_sim", sim_minutes),
                    "entity_id": t.get("target_entity_id", ""),
                    "urgency": 1 if lc == "NEW" else 2,
                }
            )
    for row in fkcm_targets:
        flags = row.get("flags") or []
        if "awaiting_tasking" in flags or "bda_miss" in flags:
            items.append(
                {
                    "id": f"hvt-{row.get('target_id')}",
                    "priority": int(row.get("priority", 5)),
                    "kind": "TARGET",
                    "title": row.get("target_name", ""),
                    "detail": f"{row.get('phase')} · {', '.join(flags)}",
                    "sim_minutes": row.get("last_updated_sim", sim_minutes),
                    "entity_id": row.get("target_id", ""),
                    "urgency": 0 if "bda_miss" in flags else 1,
                }
            )
        elif row.get("phase") in ("Find", "Fix") and "stale_track" not in flags:
            items.append(
                {
                    "id": f"custody-{row.get('target_id')}",
                    "priority": int(row.get("priority", 5)),
                    "kind": "CUSTODY",
                    "title": row.get("target_name", ""),
                    "detail": f"Establish custody — phase {row.get('phase')}",
                    "sim_minutes": row.get("last_updated_sim", sim_minutes),
                    "entity_id": row.get("target_id", ""),
                    "urgency": 3,
                }
            )
    items.sort(key=lambda x: (x["urgency"], x["priority"]))
    return items[:limit]


def build_bda_items(*, fkcm_targets: list[dict[str, Any]], task_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """BDA / Assess panel rows."""
    rows: list[dict[str, Any]] = []
    for row in fkcm_targets:
        if row.get("phase") != "Assess" and row.get("bda_status", "—") in ("—", "Awaiting Tasking"):
            continue
        rows.append(
            {
                "target_id": row.get("target_id"),
                "target_name": row.get("target_name"),
                "phase": row.get("phase"),
                "bda_status": row.get("bda_status"),
                "task_status": row.get("task_status"),
                "assigned_task": row.get("assigned_task"),
                "notes": row.get("notes", ""),
                "confidence": row.get("confidence"),
            }
        )
    for t in task_rows:
        if t.get("lifecycle_state") == "EXECUTED" or t.get("bda_result"):
            if not any(r["target_id"] == t.get("target_entity_id") for r in rows):
                rows.append(
                    {
                        "target_id": t.get("target_entity_id"),
                        "target_name": t.get("target_name"),
                        "phase": "Assess",
                        "bda_status": t.get("bda_result", "Destroyed"),
                        "task_status": t.get("lifecycle_state"),
                        "assigned_task": t.get("role", ""),
                        "notes": t.get("notes", ""),
                        "confidence": None,
                    }
                )
    return rows
