"""In-mission TaskCommand / Cancel / RouteModification on the bus (u1n.3)."""

from __future__ import annotations

import unittest
from pathlib import Path

from uci_common.gw_messages import build_task_status_xml, parse_task_status_xml
from uci_common.mission_plan_ingest import MissionPlanStore
from uci_common.mission_plan_messages import (
    RouteModificationRequest,
    TaskCancelCommand,
    TaskCommand,
    build_route_modification_request_status_xml,
    build_route_modification_request_xml,
    build_task_cancel_command_status_xml,
    build_task_cancel_command_xml,
    build_task_command_xml,
    parse_route_modification_request_status_xml,
    parse_route_modification_request_xml,
    parse_task_cancel_command_status_xml,
    parse_task_cancel_command_xml,
    parse_task_command_xml,
)

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "mission_plans"
    / "gulf-war-psab-demo-routes.json"
)


class InMissionC2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = MissionPlanStore()
        self.plan = self.store.load_routes_file(FIXTURE, activate=False)
        self.store.handle_activation(self.plan.mission_plan_id, "ACTIVATE", sim_minutes=0.0)

    def test_task_command_yields_task_status_and_sets_retask(self) -> None:
        cmd = TaskCommand(
            command_id="CMD-1",
            task_id="TST-RETASK-01",
            platform_id="COAL-FA18-01",
            role="STRIKE",
            target_entity_id="HVT-IRQ-CMD-01",
            mission_plan_id=self.plan.mission_plan_id,
        )
        # Snapshot route before
        prior_wps = [wp.name for wp in self.plan.route_plans["COAL-FA18-01"].waypoints]

        ts, plan = self.store.handle_task_command(cmd)
        self.assertIsNotNone(plan)
        self.assertEqual(ts.status, "IN_PROGRESS")
        self.assertEqual(ts.mission_plan_id, self.plan.mission_plan_id)
        self.assertEqual(ts.platform_id, "COAL-FA18-01")
        self.assertTrue(plan.in_mission_retask)
        self.assertEqual(plan.tasks["TST-RETASK-01"].target_entity_id, "HVT-IRQ-CMD-01")
        # RoutePlan not silently rewritten
        self.assertEqual(
            [wp.name for wp in plan.route_plans["COAL-FA18-01"].waypoints],
            prior_wps,
        )

        back = parse_task_status_xml(build_task_status_xml(ts))
        self.assertEqual(back.task_id, "TST-RETASK-01")
        self.assertEqual(back.mission_plan_id, self.plan.mission_plan_id)

        # Execution status reflects retask flag
        ex = self.store.coarse_execution_statuses(1.0)
        self.assertTrue(all(e.in_mission_retask for e in ex))

    def test_task_cancel_acks(self) -> None:
        cmd = TaskCancelCommand(
            command_id="CXL-1",
            task_id="STK-01",
            platform_id="COAL-FA18-01",
            mission_plan_id=self.plan.mission_plan_id,
        )
        status = self.store.handle_task_cancel(cmd)
        self.assertTrue(status.accepted)
        xml = build_task_cancel_command_status_xml(status)
        back = parse_task_cancel_command_status_xml(xml)
        self.assertTrue(back.accepted)
        self.assertEqual(back.task_id, "STK-01")

    def test_route_modification_increments_version(self) -> None:
        prior = self.plan.route_plans["COAL-FA18-01"]
        self.assertEqual(self.plan.route_plan_versions.get("COAL-FA18-01"), 1)

        req = RouteModificationRequest(
            request_id="RMOD-1",
            mission_plan_id=self.plan.mission_plan_id,
            platform_id="COAL-FA18-01",
            route_plan_id=prior.route_plan_id,
            route_name="HORNET01-RTB",
            waypoints=[
                {"name": "IP North", "lat": 30.5, "lon": 46.0, "altitudeFeet": 22000},
                {"name": "Prince Sultan AB (PSAB) / Al Kharj", "lat": 24.0627, "lon": 47.5805, "altitudeFeet": 500},
            ],
        )
        status, new_rp = self.store.handle_route_modification(req)
        self.assertTrue(status.accepted)
        self.assertEqual(status.route_plan_version, 2)
        self.assertTrue(status.new_route_plan_id.endswith("-v2"))
        self.assertIsNotNone(new_rp)
        self.assertEqual(new_rp.route_name, "HORNET01-RTB")
        self.assertEqual(len(new_rp.waypoints), 2)
        self.assertEqual(self.plan.route_plans["COAL-FA18-01"].route_plan_id, status.new_route_plan_id)

        # Original published names preserved (no PROX-*)
        self.assertTrue(all(not wp.name.upper().startswith("PROX-") for wp in new_rp.waypoints))

        back = parse_route_modification_request_status_xml(
            build_route_modification_request_status_xml(status)
        )
        self.assertEqual(back.route_plan_version, 2)

    def test_command_xml_roundtrips(self) -> None:
        cmd = TaskCommand(
            command_id="C1",
            task_id="T1",
            platform_id="COAL-FA18-01",
            role="STRIKE",
            target_entity_id="HVT-1",
            mission_plan_id="MP-1",
        )
        self.assertEqual(parse_task_command_xml(build_task_command_xml(cmd)).task_id, "T1")
        cxl = TaskCancelCommand(command_id="X1", task_id="T1", mission_plan_id="MP-1")
        self.assertEqual(parse_task_cancel_command_xml(build_task_cancel_command_xml(cxl)).task_id, "T1")
        req = RouteModificationRequest(
            request_id="R1",
            mission_plan_id="MP-1",
            platform_id="COAL-FA18-01",
            waypoints=[{"name": "A", "lat": 1.0, "lon": 2.0, "altitudeFeet": 1000}],
        )
        back = parse_route_modification_request_xml(build_route_modification_request_xml(req))
        self.assertEqual(back.waypoints[0]["name"], "A")


if __name__ == "__main__":
    unittest.main()
