"""Platform status sim — OMS-style PlatformStatusReport on uci.platform.status."""

from __future__ import annotations

import logging
import threading

from fastapi import FastAPI

from uci_common.gw_messages import PlatformStatusReport, build_platform_status_xml, parse_task_status_xml, parse_task_xml
from uci_common.gulfwar_sim.feeds import platform_status
from uci_common.gulfwar_sim.sensor_runtime import SensorSimRuntime
from uci_common.platform_comm_state import get_platform_comm_state
from uci_common.topics import COMMLINK_TOPICS, TOPIC_PLATFORM_STATUS, TOPIC_TASK, TOPIC_TASK_STATUS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("platform-status-sim")

app = FastAPI(title="Platform Status Sim", version="0.1.0")
runtime = SensorSimRuntime()
_comm_state = get_platform_comm_state()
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
        ps = PlatformStatusReport(**meta)
        runtime.bus.publish(TOPIC_PLATFORM_STATUS, build_platform_status_xml(ps))
        _published += 1


runtime.on_clock(_on_clock)


@app.on_event("startup")
def startup() -> None:
    runtime.start()
    threading.Thread(
        target=lambda: runtime.bus.subscribe([TOPIC_TASK, TOPIC_TASK_STATUS], _handle_task_bus),
        daemon=True,
    ).start()
    threading.Thread(
        target=lambda: runtime.bus.subscribe(COMMLINK_TOPICS, _handle_commlink_bus),
        daemon=True,
    ).start()
    logger.info("Subscribed to commlink topics: %s", ", ".join(COMMLINK_TOPICS))


@app.get("/health")
def health() -> dict:
    comm_platforms = _comm_state.all_platform_subsystems()
    return {
        "status": "ok",
        "service": "platform-status-sim",
        "published": _published,
        "sim_minutes": runtime.sim_minutes,
        "platforms": len(runtime.scenario.get("coalitionPlatforms", [])),
        "tasked_platforms": len(_platform_tasks),
        "commlink_platforms": len(comm_platforms),
    }
