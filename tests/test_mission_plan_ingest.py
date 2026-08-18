"""MissionPlan / RoutePlan ingest and fly published waypoints (u1n.1)."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

from uci_common.gw_messages import PlatformStatusReport, build_platform_status_xml, parse_platform_status_xml
from uci_common.gulfwar_sim.feeds import platform_status
from uci_common.gulfwar_sim.motion import advance_positions, init_positions
from uci_common.mission_plan_ingest import MissionPlanStore, ROUTES_V1_SCHEMA
from uci_common.scenario import load_scenario

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "mission_plans"
    / "gulf-war-psab-demo-routes.json"
)


class MissionPlanIngestTests(unittest.TestCase):
    def test_ingest_routes_v1_persists_plan_and_tasks(self) -> None:
        store = MissionPlanStore()
        plan = store.load_routes_file(FIXTURE)
        self.assertEqual(plan.mission_plan_id, "MP-GULF-PSAB-DEMO")
        self.assertIn("COAL-FA18-01", plan.route_plans)
        self.assertIn("COAL-F16C-01", plan.route_plans)
        self.assertEqual(store.target_entity_id("STK-01"), "HVT-IRQ-CMD-01")
        self.assertEqual(store.target_entity_id("SEAD-01"), "HVT-IRQ-SAM-02")
        # Published waypoint names only — no invented PROX-*
        names = [wp.name for wp in plan.route_plans["COAL-FA18-01"].waypoints]
        self.assertTrue(all(not n.upper().startswith("PROX-") for n in names))
        self.assertIn("IP North", names)

    def test_apply_flies_transit_and_platform_status_carries_mission_plan_id(self) -> None:
        store = MissionPlanStore()
        plan = store.load_routes_file(FIXTURE)
        scenario = copy.deepcopy(load_scenario())
        updated = store.apply_to_scenario(scenario)
        self.assertIn("COAL-FA18-01", updated)
        self.assertIn("COAL-F16C-01", updated)

        hornet = next(p for p in scenario["coalitionPlatforms"] if p["platformId"] == "COAL-FA18-01")
        self.assertEqual(hornet["route"]["pattern"], "transit")
        self.assertEqual(hornet["route"]["name"], "HORNET01-STRIKE")
        self.assertEqual(hornet["missionPlanId"], "MP-GULF-PSAB-DEMO")
        wp_names = [w["name"] for w in hornet["route"]["waypoints"]]
        self.assertEqual(wp_names, ["Prince Sultan AB (PSAB) / Al Kharj", "IP North", "Strike Target STK-01"])

        positions = init_positions(scenario)
        start = dict(positions["COAL-FA18-01"])
        advance_positions(scenario, positions, 10.0, 10.0)
        moved = positions["COAL-FA18-01"]
        self.assertTrue(abs(moved["lat"] - start["lat"]) > 1e-3 or abs(moved["lon"] - start["lon"]) > 1e-3)

        meta = platform_status(hornet, positions, 10.0, 1, active_task_id="STK-01")
        self.assertEqual(meta["mission_plan_id"], "MP-GULF-PSAB-DEMO")
        self.assertEqual(meta["route_name"], "HORNET01-STRIKE")
        self.assertGreater(meta["altitude_feet"], 0)

        ps = PlatformStatusReport(**meta)
        xml = build_platform_status_xml(ps)
        back = parse_platform_status_xml(xml)
        self.assertEqual(back.mission_plan_id, plan.mission_plan_id)
        self.assertEqual(back.platform_id, "COAL-FA18-01")
        self.assertIn("MissionPlanID", xml)
        self.assertIn("AltitudeFeet", xml)

    def test_target_entity_ids_unchanged_after_ingest(self) -> None:
        store = MissionPlanStore()
        plan = store.load_routes_file(FIXTURE)
        self.assertEqual(plan.tasks["STK-01"].target_entity_id, "HVT-IRQ-CMD-01")
        self.assertEqual(plan.tasks["SEAD-01"].target_entity_id, "HVT-IRQ-SAM-02")

    def test_schema_constant(self) -> None:
        self.assertEqual(ROUTES_V1_SCHEMA, "o-my.mission-plan.routes/v1")


if __name__ == "__main__":
    unittest.main()
