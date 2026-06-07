"""Scenario director timeline tests."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from uci_common.gulfwar_sim.director import ScenarioDirector
from uci_common.gulfwar_sim.validate import validate_scenario_dict

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "scenarios" / "gulf_war_1991.json"


class ScenarioDirectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.scenario = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_fixture_validates(self) -> None:
        self.assertEqual(validate_scenario_dict(self.scenario), [])

    def test_link16_activates_at_t3(self) -> None:
        d = ScenarioDirector(self.scenario)
        d.reset()
        events_seen = []
        for _ in range(5):
            r = d.tick(1.0)
            events_seen.extend(r.new_events)
        types = {e.event_type for e in events_seen}
        self.assertIn("INJECT_RAW_TRACKS", types)
        self.assertIn("LINK16-TACTICAL", d.active_feeds)

    def test_sat_sigint_event_at_t12(self) -> None:
        d = ScenarioDirector(self.scenario)
        d.reset()
        sat_events = []
        while d.sim_minutes < 13:
            r = d.tick(1.0)
            sat_events.extend([e for e in r.new_events if e.event_type == "INJECT_SIGNAL_REPORT"])
        cue_ids = {e.cue_id for e in sat_events}
        self.assertIn("SAT-SIGINT-SA6-01", cue_ids)


if __name__ == "__main__":
    unittest.main()
