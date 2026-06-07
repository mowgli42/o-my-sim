"""Validate Gulf War scenario fixture and generated message shapes."""

from __future__ import annotations

from typing import Any

from uci_common.gw_messages import (
    parse_raw_track_xml,
    parse_signal_report_xml,
    parse_platform_status_xml,
)
from uci_common.gulfwar_sim.messages import parse_scenario_clock_xml, parse_scenario_event_xml

REQUIRED_TOP = {
    "scenarioId",
    "coalitionPlatforms",
    "highValueTargets",
    "timeline",
    "taskAllocationDefaults",
    "correlationDefaults",
}

REQUIRED_FEED_TYPES = {"ADS_B", "LINK16", "AIS", "SAT_SIGINT", "SAT_IMINT", "GROUND_MTI", "AIR_SURVEILLANCE"}

KNOWN_EVENTS = {
    "SCENARIO_START",
    "INJECT_RAW_TRACKS",
    "INJECT_SIGNAL_REPORT",
    "HVT_PHASE",
    "TASK_REQUEST",
    "SCUD_LAUNCH",
    "BANDIT_SCRAMBLE",
    "POPUP_THREAT",
}


def validate_scenario_dict(data: dict[str, Any]) -> list[str]:
    """Return list of validation errors (empty if valid)."""
    errors: list[str] = []

    missing = REQUIRED_TOP - set(data)
    if missing:
        errors.append(f"Missing keys: {sorted(missing)}")

    feeds = data.get("sensorFeeds", [])
    feed_types = {f.get("type") for f in feeds}
    if not REQUIRED_FEED_TYPES <= feed_types:
        errors.append(f"Missing feed types: {sorted(REQUIRED_FEED_TYPES - feed_types)}")

    hvt_ids = {h["entityId"] for h in data.get("highValueTargets", [])}
    cue_ids = {c["cueId"] for c in data.get("satelliteCues", [])}
    feed_ids = {f["feedId"] for f in feeds}

    for ev in data.get("timeline", []):
        etype = ev.get("event", "")
        if etype and etype not in KNOWN_EVENTS:
            errors.append(f"Unknown timeline event type: {etype}")
        eid = ev.get("entityId")
        if eid and eid not in hvt_ids and etype in ("HVT_PHASE", "TASK_REQUEST", "SCUD_LAUNCH"):
            errors.append(f"Unknown entityId in timeline: {eid}")
        cid = ev.get("cueId")
        if cid and cid not in cue_ids:
            errors.append(f"Unknown cueId in timeline: {cid}")
        fid = ev.get("feedId")
        if fid and fid not in feed_ids and etype.startswith("INJECT"):
            errors.append(f"Unknown feedId in timeline: {fid}")

    return errors


def validate_raw_track_xml(xml_body: str) -> list[str]:
    try:
        tr = parse_raw_track_xml(xml_body)
    except Exception as exc:
        return [f"parse error: {exc}"]
    errs: list[str] = []
    if not tr.track_id:
        errs.append("missing track_id")
    if tr.source_feed not in ("LINK16", "AIS", "AWACS", "MTI", "ADS_B"):
        errs.append(f"unexpected source_feed: {tr.source_feed}")
    if tr.domain not in ("AIR", "SURFACE", "GROUND"):
        errs.append(f"unexpected domain: {tr.domain}")
    return errs


def validate_signal_xml(xml_body: str) -> list[str]:
    try:
        sig = parse_signal_report_xml(xml_body)
    except Exception as exc:
        return [f"parse error: {exc}"]
    errs: list[str] = []
    if not sig.report_id:
        errs.append("missing report_id")
    if not (sig.source_feed.startswith("SAT") or sig.source_feed in ("SAT_SIGINT", "SAT_IMINT")):
        errs.append(f"expected SAT source_feed, got {sig.source_feed}")
    return errs


def validate_scenario_clock_xml(xml_body: str) -> list[str]:
    try:
        parse_scenario_clock_xml(xml_body)
    except Exception as exc:
        return [str(exc)]
    return []


def validate_scenario_event_xml(xml_body: str) -> list[str]:
    try:
        ev = parse_scenario_event_xml(xml_body)
    except Exception as exc:
        return [str(exc)]
    errs: list[str] = []
    if not ev.event_type:
        errs.append("missing event_type")
    return errs
