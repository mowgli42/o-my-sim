from __future__ import annotations

import unittest

from uci_common.mission_ui import (
    build_attention_queue,
    build_entity_registry,
    build_mission_thread,
)


class MissionUiTests(unittest.TestCase):
    def test_mission_thread_phases(self) -> None:
        mt = build_mission_thread(
            sim_minutes=25.0,
            narrative="SEAD queued",
            timeline=[{"simOffsetMinutes": 20, "event": "TASK_REQUEST", "narrative": "SEAD"}],
            fired_offsets={20},
            kill_chains=[{"phase": "Target", "target_entity_id": "HVT-1"}],
        )
        self.assertEqual(mt["dominant_phase"], "Target")
        self.assertEqual(mt["timeline_events"][0]["status"], "past")

    def test_attention_queue_tasks(self) -> None:
        q = build_attention_queue(
            fkcm_targets=[],
            task_rows=[{"task_id": "T1", "lifecycle_state": "NEW", "target_name": "SA-6", "role": "SEAD", "priority": 1}],
            sim_minutes=20.0,
        )
        self.assertTrue(any(i["kind"] == "TASK" for i in q))

    def test_entity_registry_opfor_first(self) -> None:
        rows = build_entity_registry(
            entities=[
                {"entity_id": "C1", "affiliation": "COALITION", "domain": "AIR", "sources": ["x"]},
                {"entity_id": "O1", "affiliation": "OPFOR", "domain": "AIR", "sources": ["y"]},
            ],
            fkcm_targets=[],
            entity_meta={},
            sim_minutes=10.0,
        )
        self.assertEqual(rows[0]["affiliation"], "OPFOR")


if __name__ == "__main__":
    unittest.main()
