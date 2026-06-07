from __future__ import annotations

import unittest

from uci_common.fkcm import build_fkcm_targets


class FkcmTests(unittest.TestCase):
    def test_build_row_with_task(self) -> None:
        rows = build_fkcm_targets(
            sim_minutes=25.0,
            kill_chains=[
                {
                    "target_entity_id": "HVT-SA6-01",
                    "target_name": "SA-6 site",
                    "phase": "Target",
                    "active_task_id": "TSK-1",
                    "notes": "SEAD queued",
                }
            ],
            entities=[
                {
                    "entity_id": "HVT-SA6-01",
                    "latitude": 29.6,
                    "longitude": 47.5,
                    "affiliation": "OPFOR",
                    "platform_type": "SAM_SITE",
                    "confidence": 0.8,
                    "sources": ["MTI-HVT-SA6-01"],
                }
            ],
            tasks=[
                {
                    "task_id": "TSK-1",
                    "target_entity_id": "HVT-SA6-01",
                    "role": "SEAD",
                    "status": "ASSIGNED",
                    "assigned_at_sim": 20.0,
                    "assigned_platform_id": "COAL-F16C-01",
                }
            ],
            hvt_lookup={"HVT-SA6-01": {"name": "SA-6 site", "priority": 2, "affiliation": "OPFOR"}},
            entity_meta={"HVT-SA6-01": {"last_updated_sim": 24.5}},
        )
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["phase"], "Target")
        self.assertEqual(row["task_status"], "ASSIGNED")
        self.assertIn("SEAD", row["assigned_task"])
        self.assertEqual(row["classification"], "Hostile")
        self.assertIn("awaiting_tasking", row["flags"])

    def test_bda_destroyed(self) -> None:
        rows = build_fkcm_targets(
            sim_minutes=50.0,
            kill_chains=[
                {
                    "target_entity_id": "HVT-SCUD-01",
                    "target_name": "SCUD",
                    "phase": "Assess",
                    "active_task_id": "TSK-9",
                    "notes": "BDA",
                }
            ],
            entities=[],
            tasks=[
                {
                    "task_id": "TSK-9",
                    "target_entity_id": "HVT-SCUD-01",
                    "status": "COMPLETE",
                    "bda_result": "Destroyed",
                    "role": "STRIKE",
                }
            ],
            entity_meta={"HVT-SCUD-01": {"last_updated_sim": 49.0, "bda_status": "Destroyed"}},
        )
        self.assertEqual(rows[0]["bda_status"], "Destroyed")


if __name__ == "__main__":
    unittest.main()
