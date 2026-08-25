"""Stdio MCP server — proxies tool calls to mission-advisor HTTP API."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from mcp.server.fastmcp import FastMCP

ADVISOR_URL = os.getenv("ADVISOR_URL", "http://127.0.0.1:8070").rstrip("/")
mcp = FastMCP(
    "mission-advisor",
    instructions="Gulf War mission advisor tools (list entities, kill chains, suggestions, rules).",
)


def _http_call(name: str, arguments: dict | None = None) -> str:
    payload = json.dumps({"name": name, "arguments": arguments or {}}).encode()
    req = urllib.request.Request(
        f"{ADVISOR_URL}/api/mcp/call",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode())
        return json.dumps(body.get("result", body), indent=2)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return json.dumps({"error": "advisor_unreachable", "detail": str(exc), "advisor_url": ADVISOR_URL})


@mcp.tool()
def list_opfor_entities() -> str:
    """List OPFOR correlated entities in the battlespace picture."""
    return _http_call("list_opfor_entities")


@mcp.tool()
def get_kill_chain(entity_id: str) -> str:
    """Get F2T2EA kill chain state for a target entity ID."""
    return _http_call("get_kill_chain", {"entity_id": entity_id})


@mcp.tool()
def list_tasks(target_entity_id: str = "") -> str:
    """List active tasks, optionally filtered by target entity."""
    args = {"target_entity_id": target_entity_id} if target_entity_id else {}
    return _http_call("list_tasks", args)


@mcp.tool()
def list_suggestions() -> str:
    """List open AI strike suggestions awaiting operator approval."""
    return _http_call("list_suggestions")


@mcp.tool()
def evaluate_rules() -> str:
    """Run rule engine once and return proposed ISR assignments and strike suggestions."""
    return _http_call("evaluate_rules")


@mcp.tool()
def suggest_strike_task(entity_id: str, role: str = "STRIKE", priority: int = 2, reason: str = "") -> str:
    """Create a strike suggestion (does not publish task — requires approval)."""
    return _http_call(
        "suggest_strike_task",
        {
            "entity_id": entity_id,
            "role": role,
            "priority": priority,
            "reason": reason or "MCP suggest_strike_task",
        },
    )
