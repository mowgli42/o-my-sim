from __future__ import annotations

import unittest

from gulfwar_test_helpers import inject_cue, make_engine, pump_platforms, seed_entity


class AdvisorAcceptTests(unittest.TestCase):
    def test_request_task_from_suggestion_flow(self) -> None:
        engine, _ = make_engine()
        engine.reset()
        seed_entity(engine, "HVT-SA6-01", confidence=0.88)
        inject_cue(engine, "HVT-SA6-01", semi_major_nm=2.0)
        pump_platforms(engine, 2)
        engine._kill_chains["HVT-SA6-01"].phase = "Fix"

        from uci_common.advisor_bridge import run_embedded_evaluation

        snap = engine.snapshot()
        suggestions, _, _ = run_embedded_evaluation(
            snap, dedup_keys=set(), publish=None, auto_isr=False, suggest_strike=True
        )
        self.assertTrue(suggestions, "expected strike suggestion for actionable Fix phase target")
        sug = suggestions[0]
        task_id = engine.request_task(
            sug["target_entity_id"],
            sug["suggested_role"],
            int(sug.get("priority", 2)),
        )
        self.assertTrue(task_id)
        self.assertIn(task_id, engine._tasks)


if __name__ == "__main__":
    unittest.main()
