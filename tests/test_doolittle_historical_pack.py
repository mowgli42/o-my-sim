"""Doolittle historical data pack: aircraft, reconstructed routes, and tracks."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from uci_common.mission_plan_ingest import MissionPlanStore
from uci_common.platform_routes import advance_coalition_platform, init_platform_position
from uci_common.scenario import load_scenario

PACK = Path(__file__).resolve().parents[1] / "fixtures" / "scenarios" / "doolittle_raid_1942"


class DoolittleHistoricalPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.aircraft = json.loads((PACK / "aircraft.json").read_text(encoding="utf-8"))
        cls.routes = json.loads((PACK / "routes.geojson").read_text(encoding="utf-8"))
        cls.tracks = json.loads((PACK / "tracks.geojson").read_text(encoding="utf-8"))
        cls.events = json.loads((PACK / "events.json").read_text(encoding="utf-8"))
        cls.provenance = json.loads((PACK / "provenance.json").read_text(encoding="utf-8"))

    def test_sixteen_documented_aircraft(self) -> None:
        records = self.aircraft["aircraft_records"]
        self.assertEqual(len(records), 16)
        self.assertEqual(records[0]["serial_number"], "40-2344")
        self.assertIn("Doolittle", records[0]["pilot"])
        self.assertTrue(all(r.get("serial_number") for r in records))
        self.assertTrue(all(r.get("source_ids") for r in records))

    def test_routes_geojson_reconstructed(self) -> None:
        self.assertEqual(self.routes["type"], "FeatureCollection")
        self.assertEqual(len(self.routes["features"]), 16)
        self.assertEqual(self.routes["metadata"]["content_status"], "reconstructed_planned_routes")
        for feat in self.routes["features"]:
            props = feat["properties"]
            self.assertTrue(props["is_reconstructed"])
            self.assertFalse(props["is_observed_historical_track"])
            coords = feat["geometry"]["coordinates"]
            self.assertGreaterEqual(len(coords), 4)
            # GeoJSON lon/lat; launch roughly east of Tokyo.
            self.assertAlmostEqual(coords[0][0], 153.4167, places=3)
            self.assertAlmostEqual(coords[0][1], 35.7167, places=3)

    def test_tracks_have_time_samples(self) -> None:
        self.assertEqual(len(self.tracks["features"]), 16)
        for feat in self.tracks["features"]:
            props = feat["properties"]
            coords = feat["geometry"]["coordinates"]
            self.assertEqual(len(props["sim_offset_minutes"]), len(coords))
            self.assertEqual(len(props["altitude_feet"]), len(coords))
            self.assertTrue(props["is_reconstructed"])
            self.assertFalse(props["is_observed_historical_track"])
            self.assertGreater(props["sim_offset_minutes"][-1], props["sim_offset_minutes"][0])

    def test_scenario_synced_from_pack(self) -> None:
        sc = load_scenario("doolittle_raid_1942")
        b25 = [p for p in sc["coalitionPlatforms"] if p.get("type") == "B-25B"]
        self.assertEqual(len(b25), 16)
        lead = next(p for p in b25 if p["platformId"] == "DOOL-B25-01")
        self.assertEqual(lead.get("serialNumber"), "40-2344")
        self.assertEqual(lead["route"]["pattern"], "transit")
        self.assertEqual(len(lead["route"]["waypoints"]), 5)
        pos = init_platform_position(lead)
        start = (pos["lat"], pos["lon"])
        advance_coalition_platform(lead, pos, sim_minutes=90.0, dt_min=1.0)
        self.assertNotEqual((pos["lat"], pos["lon"]), start)

    def test_mission_plan_has_sixteen_routes(self) -> None:
        mp_path = (
            Path(__file__).resolve().parents[1]
            / "fixtures"
            / "mission_plans"
            / "doolittle_raid_1942-routes.json"
        )
        store = MissionPlanStore()
        plan = store.load_routes_file(mp_path, activate=False)
        self.assertEqual(len(plan.route_plans), 16)

    def test_provenance_lists_nmusaf_crews(self) -> None:
        ids = {s["source_id"] for s in self.provenance["sources"]}
        self.assertIn("SRC-NMUSAF-CREWS", ids)
        self.assertTrue(any(e.get("sim_offset_minutes") == 0 for e in self.events["events"]))


if __name__ == "__main__":
    unittest.main()
