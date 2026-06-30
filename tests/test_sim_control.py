"""Sim control panel and scenario seek tests."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from uci_common.gulfwar_sim.director import ScenarioDirector
from uci_common.sim_control import build_sim_status, scenario_bookmarks

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "scenarios" / "gulf_war_1991.json"


class SimControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.scenario = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_bookmarks_include_scud_launch(self) -> None:
        marks = scenario_bookmarks(self.scenario)
        offsets = {m["offset_minutes"] for m in marks}
        self.assertIn(22, offsets)

    def test_director_seek_replays_timeline(self) -> None:
        d = ScenarioDirector(self.scenario)
        d.seek_to(22.0)
        self.assertGreaterEqual(d.sim_minutes, 22.0)
        self.assertIn("LINK16-TACTICAL", d.active_feeds)

    def test_build_sim_status_feed_toggles(self) -> None:
        status = build_sim_status(
            scenario=self.scenario,
            sim_minutes=5.0,
            running=True,
            active_feeds={"LINK16-TACTICAL"},
            disabled_feeds={"AWACS-MAGIC"},
            components={"scenario_clock": True, "platform_sim": True},
        )
        feeds = {f["id"]: f for f in status["feeds"]}
        self.assertTrue(feeds["LINK16-TACTICAL"]["enabled"])
        self.assertFalse(feeds["AWACS-MAGIC"]["enabled"])


if __name__ == "__main__":
    unittest.main()
