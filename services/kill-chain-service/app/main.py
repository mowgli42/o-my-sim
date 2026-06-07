"""Kill-chain service — F2T2EA phase machine per HVT."""

from __future__ import annotations

import logging
import threading

from fastapi import FastAPI

from uci_common.bus import RedisBus
from uci_common.gulfwar_sim.messages import parse_scenario_event_xml
from uci_common.gw_messages import (
    parse_correlated_entity_xml,
    parse_killchain_xml,
    parse_signal_report_xml,
    parse_task_status_xml,
    parse_task_xml,
)
from uci_common.kill_chain_orchestrator import KillChainOrchestrator
from uci_common.scenario import load_scenario
from uci_common.topics import (
    TOPIC_CORRELATED,
    TOPIC_KILLCHAIN,
    TOPIC_SCENARIO_EVENT,
    TOPIC_SIGNAL_REPORT,
    TOPIC_TASK,
    TOPIC_TASK_STATUS,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("kill-chain-service")

app = FastAPI(title="Kill Chain Service", version="0.1.0")
bus = RedisBus()
orchestrator = KillChainOrchestrator(load_scenario(), publish=bus.publish)
_task_targets: dict[str, str] = {}


def _handle(topic: str, xml_body: str) -> None:
    try:
        if topic == TOPIC_SCENARIO_EVENT:
            ev = parse_scenario_event_xml(xml_body)
            if ev.event_type == "HVT_PHASE" and ev.entity_id and ev.phase:
                orchestrator.set_phase(ev.entity_id, ev.phase, ev.narrative)
            elif ev.event_type == "SCUD_LAUNCH":
                orchestrator.set_phase("HVT-SCUD-01", "Find", ev.narrative)
        elif topic == TOPIC_TASK:
            task = parse_task_xml(xml_body)
            if task.task_id and task.target_entity_id:
                _task_targets[task.task_id] = task.target_entity_id
                if task.assigned_platform_id:
                    orchestrator.on_task_assigned(
                        task.target_entity_id,
                        task.task_id,
                        task.role,
                        task.assigned_platform_id,
                    )
        elif topic == TOPIC_TASK_STATUS:
            ts = parse_task_status_xml(xml_body)
            eid = _task_targets.get(ts.task_id, "")
            if eid:
                orchestrator.on_task_status(ts, eid)
        elif topic == TOPIC_CORRELATED:
            ent = parse_correlated_entity_xml(xml_body)
            orchestrator.on_entity_confidence(ent.entity_id, ent.confidence)
        elif topic == TOPIC_SIGNAL_REPORT:
            sig = parse_signal_report_xml(xml_body)
            if sig.target_entity_id:
                orchestrator.on_signal_fix(sig.target_entity_id, sig.report_id)
        elif topic == TOPIC_KILLCHAIN:
            orchestrator.ingest_killchain(parse_killchain_xml(xml_body))
    except Exception:
        logger.exception("kill-chain handler error on %s", topic)


@app.on_event("startup")
def startup() -> None:
    topics = [
        TOPIC_SCENARIO_EVENT,
        TOPIC_TASK,
        TOPIC_TASK_STATUS,
        TOPIC_CORRELATED,
        TOPIC_SIGNAL_REPORT,
        TOPIC_KILLCHAIN,
    ]
    threading.Thread(target=lambda: bus.subscribe(topics, _handle), daemon=True).start()
    for kc in orchestrator.kill_chains.values():
        orchestrator._emit(kc)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "kill-chain-service",
        "kill_chains": len(orchestrator.kill_chains),
    }
