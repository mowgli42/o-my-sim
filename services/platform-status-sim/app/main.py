"""Platform status sim — OMS-style PlatformStatusReport on uci.platform.status."""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path

from fastapi import FastAPI

from uci_common.gw_messages import (
    PlatformStatusReport,
    TaskStatusMsg,
    build_platform_status_xml,
    build_task_status_xml,
    parse_task_status_xml,
    parse_task_xml,
)
from uci_common.gulfwar_sim.feeds import platform_status
from uci_common.gulfwar_sim.sensor_runtime import SensorSimRuntime
from uci_common.mission_plan_ingest import get_mission_plan_store
from uci_common.mission_plan_messages import (
    build_mission_plan_activation_status_xml,
    build_mission_plan_execution_xml,
    build_route_modification_request_status_xml,
    build_route_plan_xml,
    build_task_cancel_command_status_xml,
    parse_mission_plan_activation_xml,
    parse_route_modification_request_xml,
    parse_task_cancel_command_xml,
    parse_task_command_xml,
)
from uci_common.platform_comm_state import get_platform_comm_state
from uci_common.platform_routes import init_platform_position as init_route_pos
from uci_common.topics import (
    COMMLINK_TOPICS,
    TOPIC_MISSION_PLAN_ACTIVATION,
    TOPIC_MISSION_PLAN_ACTIVATION_STATUS,
    TOPIC_MISSION_PLAN_EXECUTION,
    TOPIC_PLATFORM_ROUTE,
    TOPIC_PLATFORM_STATUS,
    TOPIC_ROUTE,
    TOPIC_ROUTE_MODIFICATION,
    TOPIC_ROUTE_PLAN,
    TOPIC_TASK,
    TOPIC_TASK_CANCEL,
    TOPIC_TASK_COMMAND,
    TOPIC_TASK_STATUS,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("platform-status-sim")

app = FastAPI(title="Platform Status Sim", version="0.1.0")
runtime = SensorSimRuntime()
_comm_state = get_platform_comm_state()
_plan_store = get_mission_plan_store()
_published = 0
_activation_acks = 0
_execution_published = 0
_platform_tasks: dict[str, str] = {}
_platform_active_count: dict[str, int] = {}


def _sync_task(platform_id: str, task_id: str, *, increment: bool) -> None:
    if not platform_id:
        return
    if increment:
        _platform_tasks[platform_id] = task_id
        _platform_active_count[platform_id] = _platform_active_count.get(platform_id, 0) + 1
    else:
        _platform_active_count[platform_id] = max(0, _platform_active_count.get(platform_id, 1) - 1)
        if _platform_active_count.get(platform_id, 0) == 0:
            _platform_tasks.pop(platform_id, None)


def _reinit_platform_positions(platform_ids: list[str]) -> None:
    by_id = {p["platformId"]: p for p in runtime.scenario.get("coalitionPlatforms", [])}
    for pid in platform_ids:
        plat = by_id.get(pid)
        if plat is None:
            continue
        runtime.positions[pid] = init_route_pos(plat)


def _apply_mission_routes(bundle: dict, *, activate: bool = False) -> list[str]:
    plan = _plan_store.ingest_routes_v1(bundle, activate=activate)
    updated = _plan_store.apply_to_scenario(
        runtime.scenario,
        mission_plan_id=plan.mission_plan_id,
        start_sim_minutes=runtime.sim_minutes if activate else 0.0,
    )
    _reinit_platform_positions(updated)
    logger.info(
        "MissionPlan %s ingested (%s) for %d platforms",
        plan.mission_plan_id,
        "activated" if activate else "persisted",
        len(updated),
    )
    return updated


def _publish_activation_status(status) -> None:
    global _activation_acks
    runtime.bus.publish(
        TOPIC_MISSION_PLAN_ACTIVATION_STATUS,
        build_mission_plan_activation_status_xml(status),
    )
    _activation_acks += 1


def _handle_task_bus(topic: str, xml_body: str) -> None:
    try:
        if topic == TOPIC_TASK:
            t = parse_task_xml(xml_body)
            if t.assigned_platform_id:
                _sync_task(t.assigned_platform_id, t.task_id, increment=True)
        elif topic == TOPIC_TASK_STATUS:
            ts = parse_task_status_xml(xml_body)
            if ts.status.upper() in ("COMPLETE", "ABORTED"):
                for pid, tid in list(_platform_tasks.items()):
                    if tid == ts.task_id:
                        _sync_task(pid, tid, increment=False)
                        break
    except Exception:
        logger.exception("platform-status task handler error")


def _handle_commlink_bus(topic: str, xml_body: str) -> None:
    _comm_state.ingest(topic, xml_body)


def _handle_mission_route_bus(topic: str, body: str) -> None:
    try:
        if topic not in (TOPIC_ROUTE, TOPIC_PLATFORM_ROUTE):
            return
        data = json.loads(body)
        if isinstance(data, dict) and data.get("schema") == "o-my.mission-plan.routes/v1":
            _apply_mission_routes(data, activate=False)
        elif isinstance(data, dict) and (data.get("waypoints") or data.get("Waypoint")):
            _plan_store.ingest_route_plan_dict(data)
            updated = _plan_store.apply_to_scenario(runtime.scenario)
            _reinit_platform_positions(updated)
    except Exception:
        logger.exception("platform-status mission-route handler error")


def _handle_activation_bus(topic: str, xml_body: str) -> None:
    try:
        if topic != TOPIC_MISSION_PLAN_ACTIVATION:
            return
        cmd = parse_mission_plan_activation_xml(xml_body)
        status = _plan_store.handle_activation(
            cmd.mission_plan_id,
            cmd.command,
            sim_minutes=runtime.sim_minutes,
        )
        if status.accepted and cmd.command.upper() == "ACTIVATE":
            updated = _plan_store.apply_to_scenario(
                runtime.scenario,
                mission_plan_id=cmd.mission_plan_id,
                start_sim_minutes=runtime.sim_minutes,
            )
            _reinit_platform_positions(updated)
        elif status.accepted and cmd.command.upper() == "DEACTIVATE":
            plan = _plan_store.get(cmd.mission_plan_id)
            if plan:
                by_id = {p["platformId"]: p for p in runtime.scenario.get("coalitionPlatforms", [])}
                for pid in plan.route_plans:
                    plat = by_id.get(pid)
                    if plat is not None:
                        plat.pop("missionPlanId", None)
        _publish_activation_status(status)
        logger.info(
            "Activation %s %s → accepted=%s state=%s",
            cmd.command,
            cmd.mission_plan_id,
            status.accepted,
            status.state,
        )
    except Exception:
        logger.exception("platform-status activation handler error")


def _message_type(xml_body: str) -> str:
    try:
        import xml.etree.ElementTree as ET

        root = ET.fromstring(xml_body)
        header = root.find("{urn:uci:standard:1.0}Header")
        if header is None:
            return ""
        el = header.find("{urn:uci:standard:1.0}MessageType")
        return (el.text or "").strip() if el is not None else ""
    except Exception:
        return ""


def _handle_in_mission_c2(topic: str, xml_body: str) -> None:
    try:
        msg_type = _message_type(xml_body)
        if topic == TOPIC_TASK_COMMAND:
            if msg_type and msg_type != "TaskCommand":
                return
            cmd = parse_task_command_xml(xml_body)
            ts, _plan = _plan_store.handle_task_command(cmd)
            runtime.bus.publish(TOPIC_TASK_STATUS, build_task_status_xml(ts))
            if ts.status == "IN_PROGRESS" and cmd.platform_id:
                _sync_task(cmd.platform_id, cmd.task_id, increment=True)
            logger.info("TaskCommand %s → TaskStatus %s", cmd.task_id, ts.status)
        elif topic == TOPIC_TASK_CANCEL:
            if msg_type and msg_type != "TaskCancelCommand":
                return
            cmd = parse_task_cancel_command_xml(xml_body)
            status = _plan_store.handle_task_cancel(cmd)
            runtime.bus.publish(TOPIC_TASK_CANCEL, build_task_cancel_command_status_xml(status))
            runtime.bus.publish(
                TOPIC_TASK_STATUS,
                build_task_status_xml(
                    TaskStatusMsg(
                        task_id=cmd.task_id,
                        status="ABORTED" if status.accepted else "IN_PROGRESS",
                        reason=status.reason,
                        platform_id=cmd.platform_id,
                        mission_plan_id=status.mission_plan_id,
                    )
                ),
            )
            if status.accepted and cmd.platform_id:
                _sync_task(cmd.platform_id, cmd.task_id, increment=False)
            logger.info("TaskCancel %s → accepted=%s", cmd.task_id, status.accepted)
        elif topic == TOPIC_ROUTE_MODIFICATION:
            if msg_type and msg_type != "RouteModificationRequest":
                return
            req = parse_route_modification_request_xml(xml_body)
            status, new_rp = _plan_store.handle_route_modification(req)
            runtime.bus.publish(
                TOPIC_ROUTE_MODIFICATION,
                build_route_modification_request_status_xml(status),
            )
            if status.accepted and new_rp is not None:
                updated = _plan_store.apply_to_scenario(
                    runtime.scenario,
                    mission_plan_id=req.mission_plan_id,
                    start_sim_minutes=runtime.sim_minutes,
                )
                _reinit_platform_positions([pid for pid in updated if pid == req.platform_id] or updated)
                runtime.bus.publish(
                    TOPIC_ROUTE_PLAN,
                    build_route_plan_xml(
                        route_plan_id=new_rp.route_plan_id,
                        platform_id=new_rp.platform_id,
                        route_name=new_rp.route_name,
                        waypoints=[
                            {
                                "name": wp.name,
                                "lat": wp.latitude,
                                "lon": wp.longitude,
                                "altitudeFeet": wp.altitude_feet,
                            }
                            for wp in new_rp.waypoints
                        ],
                        pattern=new_rp.pattern,
                        version=status.route_plan_version,
                        mission_plan_id=req.mission_plan_id,
                    ),
                )
            logger.info(
                "RouteModification %s → accepted=%s version=%s",
                req.platform_id,
                status.accepted,
                status.route_plan_version,
            )
    except Exception:
        logger.exception("platform-status in-mission C2 handler error")


def _on_clock(sim: float) -> None:
    global _published, _execution_published
    for plat in runtime.scenario.get("coalitionPlatforms", []):
        pid = plat["platformId"]
        meta = platform_status(
            plat,
            runtime.positions,
            sim,
            _platform_active_count.get(pid, 0),
            active_task_id=_platform_tasks.get(pid, ""),
            comm_subsystems=_comm_state.platform_subsystems(pid),
        )
        mp_id = _plan_store.mission_plan_id_for(pid)
        if mp_id:
            meta["mission_plan_id"] = mp_id
        elif not meta.get("mission_plan_id"):
            meta["mission_plan_id"] = ""
        rn = _plan_store.route_name_for(pid)
        if rn:
            meta["route_name"] = rn
        ps = PlatformStatusReport(**meta)
        runtime.bus.publish(TOPIC_PLATFORM_STATUS, build_platform_status_xml(ps))
        _published += 1

    for ex in _plan_store.coarse_execution_statuses(sim):
        runtime.bus.publish(TOPIC_MISSION_PLAN_EXECUTION, build_mission_plan_execution_xml(ex))
        _execution_published += 1


runtime.on_clock(_on_clock)


def _maybe_load_routes_file() -> None:
    path = os.environ.get("MISSION_PLAN_ROUTES_PATH", "").strip()
    if not path:
        return
    p = Path(path)
    if not p.is_file():
        logger.warning("MISSION_PLAN_ROUTES_PATH not found: %s", path)
        return
    # Persist only — ACTIVATE command required for MissionPlanID on PlatformStatus
    auto = os.environ.get("MISSION_PLAN_AUTO_ACTIVATE", "").strip().lower() in ("1", "true", "yes")
    plan = _plan_store.load_routes_file(p, activate=auto)
    updated = _plan_store.apply_to_scenario(
        runtime.scenario,
        mission_plan_id=plan.mission_plan_id,
        start_sim_minutes=0.0,
    )
    _reinit_platform_positions(updated)
    logger.info(
        "Loaded MissionPlan routes from %s (%d platforms, auto_activate=%s)",
        path,
        len(updated),
        auto,
    )


@app.on_event("startup")
def startup() -> None:
    _maybe_load_routes_file()
    runtime.start()
    threading.Thread(
        target=lambda: runtime.bus.subscribe([TOPIC_TASK, TOPIC_TASK_STATUS], _handle_task_bus),
        daemon=True,
    ).start()
    threading.Thread(
        target=lambda: runtime.bus.subscribe(COMMLINK_TOPICS, _handle_commlink_bus),
        daemon=True,
    ).start()
    threading.Thread(
        target=lambda: runtime.bus.subscribe([TOPIC_ROUTE, TOPIC_PLATFORM_ROUTE], _handle_mission_route_bus),
        daemon=True,
    ).start()
    threading.Thread(
        target=lambda: runtime.bus.subscribe([TOPIC_MISSION_PLAN_ACTIVATION], _handle_activation_bus),
        daemon=True,
    ).start()
    threading.Thread(
        target=lambda: runtime.bus.subscribe(
            [TOPIC_TASK_COMMAND, TOPIC_TASK_CANCEL, TOPIC_ROUTE_MODIFICATION],
            _handle_in_mission_c2,
        ),
        daemon=True,
    ).start()
    logger.info("Subscribed to commlink topics: %s", ", ".join(COMMLINK_TOPICS))
    logger.info("Subscribed to mission route topics: %s, %s", TOPIC_ROUTE, TOPIC_PLATFORM_ROUTE)
    logger.info("Subscribed to activation topic: %s", TOPIC_MISSION_PLAN_ACTIVATION)
    logger.info(
        "Subscribed to in-mission C2: %s, %s, %s",
        TOPIC_TASK_COMMAND,
        TOPIC_TASK_CANCEL,
        TOPIC_ROUTE_MODIFICATION,
    )


@app.get("/health")
def health() -> dict:
    comm_platforms = _comm_state.all_platform_subsystems()
    active = _plan_store.active
    return {
        "status": "ok",
        "service": "platform-status-sim",
        "published": _published,
        "sim_minutes": runtime.sim_minutes,
        "platforms": len(runtime.scenario.get("coalitionPlatforms", [])),
        "tasked_platforms": len(_platform_tasks),
        "commlink_platforms": len(comm_platforms),
        "mission_plan_id": active.mission_plan_id if active else "",
        "mission_plan_activated": bool(active and active.activated),
        "mission_route_platforms": len(active.route_plans) if active else 0,
        "activation_acks": _activation_acks,
        "execution_published": _execution_published,
    }
