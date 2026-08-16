"""MissionPlan activation / execution UCI-lite messages (hop 3).

Namespace matches o-my-mission-plan ``urn:omy:mission:1.0`` so plan-monitor
and COP can join on MissionPlanID / CorrelationID.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

NS_UCI = "urn:uci:standard:1.0"
NS_MP = "urn:omy:mission:1.0"

ET.register_namespace("uci", NS_UCI)
ET.register_namespace("mp", NS_MP)

ACTIVATION_STATES = ("ACTIVATING", "EXECUTING", "REJECTED")
EXECUTION_STATES = ("PLANNED", "ACTIVATING", "EXECUTING", "ON_PLAN", "OFF_PLAN", "COMPLETE", "ABORTED")


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _q(tag: str, ns: str, text: str | float | int | bool) -> ET.Element:
    el = ET.Element(f"{{{ns}}}{tag}")
    el.text = str(text).lower() if isinstance(text, bool) else str(text)
    return el


def _xml(root: ET.Element) -> str:
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


def _header(msg_type: str, sender: str, *, correlation_id: str = "") -> ET.Element:
    root = ET.Element(f"{{{NS_UCI}}}Message")
    header = ET.SubElement(root, f"{{{NS_UCI}}}Header")
    header.append(_q("MessageID", NS_UCI, f"MP-{uuid4().hex[:12].upper()}"))
    header.append(_q("Timestamp", NS_UCI, _utc_now()))
    header.append(_q("Sender", NS_UCI, sender))
    header.append(_q("MessageType", NS_UCI, msg_type))
    if correlation_id:
        header.append(_q("CorrelationID", NS_UCI, correlation_id))
    return root


def _text(el: ET.Element | None, local: str, ns: str = NS_MP) -> str:
    if el is None:
        return ""
    child = el.find(f"{{{ns}}}{local}")
    return (child.text or "").strip() if child is not None else ""


@dataclass
class MissionPlanActivation:
    mission_plan_id: str
    command: str  # ACTIVATE | DEACTIVATE
    sim_time_zero: str = ""
    correlation_id: str = ""


@dataclass
class MissionPlanActivationStatus:
    mission_plan_id: str
    accepted: bool
    state: str
    reason: str = ""
    correlation_id: str = ""


@dataclass
class MissionPlanExecutionStatus:
    mission_plan_id: str
    platform_id: str
    state: str
    in_mission_retask: bool = False
    cross_track_nm: float = 0.0
    along_track_nm: float = 0.0
    deviation_severity: str = "NONE"
    active_task_id: str = ""
    planned_task_id: str = ""
    detail: str = ""
    correlation_id: str = ""


def build_mission_plan_activation_xml(cmd: MissionPlanActivation, sender: str = "scenario-director") -> str:
    corr = cmd.correlation_id or cmd.mission_plan_id
    root = _header("MissionPlanActivation", sender, correlation_id=corr)
    body = ET.SubElement(root, f"{{{NS_MP}}}MissionPlanActivation")
    body.append(_q("MissionPlanID", NS_MP, cmd.mission_plan_id))
    body.append(_q("Command", NS_MP, cmd.command.upper()))
    if cmd.sim_time_zero:
        body.append(_q("SimTimeZero", NS_MP, cmd.sim_time_zero))
    return _xml(root)


def build_mission_plan_activation_status_xml(
    status: MissionPlanActivationStatus, sender: str = "platform-status-sim"
) -> str:
    corr = status.correlation_id or status.mission_plan_id
    root = _header("MissionPlanActivationStatus", sender, correlation_id=corr)
    body = ET.SubElement(root, f"{{{NS_MP}}}MissionPlanActivationStatus")
    body.append(_q("MissionPlanID", NS_MP, status.mission_plan_id))
    body.append(_q("Accepted", NS_MP, status.accepted))
    body.append(_q("State", NS_MP, status.state))
    if status.reason:
        body.append(_q("Reason", NS_MP, status.reason))
    return _xml(root)


def build_mission_plan_execution_xml(
    status: MissionPlanExecutionStatus, sender: str = "platform-status-sim"
) -> str:
    corr = status.correlation_id or status.mission_plan_id
    root = _header("MissionPlanExecutionStatus", sender, correlation_id=corr)
    body = ET.SubElement(root, f"{{{NS_MP}}}MissionPlanExecutionStatus")
    body.append(_q("MissionPlanID", NS_MP, status.mission_plan_id))
    body.append(_q("PlatformID", NS_MP, status.platform_id))
    body.append(_q("State", NS_MP, status.state))
    body.append(_q("CrossTrackNm", NS_MP, round(status.cross_track_nm, 3)))
    body.append(_q("AlongTrackNm", NS_MP, round(status.along_track_nm, 3)))
    body.append(_q("DeviationSeverity", NS_MP, status.deviation_severity))
    if status.active_task_id:
        body.append(_q("ActiveTaskID", NS_MP, status.active_task_id))
    if status.planned_task_id:
        body.append(_q("PlannedTaskID", NS_MP, status.planned_task_id))
    body.append(_q("InMissionRetask", NS_MP, status.in_mission_retask))
    if status.detail:
        body.append(_q("Detail", NS_MP, status.detail))
    return _xml(root)


def parse_mission_plan_activation_xml(xml_body: str) -> MissionPlanActivation:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_MP}}}MissionPlanActivation")
    if body is None:
        # Tolerate Command suffix naming from some COP publishers
        body = root.find(f"{{{NS_MP}}}MissionPlanActivationCommand")
    if body is None:
        raise ValueError("Not a MissionPlanActivation")
    header = root.find(f"{{{NS_UCI}}}Header")
    corr = ""
    if header is not None:
        corr = header.findtext(f"{{{NS_UCI}}}CorrelationID", "") or ""
    return MissionPlanActivation(
        mission_plan_id=_text(body, "MissionPlanID"),
        command=_text(body, "Command") or "ACTIVATE",
        sim_time_zero=_text(body, "SimTimeZero"),
        correlation_id=corr,
    )


def parse_mission_plan_activation_status_xml(xml_body: str) -> MissionPlanActivationStatus:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_MP}}}MissionPlanActivationStatus")
    if body is None:
        raise ValueError("Not a MissionPlanActivationStatus")
    header = root.find(f"{{{NS_UCI}}}Header")
    corr = header.findtext(f"{{{NS_UCI}}}CorrelationID", "") if header is not None else ""
    accepted_raw = _text(body, "Accepted").lower()
    return MissionPlanActivationStatus(
        mission_plan_id=_text(body, "MissionPlanID"),
        accepted=accepted_raw in ("true", "1", "yes"),
        state=_text(body, "State"),
        reason=_text(body, "Reason"),
        correlation_id=corr or "",
    )


def parse_mission_plan_execution_xml(xml_body: str) -> MissionPlanExecutionStatus:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_MP}}}MissionPlanExecutionStatus")
    if body is None:
        raise ValueError("Not a MissionPlanExecutionStatus")
    header = root.find(f"{{{NS_UCI}}}Header")
    corr = header.findtext(f"{{{NS_UCI}}}CorrelationID", "") if header is not None else ""
    return MissionPlanExecutionStatus(
        mission_plan_id=_text(body, "MissionPlanID"),
        platform_id=_text(body, "PlatformID"),
        state=_text(body, "State"),
        cross_track_nm=float(_text(body, "CrossTrackNm") or 0),
        along_track_nm=float(_text(body, "AlongTrackNm") or 0),
        deviation_severity=_text(body, "DeviationSeverity") or "NONE",
        active_task_id=_text(body, "ActiveTaskID"),
        planned_task_id=_text(body, "PlannedTaskID"),
        in_mission_retask=_text(body, "InMissionRetask").lower() in ("true", "1", "yes"),
        detail=_text(body, "Detail"),
        correlation_id=corr or "",
    )


@dataclass
class TaskCommand:
    command_id: str
    task_id: str
    platform_id: str
    role: str
    target_entity_id: str
    mission_plan_id: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    reason: str = ""
    correlation_id: str = ""


@dataclass
class TaskCancelCommand:
    command_id: str
    task_id: str
    platform_id: str = ""
    mission_plan_id: str = ""
    reason: str = ""
    correlation_id: str = ""


@dataclass
class TaskCancelCommandStatus:
    command_id: str
    task_id: str
    accepted: bool
    reason: str = ""
    mission_plan_id: str = ""
    correlation_id: str = ""


@dataclass
class RouteModificationRequest:
    request_id: str
    mission_plan_id: str
    platform_id: str
    route_plan_id: str = ""
    route_name: str = ""
    waypoints: list[dict] = field(default_factory=list)
    correlation_id: str = ""


@dataclass
class RouteModificationRequestStatus:
    request_id: str
    mission_plan_id: str
    platform_id: str
    accepted: bool
    new_route_plan_id: str = ""
    route_plan_version: int = 0
    reason: str = ""
    correlation_id: str = ""


def build_task_command_xml(cmd: TaskCommand, sender: str = "battlespace-display") -> str:
    corr = cmd.correlation_id or cmd.mission_plan_id or cmd.command_id
    root = _header("TaskCommand", sender, correlation_id=corr)
    body = ET.SubElement(root, f"{{{NS_MP}}}TaskCommand")
    body.append(_q("CommandID", NS_MP, cmd.command_id))
    body.append(_q("TaskID", NS_MP, cmd.task_id))
    body.append(_q("PlatformID", NS_MP, cmd.platform_id))
    body.append(_q("Role", NS_MP, cmd.role))
    body.append(_q("TargetEntityID", NS_MP, cmd.target_entity_id))
    if cmd.mission_plan_id:
        body.append(_q("MissionPlanID", NS_MP, cmd.mission_plan_id))
    if cmd.reason:
        body.append(_q("Reason", NS_MP, cmd.reason))
    if cmd.latitude or cmd.longitude:
        loc = ET.SubElement(body, f"{{{NS_MP}}}Location")
        loc.append(_q("Latitude", NS_MP, round(cmd.latitude, 5)))
        loc.append(_q("Longitude", NS_MP, round(cmd.longitude, 5)))
    return _xml(root)


def parse_task_command_xml(xml_body: str) -> TaskCommand:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_MP}}}TaskCommand")
    if body is None:
        raise ValueError("Not a TaskCommand")
    header = root.find(f"{{{NS_UCI}}}Header")
    corr = header.findtext(f"{{{NS_UCI}}}CorrelationID", "") if header is not None else ""
    loc = body.find(f"{{{NS_MP}}}Location")
    return TaskCommand(
        command_id=_text(body, "CommandID"),
        task_id=_text(body, "TaskID"),
        platform_id=_text(body, "PlatformID"),
        role=_text(body, "Role"),
        target_entity_id=_text(body, "TargetEntityID"),
        mission_plan_id=_text(body, "MissionPlanID"),
        latitude=float(_text(loc, "Latitude") or 0) if loc is not None else 0.0,
        longitude=float(_text(loc, "Longitude") or 0) if loc is not None else 0.0,
        reason=_text(body, "Reason"),
        correlation_id=corr or "",
    )


def build_task_cancel_command_xml(cmd: TaskCancelCommand, sender: str = "battlespace-display") -> str:
    corr = cmd.correlation_id or cmd.mission_plan_id or cmd.command_id
    root = _header("TaskCancelCommand", sender, correlation_id=corr)
    body = ET.SubElement(root, f"{{{NS_MP}}}TaskCancelCommand")
    body.append(_q("CommandID", NS_MP, cmd.command_id))
    body.append(_q("TaskID", NS_MP, cmd.task_id))
    if cmd.platform_id:
        body.append(_q("PlatformID", NS_MP, cmd.platform_id))
    if cmd.mission_plan_id:
        body.append(_q("MissionPlanID", NS_MP, cmd.mission_plan_id))
    if cmd.reason:
        body.append(_q("Reason", NS_MP, cmd.reason))
    return _xml(root)


def parse_task_cancel_command_xml(xml_body: str) -> TaskCancelCommand:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_MP}}}TaskCancelCommand")
    if body is None:
        raise ValueError("Not a TaskCancelCommand")
    header = root.find(f"{{{NS_UCI}}}Header")
    corr = header.findtext(f"{{{NS_UCI}}}CorrelationID", "") if header is not None else ""
    return TaskCancelCommand(
        command_id=_text(body, "CommandID"),
        task_id=_text(body, "TaskID"),
        platform_id=_text(body, "PlatformID"),
        mission_plan_id=_text(body, "MissionPlanID"),
        reason=_text(body, "Reason"),
        correlation_id=corr or "",
    )


def build_task_cancel_command_status_xml(
    status: TaskCancelCommandStatus, sender: str = "platform-status-sim"
) -> str:
    corr = status.correlation_id or status.mission_plan_id or status.command_id
    root = _header("TaskCancelCommandStatus", sender, correlation_id=corr)
    body = ET.SubElement(root, f"{{{NS_MP}}}TaskCancelCommandStatus")
    body.append(_q("CommandID", NS_MP, status.command_id))
    body.append(_q("TaskID", NS_MP, status.task_id))
    body.append(_q("Accepted", NS_MP, status.accepted))
    if status.reason:
        body.append(_q("Reason", NS_MP, status.reason))
    if status.mission_plan_id:
        body.append(_q("MissionPlanID", NS_MP, status.mission_plan_id))
    return _xml(root)


def parse_task_cancel_command_status_xml(xml_body: str) -> TaskCancelCommandStatus:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_MP}}}TaskCancelCommandStatus")
    if body is None:
        raise ValueError("Not a TaskCancelCommandStatus")
    header = root.find(f"{{{NS_UCI}}}Header")
    corr = header.findtext(f"{{{NS_UCI}}}CorrelationID", "") if header is not None else ""
    return TaskCancelCommandStatus(
        command_id=_text(body, "CommandID"),
        task_id=_text(body, "TaskID"),
        accepted=_text(body, "Accepted").lower() in ("true", "1", "yes"),
        reason=_text(body, "Reason"),
        mission_plan_id=_text(body, "MissionPlanID"),
        correlation_id=corr or "",
    )


def build_route_modification_request_xml(
    req: RouteModificationRequest, sender: str = "battlespace-display"
) -> str:
    corr = req.correlation_id or req.mission_plan_id or req.request_id
    root = _header("RouteModificationRequest", sender, correlation_id=corr)
    body = ET.SubElement(root, f"{{{NS_MP}}}RouteModificationRequest")
    body.append(_q("RequestID", NS_MP, req.request_id))
    body.append(_q("MissionPlanID", NS_MP, req.mission_plan_id))
    body.append(_q("PlatformID", NS_MP, req.platform_id))
    if req.route_plan_id:
        body.append(_q("RoutePlanID", NS_MP, req.route_plan_id))
    if req.route_name:
        body.append(_q("RouteName", NS_MP, req.route_name))
    wps = ET.SubElement(body, f"{{{NS_MP}}}Waypoints")
    for wp in req.waypoints:
        node = ET.SubElement(wps, f"{{{NS_MP}}}Waypoint")
        name = wp.get("name") or wp.get("Name") or wp.get("id") or ""
        if name:
            node.append(_q("Name", NS_MP, name))
        node.append(_q("Latitude", NS_MP, round(float(wp.get("lat", wp.get("Latitude", 0))), 5)))
        node.append(_q("Longitude", NS_MP, round(float(wp.get("lon", wp.get("Longitude", 0))), 5)))
        alt = wp.get("altitudeFeet", wp.get("AltitudeFeet", 20000))
        node.append(_q("AltitudeFeet", NS_MP, int(float(alt))))
    return _xml(root)


def parse_route_modification_request_xml(xml_body: str) -> RouteModificationRequest:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_MP}}}RouteModificationRequest")
    if body is None:
        raise ValueError("Not a RouteModificationRequest")
    header = root.find(f"{{{NS_UCI}}}Header")
    corr = header.findtext(f"{{{NS_UCI}}}CorrelationID", "") if header is not None else ""
    wps_el = body.find(f"{{{NS_MP}}}Waypoints")
    waypoints: list[dict] = []
    for node in wps_el.findall(f"{{{NS_MP}}}Waypoint") if wps_el is not None else []:
        waypoints.append(
            {
                "name": _text(node, "Name"),
                "lat": float(_text(node, "Latitude") or 0),
                "lon": float(_text(node, "Longitude") or 0),
                "altitudeFeet": float(_text(node, "AltitudeFeet") or 20000),
            }
        )
    return RouteModificationRequest(
        request_id=_text(body, "RequestID"),
        mission_plan_id=_text(body, "MissionPlanID"),
        platform_id=_text(body, "PlatformID"),
        route_plan_id=_text(body, "RoutePlanID"),
        route_name=_text(body, "RouteName"),
        waypoints=waypoints,
        correlation_id=corr or "",
    )


def build_route_modification_request_status_xml(
    status: RouteModificationRequestStatus, sender: str = "platform-status-sim"
) -> str:
    corr = status.correlation_id or status.mission_plan_id or status.request_id
    root = _header("RouteModificationRequestStatus", sender, correlation_id=corr)
    body = ET.SubElement(root, f"{{{NS_MP}}}RouteModificationRequestStatus")
    body.append(_q("RequestID", NS_MP, status.request_id))
    body.append(_q("MissionPlanID", NS_MP, status.mission_plan_id))
    body.append(_q("PlatformID", NS_MP, status.platform_id))
    body.append(_q("Accepted", NS_MP, status.accepted))
    if status.new_route_plan_id:
        body.append(_q("NewRoutePlanID", NS_MP, status.new_route_plan_id))
    if status.route_plan_version:
        body.append(_q("RoutePlanVersion", NS_MP, status.route_plan_version))
    if status.reason:
        body.append(_q("Reason", NS_MP, status.reason))
    return _xml(root)


def parse_route_modification_request_status_xml(xml_body: str) -> RouteModificationRequestStatus:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_MP}}}RouteModificationRequestStatus")
    if body is None:
        raise ValueError("Not a RouteModificationRequestStatus")
    header = root.find(f"{{{NS_UCI}}}Header")
    corr = header.findtext(f"{{{NS_UCI}}}CorrelationID", "") if header is not None else ""
    return RouteModificationRequestStatus(
        request_id=_text(body, "RequestID"),
        mission_plan_id=_text(body, "MissionPlanID"),
        platform_id=_text(body, "PlatformID"),
        accepted=_text(body, "Accepted").lower() in ("true", "1", "yes"),
        new_route_plan_id=_text(body, "NewRoutePlanID"),
        route_plan_version=int(float(_text(body, "RoutePlanVersion") or 0)),
        reason=_text(body, "Reason"),
        correlation_id=corr or "",
    )


def build_route_plan_xml(
    *,
    route_plan_id: str,
    platform_id: str,
    route_name: str,
    waypoints: list[dict],
    pattern: str = "transit",
    version: int = 1,
    mission_plan_id: str = "",
    sender: str = "platform-status-sim",
) -> str:
    corr = mission_plan_id or route_plan_id
    root = _header("RoutePlan", sender, correlation_id=corr)
    body = ET.SubElement(root, f"{{{NS_MP}}}RoutePlan")
    body.append(_q("RoutePlanID", NS_MP, route_plan_id))
    body.append(_q("PlatformID", NS_MP, platform_id))
    body.append(_q("RouteName", NS_MP, route_name))
    body.append(_q("Pattern", NS_MP, pattern))
    body.append(_q("Version", NS_MP, version))
    if mission_plan_id:
        body.append(_q("MissionPlanID", NS_MP, mission_plan_id))
    wps = ET.SubElement(body, f"{{{NS_MP}}}Waypoints")
    for wp in waypoints:
        node = ET.SubElement(wps, f"{{{NS_MP}}}Waypoint")
        name = wp.get("name") or ""
        if name:
            node.append(_q("Name", NS_MP, name))
        node.append(_q("Latitude", NS_MP, round(float(wp.get("lat", 0)), 5)))
        node.append(_q("Longitude", NS_MP, round(float(wp.get("lon", 0)), 5)))
        node.append(_q("AltitudeFeet", NS_MP, int(float(wp.get("altitudeFeet", 20000)))))
    return _xml(root)
