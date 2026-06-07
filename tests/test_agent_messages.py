from __future__ import annotations

import unittest

from uci_common.agent_messages import AgentSuggestion, build_agent_suggestion_xml, parse_agent_suggestion_xml


class AgentMessagesTests(unittest.TestCase):
    def test_suggestion_xml_roundtrip(self) -> None:
        s = AgentSuggestion(
            suggestion_id="ADV-SUG-TEST01",
            target_entity_id="HVT-SA6-01",
            suggested_role="SEAD",
            priority=1,
            reason="Operator missed SEAD on known SA-6",
            target_name="SA-6 site",
            requires_approval=True,
        )
        xml = build_agent_suggestion_xml(s)
        self.assertIn("AgentSuggestion", xml)
        self.assertIn("RequiresApproval", xml)
        back = parse_agent_suggestion_xml(xml)
        self.assertEqual(back.suggestion_id, s.suggestion_id)
        self.assertEqual(back.suggested_role, "SEAD")
        self.assertTrue(back.requires_approval)


if __name__ == "__main__":
    unittest.main()
