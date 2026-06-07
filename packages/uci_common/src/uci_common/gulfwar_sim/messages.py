"""Scenario control messages for scenario-director ↔ sensor sims."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

from uci_common.gw_messages import NS_GW, NS_UCI, _header, _q, _text, _xml


@dataclass
class ScenarioClockMsg:
    sim_minutes: float
    scenario_id: str = "OMY-GW-1991-01"


@dataclass
class ScenarioEventMsg:
    event_type: str
    sim_minutes: float
    feed_id: str = ""
    cue_id: str = ""
    entity_id: str = ""
    phase: str = ""
    role: str = ""
    priority: int = 0
    platform_id: str = ""
    narrative: str = ""


def build_scenario_clock_xml(clock: ScenarioClockMsg) -> str:
    root = _header("ScenarioClock", "scenario-director")
    body = ET.SubElement(root, f"{{{NS_GW}}}ScenarioClock")
    body.append(_q("ScenarioID", NS_GW, clock.scenario_id))
    body.append(_q("SimMinutes", NS_GW, round(clock.sim_minutes, 2)))
    return _xml(root)


def parse_scenario_clock_xml(xml_body: str) -> ScenarioClockMsg:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}ScenarioClock")
    if body is None:
        m = __import__("re").search(r'simMinutes="([0-9.]+)"', xml_body)
        return ScenarioClockMsg(sim_minutes=float(m.group(1)) if m else 0.0)
    return ScenarioClockMsg(
        scenario_id=_text(body, "ScenarioID") or "OMY-GW-1991-01",
        sim_minutes=float(_text(body, "SimMinutes") or 0),
    )


def build_scenario_event_xml(ev: ScenarioEventMsg) -> str:
    root = _header("ScenarioEvent", "scenario-director")
    body = ET.SubElement(root, f"{{{NS_GW}}}ScenarioEvent")
    body.append(_q("EventType", NS_GW, ev.event_type))
    body.append(_q("SimMinutes", NS_GW, round(ev.sim_minutes, 2)))
    if ev.feed_id:
        body.append(_q("FeedID", NS_GW, ev.feed_id))
    if ev.cue_id:
        body.append(_q("CueID", NS_GW, ev.cue_id))
    if ev.entity_id:
        body.append(_q("EntityID", NS_GW, ev.entity_id))
    if ev.phase:
        body.append(_q("Phase", NS_GW, ev.phase))
    if ev.role:
        body.append(_q("Role", NS_GW, ev.role))
    if ev.priority:
        body.append(_q("Priority", NS_GW, ev.priority))
    if ev.platform_id:
        body.append(_q("PlatformID", NS_GW, ev.platform_id))
    if ev.narrative:
        body.append(_q("Narrative", NS_GW, ev.narrative))
    return _xml(root)


def parse_scenario_event_xml(xml_body: str) -> ScenarioEventMsg:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}ScenarioEvent")
    if body is None:
        raise ValueError("Not a ScenarioEvent")
    pri = _text(body, "Priority")
    return ScenarioEventMsg(
        event_type=_text(body, "EventType"),
        sim_minutes=float(_text(body, "SimMinutes") or 0),
        feed_id=_text(body, "FeedID"),
        cue_id=_text(body, "CueID"),
        entity_id=_text(body, "EntityID"),
        phase=_text(body, "Phase"),
        role=_text(body, "Role"),
        priority=int(float(pri)) if pri else 0,
        platform_id=_text(body, "PlatformID"),
        narrative=_text(body, "Narrative"),
    )
