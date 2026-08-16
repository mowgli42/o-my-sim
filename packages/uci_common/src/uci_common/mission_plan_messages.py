"""MissionPlan activation / execution UCI-lite messages (hop 3).

Namespace matches o-my-mission-plan ``urn:omy:mission:1.0`` so plan-monitor
and COP can join on MissionPlanID / CorrelationID.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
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
