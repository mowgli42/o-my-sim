from __future__ import annotations

import unittest

from uci_common.advisor_mcp import MCP_TOOL_DEFINITIONS, invoke_tool
from uci_common.advisor_state import AdvisorWorldState


class AdvisorMcpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = AdvisorWorldState(sim_minutes=10.0)
        self.state.kill_chains["HVT-SA6-01"] = {
            "target_entity_id": "HVT-SA6-01",
            "target_name": "SA-6",
            "phase": "Find",
        }
        self.state.entities["HVT-SA6-01"] = {
            "entity_id": "HVT-SA6-01",
            "affiliation": "OPFOR",
            "confidence": 0.7,
        }
        self.suggestions: list = []

    def test_tool_catalog(self) -> None:
        names = {t["name"] for t in MCP_TOOL_DEFINITIONS}
        self.assertIn("evaluate_rules", names)
        self.assertIn("suggest_strike_task", names)

    def test_list_opfor(self) -> None:
        r = invoke_tool("list_opfor_entities", {}, state=self.state, suggestions=self.suggestions)
        self.assertEqual(len(r["entities"]), 1)

    def test_get_kill_chain(self) -> None:
        r = invoke_tool("get_kill_chain", {"entity_id": "HVT-SA6-01"}, state=self.state, suggestions=self.suggestions)
        self.assertEqual(r["kill_chain"]["phase"], "Find")

    def test_suggest_strike_tool(self) -> None:
        r = invoke_tool(
            "suggest_strike_task",
            {"entity_id": "HVT-SA6-01", "role": "SEAD", "reason": "test"},
            state=self.state,
            suggestions=self.suggestions,
        )
        self.assertIn("suggestion", r)
        self.assertEqual(len(self.suggestions), 1)


if __name__ == "__main__":
    unittest.main()
