"""Task allocator UCI XML API (ScenarioEvent TASK_REQUEST)."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from uci_common.gulfwar_sim.messages import ScenarioEventMsg, build_scenario_event_xml
from uci_common.gw_messages import parse_task_xml

_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "task_allocator_main",
    _ROOT / "services" / "task-allocator" / "app" / "main.py",
)
_mod = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_mod)
app = _mod.app


class TaskAllocatorXmlApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_task_request_xml_returns_task_uci(self) -> None:
        ev = ScenarioEventMsg(
            event_type="TASK_REQUEST",
            sim_minutes=10.0,
            entity_id="HVT-SA6-01",
            role="SEAD",
            priority=1,
            narrative="test",
        )
        xml = build_scenario_event_xml(ev)
        resp = self.client.post(
            "/api/task/request",
            content=xml,
            headers={"Content-Type": "application/xml"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("xml", resp.headers.get("content-type", "").lower())
        task = parse_task_xml(resp.text)
        self.assertTrue(task.task_id.startswith("TSK-"))
        self.assertEqual(task.target_entity_id, "HVT-SA6-01")
        self.assertEqual(task.role, "SEAD")


if __name__ == "__main__":
    unittest.main()
