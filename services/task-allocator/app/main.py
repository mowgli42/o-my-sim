"""Task allocator — assigns coalition tasks from scenario events and UCI XML API requests."""

from __future__ import annotations

import logging
import threading

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

from uci_common.bus import RedisBus
from uci_common.gulfwar_sim.messages import parse_scenario_clock_xml, parse_scenario_event_xml
from uci_common.gw_messages import (
    TaskAllocation,
    build_task_xml,
    parse_correlated_entity_xml,
    parse_killchain_xml,
    parse_platform_status_xml,
    parse_signal_report_xml,
    parse_task_status_xml,
    parse_task_xml,
)
from uci_common.scenario import load_scenario
from uci_common.task_allocator import TaskAllocator
from uci_common.topics import (
    TOPIC_CORRELATED,
    TOPIC_KILLCHAIN,
    TOPIC_PLATFORM_STATUS,
    TOPIC_SCENARIO_CLOCK,
    TOPIC_SCENARIO_EVENT,
    TOPIC_SIGNAL_REPORT,
    TOPIC_TASK,
    TOPIC_TASK_STATUS,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("task-allocator")

app = FastAPI(title="Task Allocator", version="0.1.0")
bus = RedisBus()
scenario = load_scenario()
allocator = TaskAllocator(scenario, publish=bus.publish)
# entity_meta seeded in TaskAllocator.__init__


class TaskRequestBody(BaseModel):
    target_entity_id: str
    role: str = "STRIKE"
    priority: int = 2


def _handle(topic: str, xml_body: str) -> None:
    try:
        if topic == TOPIC_SCENARIO_CLOCK:
            clock = parse_scenario_clock_xml(xml_body)
            allocator.set_sim_minutes(clock.sim_minutes)
        elif topic == TOPIC_SCENARIO_EVENT:
            ev = parse_scenario_event_xml(xml_body)
            if ev.event_type == "TASK_REQUEST" and ev.entity_id:
                allocator.request_task(ev.entity_id, ev.role or "STRIKE", ev.priority or 2)
            elif ev.event_type == "SCUD_LAUNCH" and ev.entity_id:
                allocator.promote_time_sensitive(ev.entity_id, trigger="SCUD_LAUNCH")
            elif ev.event_type == "POPUP_THREAT" and ev.entity_id:
                allocator.promote_time_sensitive(ev.entity_id, trigger="POPUP_THREAT", window_minutes=10.0)
            elif ev.event_type == "TST_ALERT" and ev.entity_id:
                allocator.promote_time_sensitive(
                    ev.entity_id,
                    trigger="TST_ALERT",
                    window_minutes=float(ev.priority or 12),
                )
        elif topic == TOPIC_KILLCHAIN:
            kc = parse_killchain_xml(xml_body)
            allocator.update_kill_chain(
                {
                    "target_entity_id": kc.target_entity_id,
                    "phase": kc.phase,
                    "active_task_id": kc.active_task_id,
                }
            )
        elif topic == TOPIC_PLATFORM_STATUS:
            allocator.update_platform(parse_platform_status_xml(xml_body))
        elif topic == TOPIC_CORRELATED:
            ent = parse_correlated_entity_xml(xml_body)
            allocator.update_entity(
                ent.entity_id,
                {
                    "entity_id": ent.entity_id,
                    "latitude": ent.latitude,
                    "longitude": ent.longitude,
                    "confidence": ent.confidence,
                    "affiliation": ent.affiliation,
                },
            )
        elif topic == TOPIC_SIGNAL_REPORT:
            sig = parse_signal_report_xml(xml_body)
            allocator.add_cue(
                {
                    "target_entity_id": sig.target_entity_id,
                    "semi_major_nm": sig.semi_major_nm,
                    "confidence": sig.confidence,
                }
            )
        elif topic == TOPIC_TASK:
            allocator.ingest_task(parse_task_xml(xml_body))
        elif topic == TOPIC_TASK_STATUS:
            allocator.ingest_task_status(parse_task_status_xml(xml_body))
    except Exception:
        logger.exception("task-allocator handler error on %s", topic)


@app.on_event("startup")
def startup() -> None:
    topics = [
        TOPIC_SCENARIO_CLOCK,
        TOPIC_SCENARIO_EVENT,
        TOPIC_PLATFORM_STATUS,
        TOPIC_CORRELATED,
        TOPIC_SIGNAL_REPORT,
        TOPIC_KILLCHAIN,
        TOPIC_TASK,
        TOPIC_TASK_STATUS,
    ]
    threading.Thread(target=lambda: bus.subscribe(topics, _handle), daemon=True).start()


def _allocate_from_event(ev) -> str:
    if ev.event_type != "TASK_REQUEST" or not ev.entity_id:
        raise HTTPException(400, "Expected ScenarioEvent TASK_REQUEST with EntityID")
    return allocator.request_task(ev.entity_id, ev.role or "STRIKE", int(ev.priority or 2))


@app.post("/api/task/request", response_model=None)
async def task_request(request: Request):
    """Accept JSON (legacy) or UCI ScenarioEvent XML (TASK_REQUEST) on the bus contract."""
    raw = await request.body()
    ct = (request.headers.get("content-type") or "").lower()
    if "xml" in ct:
        ev = parse_scenario_event_xml(raw.decode())
        task_id = _allocate_from_event(ev)
        ack = TaskAllocation(
            task_id=task_id,
            target_entity_id=ev.entity_id,
            assigned_platform_id="",
            role=ev.role or "STRIKE",
            priority=int(ev.priority or 2),
        )
        return Response(content=build_task_xml(ack), media_type="application/xml")
    try:
        body = TaskRequestBody.model_validate_json(raw)
    except Exception as exc:
        raise HTTPException(400, f"Invalid JSON body: {exc}") from exc
    task_id = allocator.request_task(body.target_entity_id, body.role, body.priority)
    return {"status": "ok", "task_id": task_id}


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "task-allocator",
        "tasks": len(allocator.state.tasks),
        "platforms": len(allocator.state.platforms),
    }
