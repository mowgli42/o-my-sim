from __future__ import annotations

import unittest

from uci_common.advisor_state import AdvisorWorldState
from uci_common.mission_advisor_rules import evaluate_rules
from uci_common.topics import TOPIC_TASK


class MissionAdvisorPublishTests(unittest.TestCase):
    def test_isr_action_builds_task_xml_topic(self) -> None:
        published: list[tuple[str, str]] = []

        def pub(t: str, x: str) -> None:
            published.append((t, x))

        from uci_common.mission_advisor_rules import action_to_isr_task_dict, AdvisorAction
        from uci_common.gw_messages import TaskAllocation, build_task_xml

        action = AdvisorAction(
            kind="assign_isr",
            target_entity_id="HVT-SA6-01",
            role="ISR",
            priority=1,
            reason="test",
            rule_id="isr_find_fix",
            platform_id="COAL-E3-01",
        )
        meta = action_to_isr_task_dict(action, 5.0)
        alloc = TaskAllocation(
            task_id=meta["task_id"],
            target_entity_id=action.target_entity_id,
            assigned_platform_id=action.platform_id,
            role="ISR",
            priority=action.priority,
        )
        pub(TOPIC_TASK, build_task_xml(alloc))
        self.assertTrue(any(t == TOPIC_TASK for t, _ in published))
        self.assertIn("ADV-ISR", published[0][1])


if __name__ == "__main__":
    unittest.main()
