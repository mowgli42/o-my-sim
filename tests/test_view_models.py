from __future__ import annotations

import unittest

from uci_common.demo_scale import build_bulk_catalog
from uci_common.scenario import load_scenario
from uci_common.view_models import build_fusion_rows, build_task_rows, normalize_lifecycle


class ViewModelTests(unittest.TestCase):
    def test_bulk_catalog_when_enabled(self) -> None:
        scenario = load_scenario()
        catalog = build_bulk_catalog(scenario)
        self.assertGreaterEqual(len(catalog["air"]), 200)
        self.assertGreaterEqual(len(catalog["ais"]), 100)
        self.assertGreaterEqual(len(catalog["mti"]), 100)

    def test_fusion_rows_merge(self) -> None:
        rows = build_fusion_rows(
            correlation_events=[
                {
                    "event_type": "MERGE",
                    "track_id": "L16-1",
                    "entity_id": "ENT-1",
                    "score": 2.1,
                    "source_feed": "LINK16",
                    "sim_minutes": 5,
                }
            ],
            entities=[{"entity_id": "ENT-1", "platform_type": "MiG-29"}],
            cues=[{"report_id": "SAT-1", "target_entity_id": "ENT-1", "confidence": 0.8, "sim_minutes": 6}],
            raw_tracks=[],
        )
        kinds = {r["kind"] for r in rows}
        self.assertIn("CORRELATION", kinds)
        self.assertIn("SIGNAL", kinds)

    def test_task_lifecycle_mapping(self) -> None:
        self.assertEqual(normalize_lifecycle({"status": "ASSIGNED"}), "ASSIGNMENT")
        self.assertEqual(normalize_lifecycle({"lifecycle_state": "ACCEPTED"}), "ACCEPTED")
        rows = build_task_rows(
            tasks=[{"task_id": "T1", "lifecycle_state": "NEW", "target_entity_id": "HVT-1"}],
            kill_chains=[],
            platforms=[],
        )
        self.assertEqual(rows[0]["lifecycle_state"], "NEW")

    def test_queued_lifecycle_and_blocking(self) -> None:
        self.assertEqual(normalize_lifecycle({"lifecycle_state": "QUEUED"}), "QUEUED")
        rows = build_task_rows(
            tasks=[
                {
                    "task_id": "T-q",
                    "lifecycle_state": "QUEUED",
                    "blocking_reasons": ["ellipse_too_large"],
                    "target_entity_id": "HVT-1",
                    "role": "STRIKE",
                }
            ],
            kill_chains=[],
            platforms=[],
        )
        self.assertEqual(rows[0]["queue_status"], "blocked")


if __name__ == "__main__":
    unittest.main()
