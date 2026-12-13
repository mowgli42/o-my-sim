"""Sim control panel view model — component toggles and scenario bookmarks."""

from __future__ import annotations

from typing import Any

BOOKMARK_EVENT_TYPES = frozenset(
    {
        "SCENARIO_START",
        "INJECT_RAW_TRACKS",
        "INJECT_SIGNAL_REPORT",
        "POPUP_THREAT",
        "HVT_PHASE",
        "TASK_REQUEST",
        "SCUD_LAUNCH",
        "BANDIT_SCRAMBLE",
    }
)


def list_sensor_feeds(scenario: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for feed in scenario.get("sensorFeeds", []):
        fid = feed.get("feedId", "")
        if not fid:
            continue
        rows.append(
            {
                "id": fid,
                "label": feed.get("description", fid),
                "type": feed.get("type", ""),
                "kind": "sensor_feed",
            }
        )
    return rows


def list_sim_components() -> list[dict[str, Any]]:
    return [
        {"id": "scenario_clock", "label": "Scenario clock", "kind": "core"},
        {"id": "platform_sim", "label": "Platform status sim", "kind": "platform"},
        {"id": "sensor_feeds", "label": "Sensor feed publishers", "kind": "feeds"},
        {"id": "correlation", "label": "Entity correlation", "kind": "processing"},
        {"id": "tasking", "label": "Task allocator", "kind": "processing"},
        {"id": "kill_chain", "label": "Kill-chain orchestrator", "kind": "processing"},
    ]


def scenario_bookmarks(scenario: dict[str, Any]) -> list[dict[str, Any]]:
    """Key timeline offsets for jump-ahead controls."""
    by_offset: dict[int, dict[str, Any]] = {}
    for ev in scenario.get("timeline", []):
        t = int(ev.get("simOffsetMinutes", 0))
        etype = ev.get("event", "")
        if etype not in BOOKMARK_EVENT_TYPES:
            continue
        label = (ev.get("narrative") or etype).strip()
        if len(label) > 72:
            label = label[:69] + "…"
        entry = by_offset.get(t)
        if entry is None:
            by_offset[t] = {
                "offset_minutes": t,
                "label": label,
                "event_type": etype,
                "entity_id": ev.get("entityId", ""),
                "feed_id": ev.get("feedId", ""),
            }
        elif etype in ("SCUD_LAUNCH", "TASK_REQUEST", "HVT_PHASE", "POPUP_THREAT"):
            by_offset[t] = {
                "offset_minutes": t,
                "label": label,
                "event_type": etype,
                "entity_id": ev.get("entityId", ""),
                "feed_id": ev.get("feedId", ""),
            }
    return [by_offset[k] for k in sorted(by_offset)]


def build_sim_status(
    *,
    scenario: dict[str, Any],
    sim_minutes: float,
    running: bool,
    active_feeds: set[str] | list[str],
    disabled_feeds: set[str] | list[str] | None = None,
    components: dict[str, bool] | None = None,
    ticks: int = 0,
    narrative: str = "",
) -> dict[str, Any]:
    disabled = set(disabled_feeds or [])
    active = set(active_feeds)
    feeds = []
    for row in list_sensor_feeds(scenario):
        fid = row["id"]
        feeds.append(
            {
                **row,
                "enabled": fid in active and fid not in disabled,
                "active": fid in active,
            }
        )
    comps = components or {}
    component_rows = []
    for c in list_sim_components():
        cid = c["id"]
        enabled = comps.get(cid, True)
        component_rows.append({**c, "enabled": enabled})
    return {
        "sim_minutes": round(sim_minutes, 1),
        "running": running,
        "ticks": ticks,
        "narrative": narrative or scenario.get("description", ""),
        "scenario_id": scenario.get("scenarioId", ""),
        "scenario_slug": scenario.get("_catalogId", ""),
        "scenario_name": scenario.get("name", ""),
        "period": scenario.get("period", ""),
        "mission_plan_path": scenario.get("missionPlanPath", ""),
        "feeds": feeds,
        "components": component_rows,
        "bookmarks": scenario_bookmarks(scenario),
    }
