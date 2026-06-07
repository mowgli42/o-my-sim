"""MCP-style tool surface for mission advisor (Phase C) — HTTP + programmatic invoke."""

from __future__ import annotations

from typing import Any

from uci_common.advisor_state import AdvisorWorldState
from uci_common.mission_advisor_rules import evaluate_rules

# JSON-schema style tool list for MCP clients
MCP_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "list_opfor_entities",
        "description": "List OPFOR correlated entities in the battlespace picture",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "get_kill_chain",
        "description": "Get F2T2EA kill chain state for a target entity ID",
        "inputSchema": {
            "type": "object",
            "properties": {"entity_id": {"type": "string"}},
            "required": ["entity_id"],
        },
    },
    {
        "name": "list_tasks",
        "description": "List active tasks, optionally filtered by target entity",
        "inputSchema": {
            "type": "object",
            "properties": {"target_entity_id": {"type": "string"}},
        },
    },
    {
        "name": "list_suggestions",
        "description": "List open AI strike suggestions awaiting operator approval",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "evaluate_rules",
        "description": "Run rule engine once and return proposed ISR assignments and strike suggestions",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "suggest_strike_task",
        "description": "Create a strike suggestion (does not publish task — requires approval)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "entity_id": {"type": "string"},
                "role": {"type": "string"},
                "priority": {"type": "integer"},
                "reason": {"type": "string"},
            },
            "required": ["entity_id", "role"],
        },
    },
]


def invoke_tool(
    name: str,
    arguments: dict[str, Any],
    *,
    state: AdvisorWorldState,
    suggestions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Dispatch MCP tool call against live advisor state."""
    if name == "list_opfor_entities":
        rows = [e for e in state.entities.values() if e.get("affiliation") == "OPFOR"]
        return {"entities": rows}

    if name == "get_kill_chain":
        eid = arguments.get("entity_id", "")
        kc = state.kill_chains.get(eid)
        if not kc:
            return {"error": "not_found", "entity_id": eid}
        return {"kill_chain": kc}

    if name == "list_tasks":
        tid = arguments.get("target_entity_id")
        tasks = list(state.tasks.values())
        if tid:
            tasks = [t for t in tasks if t.get("target_entity_id") == tid]
        return {"tasks": tasks}

    if name == "list_suggestions":
        open_sug = [s for s in suggestions if s.get("status") != "accepted"]
        return {"suggestions": open_sug}

    if name == "evaluate_rules":
        state._dedup_keys = set()
        actions = evaluate_rules(state)
        return {
            "actions": [
                {
                    "kind": a.kind,
                    "target_entity_id": a.target_entity_id,
                    "role": a.role,
                    "priority": a.priority,
                    "reason": a.reason,
                    "rule_id": a.rule_id,
                }
                for a in actions
            ]
        }

    if name == "suggest_strike_task":
        from uuid import uuid4

        sug = {
            "suggestion_id": f"MCP-SUG-{uuid4().hex[:8].upper()}",
            "target_entity_id": arguments["entity_id"],
            "suggested_role": arguments.get("role", "STRIKE"),
            "priority": int(arguments.get("priority", 2)),
            "reason": arguments.get("reason", "MCP tool suggest_strike_task"),
            "status": "open",
            "sim_minutes": state.sim_minutes,
        }
        suggestions.append(sug)
        return {"suggestion": sug}

    return {"error": "unknown_tool", "name": name}
