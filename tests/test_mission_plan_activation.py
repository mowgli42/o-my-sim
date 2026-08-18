"""MissionPlan activation ACK and coarse execution status (u1n.2)."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

from uci_common.mission_plan_ingest import MissionPlanStore
from uci_common.mission_plan_messages import (
    MissionPlanActivation,
    build_mission_plan_activation_status_xml,
    build_mission_plan_activation_xml,
    build_mission_plan_execution_xml,
    parse_mission_plan_activation_status_xml,
    parse_mission_plan_activation_xml,
    parse_mission_plan_execution_xml,
)
from uci_common.scenario import load_scenario

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "mission_plans"
    / "gulf-war-psab-demo-routes.json"
)


class MissionPlanActivationTests(unittest.TestCase):
    def test_activate_without_plan_is_rejected_with_reason(self) -> None:
        store = MissionPlanStore()
        status = store.handle_activation("MP-MISSING", "ACTIVATE")
        self.assertFalse(status.accepted)
        self.assertEqual(status.state, "REJECTED")
        self.assertTrue(status.reason)
        xml = build_mission_plan_activation_status_xml(status)
        back = parse_mission_plan_activation_status_xml(xml)
        self.assertFalse(back.accepted)
        self.assertEqual(back.state, "REJECTED")
        self.assertIn("not found", back.reason.lower())

    def test_activate_happy_path_executing_then_complete(self) -> None:
        store = MissionPlanStore()
        plan = store.load_routes_file(FIXTURE, activate=False)
        self.assertFalse(plan.activated)

        status = store.handle_activation(plan.mission_plan_id, "ACTIVATE", sim_minutes=5.0)
        self.assertTrue(status.accepted)
        self.assertEqual(status.state, "EXECUTING")
        self.assertTrue(plan.activated)

        scenario = copy.deepcopy(load_scenario())
        updated = store.apply_to_scenario(scenario, start_sim_minutes=5.0)
        self.assertGreaterEqual(len(updated), 2)

        early = store.coarse_execution_statuses(10.0)
        self.assertTrue(early)
        self.assertTrue(all(e.state == "EXECUTING" for e in early))
        self.assertTrue(all(e.in_mission_retask is False for e in early))

        # Fixture legs are 20 min; FA18 has 2 legs → COMPLETE at T+45 from activation epoch 5
        done = store.coarse_execution_statuses(45.0)
        by_plat = {e.platform_id: e.state for e in done}
        self.assertEqual(by_plat.get("COAL-FA18-01"), "COMPLETE")
        self.assertEqual(by_plat.get("COAL-F16C-01"), "COMPLETE")

        xml = build_mission_plan_execution_xml(done[0])
        back = parse_mission_plan_execution_xml(xml)
        self.assertEqual(back.mission_plan_id, plan.mission_plan_id)
        self.assertIn(back.state, ("EXECUTING", "COMPLETE"))
        self.assertFalse(back.in_mission_retask)

    def test_every_command_yields_status_including_unknown(self) -> None:
        store = MissionPlanStore()
        store.load_routes_file(FIXTURE, activate=False)
        for cmd in ("ACTIVATE", "DEACTIVATE", "NOPE"):
            status = store.handle_activation("MP-GULF-PSAB-DEMO", cmd)
            self.assertIsNotNone(status.accepted)
            self.assertTrue(status.state)
            parse_mission_plan_activation_status_xml(build_mission_plan_activation_status_xml(status))

    def test_activation_xml_roundtrip(self) -> None:
        cmd = MissionPlanActivation(mission_plan_id="MP-1", command="ACTIVATE")
        back = parse_mission_plan_activation_xml(build_mission_plan_activation_xml(cmd))
        self.assertEqual(back.mission_plan_id, "MP-1")
        self.assertEqual(back.command, "ACTIVATE")


if __name__ == "__main__":
    unittest.main()
