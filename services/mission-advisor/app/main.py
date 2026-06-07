"""Mission advisor — Phase A: UCI bus listener, rule engine, ISR auto-task, strike suggestions."""

from __future__ import annotations

import logging
import os
import re
import threading
import time
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from uci_common.agent_messages import AgentSuggestion, build_agent_suggestion_xml, parse_agent_suggestion_xml
from uci_common.advisor_state import AdvisorWorldState
from uci_common.bus import RedisBus
from uci_common.gw_messages import (
    TaskAllocation,
    build_task_xml,
    parse_correlated_entity_xml,
    parse_correlation_event_xml,
    parse_killchain_xml,
    parse_platform_status_xml,
    parse_signal_report_xml,
    parse_task_status_xml,
    parse_task_xml,
    parse_threat_picture_xml,
)
from uci_common.mission_advisor_rules import (
    action_to_isr_task_dict,
    action_to_suggestion_dict,
    evaluate_rules,
)
from uci_common.advisor_mcp import MCP_TOOL_DEFINITIONS, invoke_tool
from uci_common.llm_adapter import get_llm_adapter

_llm = get_llm_adapter()
from uci_common.topics import (
    ADVISOR_SUBSCRIBE_TOPICS,
    TOPIC_AGENT_SUGGESTION,
    TOPIC_CORRELATED,
    TOPIC_CORRELATION_EVENT,
    TOPIC_KILLCHAIN,
    TOPIC_PLATFORM_STATUS,
    TOPIC_SCENARIO_CLOCK,
    TOPIC_SIGNAL_REPORT,
    TOPIC_TASK,
    TOPIC_TASK_STATUS,
    TOPIC_THREAT_PICTURE,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mission-advisor")

app = FastAPI(title="Mission Advisor", version="0.1.0", description="Phase A — rule-based OMS/UCI advisor")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

bus = RedisBus()
state = AdvisorWorldState()
_lock = threading.Lock()
_auto_isr = os.getenv("ADVISOR_AUTO_ISR", "1").lower() in ("1", "true", "yes")
_suggest_strike = os.getenv("ADVISOR_SUGGEST_STRIKE", "1").lower() in ("1", "true", "yes")
_eval_interval = float(os.getenv("ADVISOR_EVAL_INTERVAL_SEC", "1.0"))


def _parse_clock(xml_body: str) -> float:
    m = re.search(r'simMinutes="([0-9.]+)"', xml_body)
    if m:
        return float(m.group(1))
    return state.sim_minutes


def _on_message(topic: str, xml_body: str) -> None:
    try:
        with _lock:
            if topic == TOPIC_CORRELATED:
                ent = parse_correlated_entity_xml(xml_body)
                state.entities[ent.entity_id] = {
                    "entity_id": ent.entity_id,
                    "latitude": ent.latitude,
                    "longitude": ent.longitude,
                    "domain": ent.domain,
                    "affiliation": ent.affiliation,
                    "platform_type": ent.platform_type,
                    "confidence": ent.confidence,
                    "sources": ent.contributor_track_ids,
                }
            elif topic == TOPIC_KILLCHAIN:
                kc = parse_killchain_xml(xml_body)
                state.kill_chains[kc.target_entity_id] = {
                    "target_entity_id": kc.target_entity_id,
                    "target_name": kc.target_name,
                    "phase": kc.phase,
                    "active_task_id": kc.active_task_id,
                    "notes": kc.notes,
                }
            elif topic == TOPIC_TASK:
                t = parse_task_xml(xml_body)
                if t.assigned_platform_id and "ADV-ISR" not in t.task_id:
                    state.tasks[t.task_id] = {
                        "task_id": t.task_id,
                        "target_entity_id": t.target_entity_id,
                        "assigned_platform_id": t.assigned_platform_id,
                        "role": t.role,
                        "priority": t.priority,
                        "status": "ASSIGNED",
                        "lifecycle_state": "ASSIGNMENT",
                        "assigned_at_sim": state.sim_minutes,
                    }
            elif topic == TOPIC_TASK_STATUS:
                ts = parse_task_status_xml(xml_body)
                if ts.task_id in state.tasks:
                    state.tasks[ts.task_id]["status"] = ts.status
                    if ts.status in ("COMPLETE", "IN_PROGRESS"):
                        state.tasks[ts.task_id]["lifecycle_state"] = (
                            "EXECUTED" if ts.status == "COMPLETE" else "ACCEPTED"
                        )
            elif topic == TOPIC_PLATFORM_STATUS:
                p = parse_platform_status_xml(xml_body)
                state.platforms[p.platform_id] = {
                    "platform_id": p.platform_id,
                    "callsign": p.callsign,
                    "platform_type": p.platform_type,
                    "latitude": p.latitude,
                    "longitude": p.longitude,
                    "fuel_percent": p.fuel_percent,
                    "capabilities": _capabilities_for_type(p.platform_type),
                }
            elif topic == TOPIC_SIGNAL_REPORT:
                sig = parse_signal_report_xml(xml_body)
                state.cues.append(
                    {
                        "report_id": sig.report_id,
                        "target_entity_id": sig.target_entity_id,
                        "semi_major_nm": sig.semi_major_nm,
                        "confidence": sig.confidence,
                        "sim_minutes": state.sim_minutes,
                    }
                )
                if len(state.cues) > 40:
                    state.cues.pop(0)
            elif topic == TOPIC_CORRELATION_EVENT:
                ev = parse_correlation_event_xml(xml_body)
                state.log_action(
                    {
                        "type": "correlation",
                        "event_type": ev.event_type,
                        "entity_id": ev.entity_id,
                        "track_id": ev.track_id,
                    }
                )
            elif topic == TOPIC_THREAT_PICTURE:
                tp = parse_threat_picture_xml(xml_body)
                state.narrative = tp.narrative
            elif topic == TOPIC_SCENARIO_CLOCK:
                state.sim_minutes = _parse_clock(xml_body)
    except Exception:
        logger.exception("Failed to handle %s", topic)


def _capabilities_for_type(platform_type: str) -> list[str]:
    mapping = {
        "E-3": ["ISR", "TRACK_FEED"],
        "F-16C": ["SEAD", "STRIKE"],
        "F/A-18C": ["STRIKE", "SEAD", "MARITIME_STRIKE"],
        "A-10": ["CAS", "ARMOR_KILL"],
        "F-15C": ["CAP", "STRIKE"],
    }
    return mapping.get(platform_type, [])


def _execute_actions(actions: list) -> None:
    for action in actions:
        if action.kind == "assign_isr" and _auto_isr:
            task_meta = action_to_isr_task_dict(action, state.sim_minutes)
            with _lock:
                state.tasks[task_meta["task_id"]] = task_meta
                state.isr_assignments.append(task_meta)
            alloc = TaskAllocation(
                task_id=task_meta["task_id"],
                target_entity_id=action.target_entity_id,
                assigned_platform_id=action.platform_id,
                role="ISR",
                priority=action.priority,
            )
            bus.publish(TOPIC_TASK, build_task_xml(alloc))
            state.log_action(
                {
                    "type": "assign_isr",
                    "task_id": task_meta["task_id"],
                    "target_entity_id": action.target_entity_id,
                    "platform_id": action.platform_id,
                    "rule_id": action.rule_id,
                }
            )
            logger.info("ISR task %s → %s (%s)", task_meta["task_id"], action.target_entity_id, action.platform_id)

        elif action.kind == "suggest_strike" and _suggest_strike:
            sug = action_to_suggestion_dict(action, state.sim_minutes)
            with _lock:
                state.suggestions.append(sug)
            xml = build_agent_suggestion_xml(
                AgentSuggestion(
                    suggestion_id=sug["suggestion_id"],
                    target_entity_id=action.target_entity_id,
                    suggested_role=action.role,
                    priority=action.priority,
                    reason=action.reason,
                    requires_approval=True,
                    target_name=action.target_name,
                    suggested_platform_id=action.platform_id,
                )
            )
            bus.publish(TOPIC_AGENT_SUGGESTION, xml)
            state.log_action(
                {
                    "type": "suggest_strike",
                    "suggestion_id": sug["suggestion_id"],
                    "target_entity_id": action.target_entity_id,
                    "role": action.role,
                    "rule_id": action.rule_id,
                }
            )
            logger.info("Suggestion %s: %s on %s", sug["suggestion_id"], action.role, action.target_entity_id)


def _eval_loop() -> None:
    while True:
        time.sleep(_eval_interval)
        try:
            with _lock:
                snap = AdvisorWorldState(
                    sim_minutes=state.sim_minutes,
                    narrative=state.narrative,
                    entities=dict(state.entities),
                    kill_chains=dict(state.kill_chains),
                    tasks=dict(state.tasks),
                    platforms=dict(state.platforms),
                    cues=list(state.cues),
                    _dedup_keys=state._dedup_keys,
                )
            actions = evaluate_rules(snap, auto_isr=_auto_isr, suggest_strike=_suggest_strike)
            actions = _llm.enhance_actions(actions, {"sim_minutes": snap.sim_minutes})
            if actions:
                with _lock:
                    state._dedup_keys = snap._dedup_keys
                _execute_actions(actions)
        except Exception:
            logger.exception("Rule evaluation failed")


def _subscriber_loop() -> None:
    logger.info("Subscribing to %d UCI topics", len(ADVISOR_SUBSCRIBE_TOPICS))
    bus.subscribe(ADVISOR_SUBSCRIBE_TOPICS, _on_message)


@app.on_event("startup")
def startup() -> None:
    threading.Thread(target=_subscriber_loop, daemon=True).start()
    threading.Thread(target=_eval_loop, daemon=True).start()
    logger.info("Mission advisor started (auto_isr=%s suggest_strike=%s)", _auto_isr, _suggest_strike)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "mission-advisor",
        "phase": "A+C",
        "auto_isr": _auto_isr,
        "suggest_strike": _suggest_strike,
        "sim_minutes": state.sim_minutes,
    }


@app.get("/api/advisor/snapshot")
def advisor_snapshot() -> dict[str, Any]:
    with _lock:
        return state.snapshot()


@app.post("/api/advisor/evaluate")
def advisor_evaluate() -> dict[str, Any]:
    """Run rules once (testing / manual trigger)."""
    with _lock:
        snap = AdvisorWorldState(
            sim_minutes=state.sim_minutes,
            narrative=state.narrative,
            entities=dict(state.entities),
            kill_chains=dict(state.kill_chains),
            tasks=dict(state.tasks),
            platforms=dict(state.platforms),
            cues=list(state.cues),
            _dedup_keys=set(),
        )
    actions = evaluate_rules(snap, auto_isr=_auto_isr, suggest_strike=_suggest_strike)
    with _lock:
        state._dedup_keys = snap._dedup_keys
    _execute_actions(actions)
    return {"actions": len(actions), "snapshot": state.snapshot()}


@app.post("/api/advisor/ingest-suggestion")
def ingest_suggestion(body: dict[str, str]) -> dict[str, str]:
    """Test hook: parse suggestion XML posted as { \"xml\": \"...\" }."""
    xml = body.get("xml", "")
    sug = parse_agent_suggestion_xml(xml)
    with _lock:
        state.suggestions.append(
            {
                "suggestion_id": sug.suggestion_id,
                "target_entity_id": sug.target_entity_id,
                "suggested_role": sug.suggested_role,
                "reason": sug.reason,
                "sim_minutes": state.sim_minutes,
            }
        )
    return {"status": "ok", "suggestion_id": sug.suggestion_id}

@app.post("/api/advisor/accept")
def advisor_accept(body: dict[str, Any]) -> dict[str, Any]:
    """Mark suggestion accepted (battlespace API performs tasking when operator accepts)."""
    sid = body.get("suggestion_id", "")
    with _lock:
        for s in state.suggestions:
            if s.get("suggestion_id") == sid:
                s["status"] = "accepted"
                return {"status": "ok", "suggestion_id": sid}
    return {"status": "error", "message": "not found"}


@app.get("/api/mcp/tools")
def mcp_list_tools() -> dict[str, Any]:
    return {"tools": MCP_TOOL_DEFINITIONS}


@app.post("/api/mcp/call")
def mcp_call(body: dict[str, Any]) -> dict[str, Any]:
    name = body.get("name", "")
    arguments = body.get("arguments") or {}
    with _lock:
        result = invoke_tool(name, arguments, state=state, suggestions=state.suggestions)
    return {"result": result}
