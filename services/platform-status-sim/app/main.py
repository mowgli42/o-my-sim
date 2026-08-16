"""Platform status sim — OMS-style PlatformStatusReport on uci.platform.status."""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path

from fastapi import FastAPI

from uci_common.gw_messages import PlatformStatusReport, build_platform_status_xml, parse_task_status_xml, parse_task_xml
from uci_common.gulfwar_sim.feeds import platform_status
from uci_common.gulfwar_sim.sensor_runtime import SensorSimRuntime
from uci_common.mission_plan_ingest import get_mission_plan_store
from uci_common.platform_comm_state import get_platform_comm_state
from uci_common.platform_routes import init_platform_position as init_route_pos
from uci_common.topics import (
    COMMLINK_TOPICS,
    TOPIC_PLATFORM_ROUTE,
    TOPIC_PLATFORM_STATUS,
    TOPIC_ROUTE,
    TOPIC_TASK,
    TOPIC_TASK_STATUS,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("platform-status-sim")

app = FastAPI(title="Platform Status Sim", version="0.1.0")
runtime = SensorSimRuntime()
_comm_state = get_platform_comm_state()
_plan_store = get_mission_plan_store()
_published = 0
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


def _apply_mission_routes(bundle: dict) -> list[str]:
    plan = _plan_store.ingest_routes_v1(bundle, activate=True)
    updated = _plan_store.apply_to_scenario(runtime.scenario, mission_plan_id=plan.mission_plan_id)
    _reinit_platform_positions(updated)
    logger.info(
        "MissionPlan %s applied to %d platforms",
        plan.mission_plan_id,
        len(updated),
    )
    return updated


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
            _apply_mission_routes(data)
        elif isinstance(data, dict) and (data.get("waypoints") or data.get("Waypoint")):
            _plan_store.ingest_route_plan_dict(data)
            updated = _plan_store.apply_to_scenario(runtime.scenario)
            _reinit_platform_positions(updated)
    except Exception:
        logger.exception("platform-status mission-route handler error")


def _on_clock(sim: float) -> None:
    global _published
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
        if not meta.get("mission_plan_id"):
            meta["mission_plan_id"] = _plan_store.mission_plan_id_for(pid)
        if not meta.get("route_name"):
            rn = _plan_store.route_name_for(pid)
            if rn:
                meta["route_name"] = rn
        ps = PlatformStatusReport(**meta)
        runtime.bus.publish(TOPIC_PLATFORM_STATUS, build_platform_status_xml(ps))
        _published += 1


runtime.on_clock(_on_clock)


def _maybe_load_routes_file() -> None:
    path = os.environ.get("MISSION_PLAN_ROUTES_PATH", "").strip()
    if not path:
        return
    p = Path(path)
    if not p.is_file():
        logger.warning("MISSION_PLAN_ROUTES_PATH not found: %s", path)
        return
    plan = _plan_store.load_routes_file(p, activate=True)
    updated = _plan_store.apply_to_scenario(runtime.scenario, mission_plan_id=plan.mission_plan_id)
    _reinit_platform_positions(updated)
    logger.info("Loaded MissionPlan routes from %s (%d platforms)", path, len(updated))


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
    logger.info("Subscribed to commlink topics: %s", ", ".join(COMMLINK_TOPICS))
    logger.info("Subscribed to mission route topics: %s, %s", TOPIC_ROUTE, TOPIC_PLATFORM_ROUTE)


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
        "mission_route_platforms": len(active.route_plans) if active else 0,
    }
