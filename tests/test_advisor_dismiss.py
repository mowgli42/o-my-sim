"""Advisor suggestion dismiss and snooze (battlespace API helpers)."""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BM = os.environ.get("BATTLESPACE_MANAGER_ROOT", os.path.join(ROOT, "..", "battlespace-manager"))
BM_API = os.path.join(BM, "services", "battlespace-display", "api")
_HAS_BM_API = os.path.isfile(os.path.join(BM_API, "app", "main.py"))
sys.path.insert(0, os.path.join(ROOT, "packages", "uci_common", "src"))
if _HAS_BM_API:
    sys.path.insert(0, BM_API)

from uci_common.gulfwar_engine import GulfWarEngine  # noqa: E402


@unittest.skipUnless(_HAS_BM_API, "battlespace-manager battlespace-display API sibling required")
class AdvisorDismissTests(unittest.TestCase):
    def setUp(self) -> None:
        import app.main as api_main

        self.api_main = api_main
        self.engine = GulfWarEngine(publish=lambda *_: None)
        self.engine.reset()
        api_main.set_engine(self.engine)
        api_main._advisor_suggestions.clear()
        api_main._advisor_isr.clear()
        api_main._advisor_dedup.clear()
        api_main._advisor_suggestions.append(
            {
                "suggestion_id": "ADV-SUG-TEST01",
                "target_entity_id": "HVT-SA6",
                "suggested_role": "SEAD",
                "priority": 1,
                "reason": "test",
                "status": "open",
            }
        )

    def test_dismiss_hides_from_open_list(self) -> None:
        self.api_main.dismiss_suggestion({"suggestion_id": "ADV-SUG-TEST01"})
        visible = self.api_main._open_advisor_suggestions(self.engine._sim_minutes)
        self.assertEqual(len(visible), 0)
        self.assertEqual(self.api_main._advisor_suggestions[0]["status"], "dismissed")

    def test_snooze_hides_until_sim_advances(self) -> None:
        self.api_main.snooze_suggestion({"suggestion_id": "ADV-SUG-TEST01", "minutes": 60})
        visible = self.api_main._open_advisor_suggestions(self.engine._sim_minutes)
        self.assertEqual(len(visible), 0)
        self.engine._sim_minutes += 61
        visible2 = self.api_main._open_advisor_suggestions(self.engine._sim_minutes)
        self.assertEqual(len(visible2), 1)


if __name__ == "__main__":
    unittest.main()
