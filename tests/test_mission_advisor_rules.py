from __future__ import annotations

import unittest

from uci_common.advisor_state import AdvisorWorldState
from uci_common.mission_advisor_rules import (
    action_to_isr_task_dict,
    evaluate_rules,
)


def _state_with_sa6_find() -> AdvisorWorldState:
    s = AdvisorWorldState(sim_minutes=10.0)
    s.kill_chains["HVT-SA6-01"] = {
        "target_entity_id": "HVT-SA6-01",
        "target_name": "SA-6 site",
        "phase": "Find",
        "active_task_id": "",
        "notes": "",
    }
    s.entities["HVT-SA6-01"] = {
        "entity_id": "HVT-SA6-01",
        "affiliation": "OPFOR",
        "confidence": 0.6,
        "platform_type": "SAM_SITE",
    }
    s.platforms["COAL-E3-01"] = {
        "platform_id": "COAL-E3-01",
        "platform_type": "E-3",
        "capabilities": ["ISR", "TRACK_FEED"],
    }
    return s


class MissionAdvisorRulesTests(unittest.TestCase):
    def test_isr_auto_assign_on_find_without_isr_task(self) -> None:
        actions = evaluate_rules(_state_with_sa6_find(), suggest_strike=False)
        isr = [a for a in actions if a.kind == "assign_isr"]
        self.assertTrue(isr)
        self.assertEqual(isr[0].target_entity_id, "HVT-SA6-01")
        self.assertEqual(isr[0].rule_id, "isr_find_fix")

    def test_no_duplicate_isr_when_task_exists(self) -> None:
        s = _state_with_sa6_find()
        s.tasks["ATO-1"] = {
            "task_id": "ATO-1",
            "target_entity_id": "HVT-SA6-01",
            "role": "ISR",
            "status": "ASSIGNED",
        }
        actions = evaluate_rules(s, suggest_strike=False)
        self.assertFalse(any(a.kind == "assign_isr" for a in actions))

    def test_suggest_strike_when_actionable_in_fix(self) -> None:
        s = _state_with_sa6_find()
        s.kill_chains["HVT-SA6-01"]["phase"] = "Fix"
        s.cues.append(
            {
                "target_entity_id": "HVT-SA6-01",
                "semi_major_nm": 2.0,
                "confidence": 0.8,
            }
        )
        actions = evaluate_rules(s, auto_isr=False)
        strike = [a for a in actions if a.kind == "suggest_strike"]
        self.assertTrue(any(a.rule_id == "suggest_strike_ready" for a in strike))

    def test_suggest_strike_deferred_large_ellipse(self) -> None:
        s = _state_with_sa6_find()
        s.kill_chains["HVT-SA6-01"]["phase"] = "Fix"
        s.cues.append({"target_entity_id": "HVT-SA6-01", "semi_major_nm": 12.0})
        actions = evaluate_rules(s, auto_isr=False)
        self.assertTrue(any(a.rule_id == "suggest_strike_deferred" for a in actions))

    def test_isr_for_queued_ellipse_task(self) -> None:
        s = _state_with_sa6_find()
        s.tasks["TSK-1"] = {
            "task_id": "TSK-1",
            "target_entity_id": "HVT-SA6-01",
            "role": "STRIKE",
            "lifecycle_state": "QUEUED",
            "blocking_reasons": ["ellipse_too_large"],
        }
        actions = evaluate_rules(s, suggest_strike=False)
        self.assertTrue(any(a.rule_id == "isr_refine_ellipse" for a in actions))

    def test_popup_suggests_strike(self) -> None:
        s = AdvisorWorldState(sim_minutes=14.0)
        s.kill_chains["POPUP-SCUD-02"] = {
            "target_entity_id": "POPUP-SCUD-02",
            "target_name": "Pop-up SCUD",
            "phase": "Find",
        }
        actions = evaluate_rules(s, auto_isr=False)
        self.assertTrue(any(a.rule_id == "suggest_popup_strike" for a in actions))

    def test_dedup_prevents_repeat(self) -> None:
        s = _state_with_sa6_find()
        first = evaluate_rules(s, suggest_strike=False)
        self.assertTrue(first)
        second = evaluate_rules(s, suggest_strike=False)
        self.assertFalse(second)

    def test_action_to_isr_task_dict(self) -> None:
        from uci_common.mission_advisor_rules import AdvisorAction

        a = AdvisorAction(
            kind="assign_isr",
            target_entity_id="HVT-SCUD-01",
            role="ISR",
            priority=1,
            reason="test",
            rule_id="isr_find_fix",
            platform_id="COAL-E3-01",
        )
        d = action_to_isr_task_dict(a, 5.0)
        self.assertTrue(d["task_id"].startswith("ADV-ISR-"))
        self.assertEqual(d["proposed_by"], "mission-advisor")


if __name__ == "__main__":
    unittest.main()
