from __future__ import annotations

import unittest

from uci_common.gulfwar_engine import GulfWarEngine
from uci_common.gw_messages import RawTrackUpdate
from uci_common.topics import TOPIC_CORRELATED, TOPIC_RAW_TRACK

from gulfwar_test_helpers import mini_scenario


class GulfWarEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.published: list[tuple[str, str]] = []

        def pub(topic: str, body: str) -> None:
            self.published.append((topic, body))

        self.engine = GulfWarEngine(publish=pub, scenario=mini_scenario())

    def test_correlator_spawns_opfor_air(self) -> None:
        tr = RawTrackUpdate(
            track_id="L16-TN-99",
            source_feed="LINK16",
            latitude=29.5,
            longitude=47.2,
            domain="AIR",
            affiliation="OPFOR",
            platform_type="MiG-29",
            iff_mode="HOSTILE",
        )
        self.engine.ingest_raw_track(tr)
        self.assertGreater(len(self.engine._entities), 0)
        topics = [t for t, _ in self.published]
        self.assertIn(TOPIC_CORRELATED, topics)

    def test_timeline_advances_sim(self) -> None:
        for _ in range(8):
            self.engine.tick(sim_delta_minutes=3.0)
        snap = self.engine.snapshot()
        self.assertGreater(snap.sim_minutes, 20)

    def test_task_allocation_after_timeline(self) -> None:
        for _ in range(10):
            self.engine.tick(sim_delta_minutes=3.0)
        snap = self.engine.snapshot()
        self.assertGreaterEqual(len(snap.kill_chains), 2)


if __name__ == "__main__":
    unittest.main()
