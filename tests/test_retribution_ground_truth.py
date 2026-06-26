"""Phase 1 Retribution loader and ground-truth provider tests."""

from __future__ import annotations

import unittest
from pathlib import Path

from oms_uci_sim.feed_simulator import FeedSimulator
from oms_uci_sim.ground_truth import GroundTruthProvider
from oms_uci_sim.retribution_loader import RetributionLoader

CAMPAIGN = Path(__file__).resolve().parents[1] / "fixtures" / "scenarios" / "gulf_war_retribution.json"


class RetributionLoaderTests(unittest.TestCase):
    def test_load_campaign_units(self) -> None:
        loader = RetributionLoader.from_file(CAMPAIGN)
        self.assertEqual(loader.scenario_id, "gulf_war_retribution_demo")
        ids = loader.unit_ids()
        self.assertIn("IRQ-MIG29-01", ids)
        self.assertIn("HVT-SCUD-01", ids)
        self.assertGreaterEqual(len(loader.feed_configs()), 4)

    def test_ground_truth_interpolates_flight(self) -> None:
        loader = RetributionLoader.from_file(CAMPAIGN)
        gt = GroundTruthProvider(loader)
        t0 = gt.position_at("IRQ-MIG29-01", 0.0)
        t15 = gt.position_at("IRQ-MIG29-01", 15.0)
        assert t0 and t15
        self.assertAlmostEqual(t0.position.latitude, 29.5, places=1)
        self.assertNotEqual(t0.position.latitude, t15.position.latitude)

    def test_feed_simulator_emits_tracks(self) -> None:
        loader = RetributionLoader.from_file(CAMPAIGN)
        gt = GroundTruthProvider(loader)
        sim = FeedSimulator(loader, seed=1)
        truths = gt.all_positions(15.0)
        active = {"LINK16-TACTICAL", "AWACS-AIR", "GROUND-MTI", "AIS-NAVAL"}
        tracks, observations = sim.generate_tick(truths, active)
        feeds = {t.source_feed for t in tracks}
        self.assertIn("LINK16", feeds)
        self.assertIn("AWACS", feeds)
        self.assertTrue(observations or tracks)


if __name__ == "__main__":
    unittest.main()
