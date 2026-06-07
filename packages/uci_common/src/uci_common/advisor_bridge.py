"""Bridge Gulf War engine snapshot ↔ mission advisor rules (embedded + service)."""

from __future__ import annotations

from typing import Any, Callable

from uci_common.advisor_state import AdvisorWorldState
from uci_common.agent_messages import AgentSuggestion, build_agent_suggestion_xml
from uci_common.gw_messages import TaskAllocation, build_task_xml
from uci_common.mission_advisor_rules import (
    AdvisorAction,
    action_to_isr_task_dict,
    action_to_suggestion_dict,
    evaluate_rules,
)
from uci_common.topics import TOPIC_AGENT_SUGGESTION, TOPIC_TASK


def engine_snapshot_to_advisor_state(snap: Any) -> AdvisorWorldState:
    """Build advisor world model from GulfWarEngine.snapshot()."""
    state = AdvisorWorldState(
        sim_minutes=float(getattr(snap, "sim_minutes", 0) or 0),
        narrative=str(getattr(snap, "narrative", "") or ""),
    )
    for ent in getattr(snap, "entities", []) or []:
        eid = ent.get("entity_id", "")
        if eid:
            state.entities[eid] = dict(ent)
    for kc in getattr(snap, "kill_chains", []) or []:
        eid = kc.get("target_entity_id", "")
        if eid:
            state.kill_chains[eid] = dict(kc)
    for t in getattr(snap, "tasks", []) or []:
        tid = t.get("task_id", "")
        if tid:
            state.tasks[tid] = dict(t)
    for p in getattr(snap, "platforms", []) or []:
        pid = p.get("platform_id", "")
        if pid:
            state.platforms[pid] = dict(p)
    for c in getattr(snap, "cues", []) or []:
        state.cues.append(dict(c))
    return state


def merge_advisor_attention(
    attention_queue: list[dict[str, Any]],
    suggestions: list[dict[str, Any]],
    *,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Prepend open agent suggestions to operator attention queue."""
    items = list(attention_queue)
    for sug in suggestions:
        if sug.get("status") == "accepted":
            continue
        items.insert(
            0,
            {
                "id": f"agent-{sug.get('suggestion_id', '')}",
                "priority": int(sug.get("priority", 2)),
                "kind": "AGENT",
                "title": f"AI: {sug.get('suggested_role', 'STRIKE')} → {sug.get('target_name') or sug.get('target_entity_id', '')}",
                "detail": sug.get("reason", ""),
                "sim_minutes": sug.get("sim_minutes", 0),
                "entity_id": sug.get("target_entity_id", ""),
                "urgency": 0,
                "suggestion_id": sug.get("suggestion_id"),
            },
        )
    items.sort(key=lambda x: (x.get("urgency", 99), x.get("priority", 99)))
    return items[:limit]


def run_embedded_evaluation(
    snap: Any,
    *,
    dedup_keys: set[str],
    publish: Callable[[str, str], None] | None = None,
    auto_isr: bool = True,
    suggest_strike: bool = True,
    llm_enhance: Callable[[list[AdvisorAction]], list[AdvisorAction]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], set[str]]:
    """
    Evaluate rules against engine snapshot; return (suggestions, isr_assignments, dedup_keys).
    Optionally publish to bus when publish callback provided.
    """
    state = engine_snapshot_to_advisor_state(snap)
    state._dedup_keys = set(dedup_keys)
    actions = evaluate_rules(state, auto_isr=auto_isr, suggest_strike=suggest_strike)
    if llm_enhance:
        actions = llm_enhance(actions)

    suggestions: list[dict[str, Any]] = []
    isr_assignments: list[dict[str, Any]] = []

    for action in actions:
        if action.kind == "assign_isr":
            meta = action_to_isr_task_dict(action, state.sim_minutes)
            isr_assignments.append(meta)
            if publish:
                alloc = TaskAllocation(
                    task_id=meta["task_id"],
                    target_entity_id=action.target_entity_id,
                    assigned_platform_id=action.platform_id,
                    role="ISR",
                    priority=action.priority,
                )
                publish(TOPIC_TASK, build_task_xml(alloc))
        elif action.kind == "suggest_strike":
            sug = action_to_suggestion_dict(action, state.sim_minutes)
            sug["status"] = "open"
            suggestions.append(sug)
            if publish:
                xml = build_agent_suggestion_xml(
                    AgentSuggestion(
                        suggestion_id=sug["suggestion_id"],
                        target_entity_id=action.target_entity_id,
                        suggested_role=action.role,
                        priority=action.priority,
                        reason=action.reason,
                        target_name=action.target_name,
                    )
                )
                publish(TOPIC_AGENT_SUGGESTION, xml)

    return suggestions, isr_assignments, state._dedup_keys
