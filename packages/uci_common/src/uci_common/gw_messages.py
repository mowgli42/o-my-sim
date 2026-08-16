from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

NS_UCI = "urn:uci:standard:1.0"
NS_GW = "urn:omy:gulfwar:1.0"

ET.register_namespace("uci", NS_UCI)
ET.register_namespace("gw", NS_GW)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _q(tag: str, ns: str, text: str | float | int) -> ET.Element:
    el = ET.Element(f"{{{ns}}}{tag}")
    el.text = str(text)
    return el


def _xml(root: ET.Element) -> str:
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


def _header(
    msg_type: str,
    sender: str,
    msg_id: str = "",
    correlation_id: str = "",
) -> ET.Element:
    root = ET.Element(f"{{{NS_UCI}}}Message")
    header = ET.SubElement(root, f"{{{NS_UCI}}}Header")
    header.append(_q("MessageID", NS_UCI, msg_id or f"GW-{uuid4().hex[:12].upper()}"))
    header.append(_q("Timestamp", NS_UCI, _utc_now()))
    header.append(_q("Sender", NS_UCI, sender))
    header.append(_q("MessageType", NS_UCI, msg_type))
    if correlation_id:
        header.append(_q("CorrelationID", NS_UCI, correlation_id))
    return root


@dataclass
class RawTrackUpdate:
    track_id: str
    source_feed: str
    latitude: float
    longitude: float
    domain: str = "AIR"
    altitude_feet: float = 0.0
    heading_deg: float = 0.0
    ground_speed_kts: float = 0.0
    platform_type: str = ""
    iff_mode: str = "UNKNOWN"
    affiliation: str = "UNKNOWN"
    callsign: str = ""
    mmsi: str = ""
    track_quality: float = 0.8


@dataclass
class SignalReport:
    report_id: str
    source_feed: str
    report_type: str
    latitude: float
    longitude: float
    confidence: float
    emitter_or_target_type: str = ""
    target_entity_id: str = ""
    semi_major_nm: float = 1.0
    semi_minor_nm: float = 0.5
    orientation_deg: float = 0.0


@dataclass
class CorrelatedEntity:
    entity_id: str
    latitude: float
    longitude: float
    domain: str
    affiliation: str
    platform_type: str
    confidence: float
    contributor_track_ids: list[str] = field(default_factory=list)
    contributor_signal_ids: list[str] = field(default_factory=list)


@dataclass
class CorrelationEvent:
    event_type: str
    track_id: str
    entity_id: str
    score: float
    source_feed: str = ""


@dataclass
class PlatformStatusReport:
    platform_id: str
    callsign: str
    platform_type: str
    latitude: float
    longitude: float
    fuel_percent: float
    weapons_remaining: int
    active_task_count: int = 0
    readiness: str = "GREEN"
    operational_role: str = ""
    route_name: str = ""
    active_task_id: str = ""
    subsystems: dict[str, str] = field(default_factory=dict)
    mission_plan_id: str = ""
    altitude_feet: float = 0.0


@dataclass
class TaskAllocation:
    task_id: str
    target_entity_id: str
    assigned_platform_id: str
    role: str
    priority: int


@dataclass
class TaskStatusMsg:
    task_id: str
    status: str
    reason: str = ""
    platform_id: str = ""
    mission_plan_id: str = ""


@dataclass
class KillChainState:
    target_entity_id: str
    target_name: str
    phase: str
    active_task_id: str = ""
    notes: str = ""


@dataclass
class ThreatPictureUpdate:
    air_threats: int
    surface_threats: int
    active_cues: int
    narrative: str = ""


def build_raw_track_xml(t: RawTrackUpdate) -> str:
    root = _header("RawTrackUpdate", f"{t.source_feed}-sensor")
    body = ET.SubElement(root, f"{{{NS_GW}}}RawTrackUpdate")
    body.append(_q("TrackID", NS_GW, t.track_id))
    body.append(_q("SourceFeed", NS_GW, t.source_feed))
    body.append(_q("Domain", NS_GW, t.domain))
    pos = ET.SubElement(body, f"{{{NS_GW}}}Position")
    pos.append(_q("Latitude", NS_GW, round(t.latitude, 4)))
    pos.append(_q("Longitude", NS_GW, round(t.longitude, 4)))
    pos.append(_q("AltitudeFeet", NS_GW, int(t.altitude_feet)))
    kin = ET.SubElement(body, f"{{{NS_GW}}}Kinematics")
    kin.append(_q("HeadingDeg", NS_GW, int(t.heading_deg)))
    kin.append(_q("GroundSpeedKts", NS_GW, int(t.ground_speed_kts)))
    body.append(_q("PlatformType", NS_GW, t.platform_type))
    body.append(_q("IFFMode", NS_GW, t.iff_mode))
    body.append(_q("Affiliation", NS_GW, t.affiliation))
    if t.callsign:
        body.append(_q("Callsign", NS_GW, t.callsign))
    if t.mmsi:
        body.append(_q("MMSI", NS_GW, t.mmsi))
    body.append(_q("TrackQuality", NS_GW, round(t.track_quality, 2)))
    return _xml(root)


def build_signal_report_xml(s: SignalReport) -> str:
    root = _header("SignalReport", "sat-feed-sensor")
    body = ET.SubElement(root, f"{{{NS_GW}}}SignalReport")
    body.append(_q("ReportID", NS_GW, s.report_id))
    body.append(_q("SourceFeed", NS_GW, s.source_feed))
    body.append(_q("ReportType", NS_GW, s.report_type))
    if s.target_entity_id:
        body.append(_q("TargetEntityID", NS_GW, s.target_entity_id))
    geo = ET.SubElement(body, f"{{{NS_GW}}}Geo")
    geo.append(_q("Latitude", NS_GW, round(s.latitude, 4)))
    geo.append(_q("Longitude", NS_GW, round(s.longitude, 4)))
    geo.append(_q("SemiMajorNm", NS_GW, s.semi_major_nm))
    geo.append(_q("SemiMinorNm", NS_GW, s.semi_minor_nm))
    geo.append(_q("OrientationDeg", NS_GW, s.orientation_deg))
    body.append(_q("Confidence", NS_GW, round(s.confidence, 2)))
    body.append(_q("EmitterOrTargetType", NS_GW, s.emitter_or_target_type))
    return _xml(root)


def build_correlated_entity_xml(e: CorrelatedEntity) -> str:
    root = _header("CorrelatedEntity", "entity-correlator")
    body = ET.SubElement(root, f"{{{NS_GW}}}CorrelatedEntity")
    body.append(_q("EntityID", NS_GW, e.entity_id))
    pos = ET.SubElement(body, f"{{{NS_GW}}}Position")
    pos.append(_q("Latitude", NS_GW, round(e.latitude, 4)))
    pos.append(_q("Longitude", NS_GW, round(e.longitude, 4)))
    body.append(_q("Domain", NS_GW, e.domain))
    body.append(_q("Affiliation", NS_GW, e.affiliation))
    body.append(_q("PlatformType", NS_GW, e.platform_type))
    body.append(_q("Confidence", NS_GW, round(e.confidence, 2)))
    contrib = ET.SubElement(body, f"{{{NS_GW}}}ContributorTrackIDs")
    for tid in e.contributor_track_ids:
        contrib.append(_q("TrackID", NS_GW, tid))
    if e.contributor_signal_ids:
        sigs = ET.SubElement(body, f"{{{NS_GW}}}ContributorSignalIDs")
        for sid in e.contributor_signal_ids:
            sigs.append(_q("ReportID", NS_GW, sid))
    return _xml(root)


def build_correlation_event_xml(ev: CorrelationEvent) -> str:
    root = _header("CorrelationEvent", "entity-correlator")
    body = ET.SubElement(root, f"{{{NS_GW}}}CorrelationEvent")
    body.append(_q("EventType", NS_GW, ev.event_type))
    body.append(_q("TrackID", NS_GW, ev.track_id))
    body.append(_q("EntityID", NS_GW, ev.entity_id))
    body.append(_q("Score", NS_GW, round(ev.score, 2)))
    body.append(_q("SourceFeed", NS_GW, ev.source_feed))
    return _xml(root)


def build_platform_status_xml(p: PlatformStatusReport) -> str:
    root = _header("PlatformStatusReport", "platform-status-sim")
    body = ET.SubElement(root, f"{{{NS_GW}}}PlatformStatusReport")
    body.append(_q("PlatformID", NS_GW, p.platform_id))
    body.append(_q("Callsign", NS_GW, p.callsign))
    body.append(_q("PlatformType", NS_GW, p.platform_type))
    pos = ET.SubElement(body, f"{{{NS_GW}}}Position")
    pos.append(_q("Latitude", NS_GW, round(p.latitude, 4)))
    pos.append(_q("Longitude", NS_GW, round(p.longitude, 4)))
    pos.append(_q("AltitudeFeet", NS_GW, int(p.altitude_feet)))
    body.append(_q("FuelPercent", NS_GW, round(p.fuel_percent, 1)))
    body.append(_q("WeaponsRemaining", NS_GW, p.weapons_remaining))
    body.append(_q("ActiveTaskCount", NS_GW, p.active_task_count))
    body.append(_q("Readiness", NS_GW, p.readiness))
    if p.operational_role:
        body.append(_q("OperationalRole", NS_GW, p.operational_role))
    if p.route_name:
        body.append(_q("RouteName", NS_GW, p.route_name))
    if p.active_task_id:
        body.append(_q("ActiveTaskID", NS_GW, p.active_task_id))
    if p.mission_plan_id:
        body.append(_q("MissionPlanID", NS_GW, p.mission_plan_id))
    if p.subsystems:
        subs = ET.SubElement(body, f"{{{NS_GW}}}Subsystems")
        for name, status in p.subsystems.items():
            el = ET.SubElement(subs, f"{{{NS_GW}}}System")
            el.set("name", name)
            el.set("status", status)
    return _xml(root)


def build_task_xml(t: TaskAllocation) -> str:
    root = _header("Task", "task-allocator")
    body = ET.SubElement(root, f"{{{NS_GW}}}Task")
    body.append(_q("TaskID", NS_GW, t.task_id))
    body.append(_q("TargetEntityID", NS_GW, t.target_entity_id))
    body.append(_q("AssignedPlatformID", NS_GW, t.assigned_platform_id))
    body.append(_q("Role", NS_GW, t.role))
    body.append(_q("Priority", NS_GW, t.priority))
    return _xml(root)


def build_task_status_xml(ts: TaskStatusMsg) -> str:
    root = _header("TaskStatus", "platform-status-sim", correlation_id=ts.mission_plan_id)
    body = ET.SubElement(root, f"{{{NS_GW}}}TaskStatus")
    body.append(_q("TaskID", NS_GW, ts.task_id))
    body.append(_q("Status", NS_GW, ts.status))
    body.append(_q("Reason", NS_GW, ts.reason))
    if ts.platform_id:
        body.append(_q("PlatformID", NS_GW, ts.platform_id))
    if ts.mission_plan_id:
        body.append(_q("MissionPlanID", NS_GW, ts.mission_plan_id))
    return _xml(root)


def build_killchain_xml(k: KillChainState) -> str:
    root = _header("KillChainState", "kill-chain-service")
    body = ET.SubElement(root, f"{{{NS_GW}}}KillChainState")
    body.append(_q("TargetEntityID", NS_GW, k.target_entity_id))
    body.append(_q("TargetName", NS_GW, k.target_name))
    body.append(_q("Phase", NS_GW, k.phase))
    if k.active_task_id:
        body.append(_q("ActiveTaskID", NS_GW, k.active_task_id))
    body.append(_q("Notes", NS_GW, k.notes))
    return _xml(root)


def build_threat_picture_xml(tp: ThreatPictureUpdate) -> str:
    root = _header("ThreatPictureUpdate", "entity-sorter")
    body = ET.SubElement(root, f"{{{NS_GW}}}ThreatPictureUpdate")
    body.append(_q("AirThreats", NS_GW, tp.air_threats))
    body.append(_q("SurfaceThreats", NS_GW, tp.surface_threats))
    body.append(_q("ActiveCues", NS_GW, tp.active_cues))
    body.append(_q("Narrative", NS_GW, tp.narrative))
    return _xml(root)


def _text(el: ET.Element | None, local: str, ns: str = NS_GW) -> str:
    if el is None:
        return ""
    child = el.find(f"{{{ns}}}{local}")
    return (child.text or "").strip() if child is not None else ""


def parse_raw_track_xml(xml_body: str) -> RawTrackUpdate:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}RawTrackUpdate")
    if body is None:
        raise ValueError("Not a RawTrackUpdate")
    pos = body.find(f"{{{NS_GW}}}Position")
    kin = body.find(f"{{{NS_GW}}}Kinematics")
    return RawTrackUpdate(
        track_id=_text(body, "TrackID"),
        source_feed=_text(body, "SourceFeed"),
        domain=_text(body, "Domain") or "AIR",
        latitude=float(_text(pos, "Latitude") or 0),
        longitude=float(_text(pos, "Longitude") or 0),
        altitude_feet=float(_text(pos, "AltitudeFeet") or 0),
        heading_deg=float(_text(kin, "HeadingDeg") or 0),
        ground_speed_kts=float(_text(kin, "GroundSpeedKts") or 0),
        platform_type=_text(body, "PlatformType"),
        iff_mode=_text(body, "IFFMode") or "UNKNOWN",
        affiliation=_text(body, "Affiliation"),
        callsign=_text(body, "Callsign"),
        mmsi=_text(body, "MMSI"),
        track_quality=float(_text(body, "TrackQuality") or 0.8),
    )


def parse_signal_report_xml(xml_body: str) -> SignalReport:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}SignalReport")
    if body is None:
        raise ValueError("Not a SignalReport")
    geo = body.find(f"{{{NS_GW}}}Geo")
    return SignalReport(
        report_id=_text(body, "ReportID"),
        source_feed=_text(body, "SourceFeed"),
        report_type=_text(body, "ReportType"),
        target_entity_id=_text(body, "TargetEntityID"),
        latitude=float(_text(geo, "Latitude") or 0),
        longitude=float(_text(geo, "Longitude") or 0),
        semi_major_nm=float(_text(geo, "SemiMajorNm") or 1),
        semi_minor_nm=float(_text(geo, "SemiMinorNm") or 0.5),
        orientation_deg=float(_text(geo, "OrientationDeg") or 0),
        confidence=float(_text(body, "Confidence") or 0.5),
        emitter_or_target_type=_text(body, "EmitterOrTargetType"),
    )


def parse_correlated_entity_xml(xml_body: str) -> CorrelatedEntity:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}CorrelatedEntity")
    if body is None:
        raise ValueError("Not a CorrelatedEntity")
    pos = body.find(f"{{{NS_GW}}}Position")
    contrib = body.find(f"{{{NS_GW}}}ContributorTrackIDs")
    tids = [(c.text or "").strip() for c in (contrib.findall(f"{{{NS_GW}}}TrackID") if contrib is not None else [])]
    sig_el = body.find(f"{{{NS_GW}}}ContributorSignalIDs")
    sids = [(c.text or "").strip() for c in (sig_el.findall(f"{{{NS_GW}}}ReportID") if sig_el is not None else [])]
    return CorrelatedEntity(
        entity_id=_text(body, "EntityID"),
        latitude=float(_text(pos, "Latitude") or 0),
        longitude=float(_text(pos, "Longitude") or 0),
        domain=_text(body, "Domain") or "AIR",
        affiliation=_text(body, "Affiliation"),
        platform_type=_text(body, "PlatformType"),
        confidence=float(_text(body, "Confidence") or 0.5),
        contributor_track_ids=tids,
        contributor_signal_ids=sids,
    )


def parse_correlation_event_xml(xml_body: str) -> CorrelationEvent:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}CorrelationEvent")
    return CorrelationEvent(
        event_type=_text(body, "EventType"),
        track_id=_text(body, "TrackID"),
        entity_id=_text(body, "EntityID"),
        score=float(_text(body, "Score") or 0),
        source_feed=_text(body, "SourceFeed"),
    )


def parse_platform_status_xml(xml_body: str) -> PlatformStatusReport:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}PlatformStatusReport")
    pos = body.find(f"{{{NS_GW}}}Position") if body is not None else None
    subs_el = body.find(f"{{{NS_GW}}}Subsystems") if body is not None else None
    subsystems: dict[str, str] = {}
    if subs_el is not None:
        for sys_el in subs_el.findall(f"{{{NS_GW}}}System"):
            name = sys_el.get("name") or sys_el.get(f"{{{NS_GW}}}name", "")
            status = sys_el.get("status") or sys_el.get(f"{{{NS_GW}}}status", "")
            if name:
                subsystems[name] = status
    return PlatformStatusReport(
        platform_id=_text(body, "PlatformID"),
        callsign=_text(body, "Callsign"),
        platform_type=_text(body, "PlatformType"),
        latitude=float(_text(pos, "Latitude") or 0),
        longitude=float(_text(pos, "Longitude") or 0),
        fuel_percent=float(_text(body, "FuelPercent") or 0),
        weapons_remaining=int(float(_text(body, "WeaponsRemaining") or 0)),
        active_task_count=int(float(_text(body, "ActiveTaskCount") or 0)),
        readiness=_text(body, "Readiness") or "GREEN",
        operational_role=_text(body, "OperationalRole"),
        route_name=_text(body, "RouteName"),
        active_task_id=_text(body, "ActiveTaskID"),
        subsystems=subsystems,
        mission_plan_id=_text(body, "MissionPlanID"),
        altitude_feet=float(_text(pos, "AltitudeFeet") or 0),
    )


def parse_task_xml(xml_body: str) -> TaskAllocation:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}Task")
    return TaskAllocation(
        task_id=_text(body, "TaskID"),
        target_entity_id=_text(body, "TargetEntityID"),
        assigned_platform_id=_text(body, "AssignedPlatformID"),
        role=_text(body, "Role"),
        priority=int(float(_text(body, "Priority") or 1)),
    )


def parse_task_status_xml(xml_body: str) -> TaskStatusMsg:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}TaskStatus")
    return TaskStatusMsg(
        task_id=_text(body, "TaskID"),
        status=_text(body, "Status"),
        reason=_text(body, "Reason"),
        platform_id=_text(body, "PlatformID"),
        mission_plan_id=_text(body, "MissionPlanID"),
    )


def parse_killchain_xml(xml_body: str) -> KillChainState:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}KillChainState")
    return KillChainState(
        target_entity_id=_text(body, "TargetEntityID"),
        target_name=_text(body, "TargetName"),
        phase=_text(body, "Phase"),
        active_task_id=_text(body, "ActiveTaskID"),
        notes=_text(body, "Notes"),
    )


def parse_threat_picture_xml(xml_body: str) -> ThreatPictureUpdate:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}ThreatPictureUpdate")
    return ThreatPictureUpdate(
        air_threats=int(float(_text(body, "AirThreats") or 0)),
        surface_threats=int(float(_text(body, "SurfaceThreats") or 0)),
        active_cues=int(float(_text(body, "ActiveCues") or 0)),
        narrative=_text(body, "Narrative"),
    )
