from __future__ import annotations

import unittest

from uci_common.task_readiness import assess_task_readiness, queue_status


class TaskReadinessTests(unittest.TestCase):
    def test_isr_allowed_with_large_ellipse(self) -> None:
        reasons, ok = assess_task_readiness(
            task={"task_kind": "ISR_COLLECTION", "role": "ISR"},
            target_entity_id="HVT-SCUD-01",
            role="ISR",
            entity=None,
            cues=[{"target_entity_id": "HVT-SCUD-01", "semi_major_nm": 12.0}],
        )
        self.assertTrue(ok)
        self.assertEqual(reasons, [])

    def test_strike_blocked_ellipse_too_large(self) -> None:
        reasons, ok = assess_task_readiness(
            task={"role": "STRIKE"},
            target_entity_id="HVT-SCUD-01",
            role="STRIKE",
            entity={"entity_id": "HVT-SCUD-01", "confidence": 0.9},
            cues=[{"target_entity_id": "HVT-SCUD-01", "semi_major_nm": 8.0}],
        )
        self.assertFalse(ok)
        self.assertIn("ellipse_too_large", reasons)

    def test_strike_actionable_tight_ellipse(self) -> None:
        reasons, ok = assess_task_readiness(
            task={"role": "SEAD"},
            target_entity_id="HVT-SA6-01",
            role="SEAD",
            entity={"entity_id": "HVT-SA6-01", "confidence": 0.82},
            cues=[{"target_entity_id": "HVT-SA6-01", "semi_major_nm": 2.0}],
            kill_chain={"phase": "Fix"},
        )
        self.assertTrue(ok)
        self.assertEqual(reasons, [])

    def test_strike_blocked_low_confidence(self) -> None:
        reasons, ok = assess_task_readiness(
            task={"role": "STRIKE"},
            target_entity_id="HVT-SCUD-01",
            role="STRIKE",
            entity={"confidence": 0.3},
            cues=[],
        )
        self.assertIn("confidence_too_low", reasons)

    def test_queue_status_blocked(self) -> None:
        self.assertEqual(
            queue_status({"lifecycle_state": "QUEUED", "blocking_reasons": ["ellipse_too_large"]}),
            "blocked",
        )

    def test_queue_status_active(self) -> None:
        self.assertEqual(queue_status({"lifecycle_state": "ACCEPTED"}), "active")


if __name__ == "__main__":
    unittest.main()
