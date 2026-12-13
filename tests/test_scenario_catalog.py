"""Multi-scenario catalog and orchestrator loader tests."""

from __future__ import annotations

import unittest

from uci_common.gulfwar_sim.director import ScenarioDirector
from uci_common.gulfwar_sim.validate import validate_scenario_dict
from uci_common.mission_plan_ingest import MissionPlanStore
from uci_common.platform_routes import advance_coalition_platform, init_platform_position
from uci_common.scenario import (
    catalog_entry,
    list_scenarios,
    load_scenario,
    mission_plan_path_for,
    resolve_scenario_path,
)

READY_IDS = (
    "doolittle_raid_1942",
    "dday_neptune_1944",
    "linebacker_1972",
    "gulf_war_1991",
)


class ScenarioCatalogTests(unittest.TestCase):
    def test_catalog_lists_ready_four(self) -> None:
        ready = [r["id"] for r in list_scenarios(include_planned=False) if r.get("status") == "ready"]
        for sid in READY_IDS:
            self.assertIn(sid, ready)

    def test_planned_rows_present(self) -> None:
        planned = {r["id"] for r in list_scenarios() if r.get("status") == "planned"}
        self.assertIn("afghanistan_withdrawal_2021", planned)
        self.assertIn("venezuela_maduro_extraction", planned)
        self.assertIn("midnight_hammer", planned)

    def test_each_ready_fixture_validates_and_has_mission_plan(self) -> None:
        for sid in READY_IDS:
            entry = catalog_entry(sid)
            self.assertIsNotNone(entry)
            profile = str(entry.get("validationProfile") or "core")
            data = load_scenario(sid)
            self.assertEqual(validate_scenario_dict(data, profile=profile), [])
            mp = mission_plan_path_for(data)
            self.assertIsNotNone(mp, sid)
            store = MissionPlanStore()
            plan = store.load_routes_file(mp, activate=False)
            self.assertTrue(plan.route_plans, sid)

    def test_doolittle_has_sixteen_b25(self) -> None:
        data = load_scenario("doolittle_raid_1942")
        b25 = [p for p in data["coalitionPlatforms"] if p.get("type") == "B-25B"]
        self.assertEqual(len(b25), 16)

    def test_linebacker_has_b52_and_iron_hand(self) -> None:
        data = load_scenario("linebacker_1972")
        types = {p["type"] for p in data["coalitionPlatforms"]}
        self.assertTrue({"B-52D", "F-105G", "F-4E"} <= types)

    def test_director_switch_and_multi_event_offset(self) -> None:
        d = ScenarioDirector(load_scenario("doolittle_raid_1942"))
        d.reset()
        r = d.tick(1.0)
        types = {e.event_type for e in r.new_events}
        self.assertIn("SCENARIO_START", types)
        self.assertIn("INJECT_RAW_TRACKS", types)
        d.load_scenario(load_scenario("linebacker_1972"))
        self.assertEqual(d.scenario_id, "OMY-LINEBACKER-1972-01")
        self.assertEqual(d.sim_minutes, 0.0)

    def test_transit_route_advances(self) -> None:
        data = load_scenario("dday_neptune_1944")
        c47 = next(p for p in data["coalitionPlatforms"] if p["platformId"] == "IXTROOP-C47-01")
        pos = init_platform_position(c47)
        start = (pos["lat"], pos["lon"])
        advance_coalition_platform(c47, pos, sim_minutes=30.0, dt_min=1.0)
        self.assertNotEqual((pos["lat"], pos["lon"]), start)

    def test_resolve_unknown_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            resolve_scenario_path("not_a_real_scenario")


if __name__ == "__main__":
    unittest.main()
