"""Attention queue and header display contract tests."""

from __future__ import annotations

import unittest

from uci_common.mission_ui import build_attention_queue
from uci_common.scenario import load_scenario
from uci_common.tst_policy import promote_tst, seed_entity_meta_from_hvts
from uci_common.view_models import build_task_rows, normalize_lifecycle

from gulfwar_test_helpers import make_engine, pump_platforms


def tick_engine(engine, sim_minutes: float) -> None:
    while engine._sim_minutes < sim_minutes:
        engine.tick(sim_delta_minutes=1.0)


class AttentionQueueDisplayTests(unittest.TestCase):
    def test_popup_surfaces_in_queue(self) -> None:
        items = build_attention_queue(
            fkcm_targets=[],
            task_rows=[],
            sim_minutes=12.0,
            entity_meta={"POP-1": {"popup": True, "last_updated_sim": 12.0}},
        )
        popup = next(i for i in items if i["kind"] == "POPUP")
        self.assertEqual(popup["entity_id"], "POP-1")
        self.assertIn("custody", popup["detail"].lower())

    def test_target_awaiting_tasking_surfaces(self) -> None:
        items = build_attention_queue(
            fkcm_targets=[
                {
                    "target_id": "HVT-SA6-01",
                    "target_name": "SA-6 site",
                    "phase": "Target",
                    "priority": 1,
                    "flags": ["awaiting_tasking"],
                    "last_updated_sim": 30.0,
                }
            ],
            task_rows=[],
            sim_minutes=30.0,
        )
        target = next(i for i in items if i["kind"] == "TARGET")
        self.assertEqual(target["entity_id"], "HVT-SA6-01")
        self.assertIn("awaiting_tasking", target["detail"])

    def test_tst_sorted_before_tasks(self) -> None:
        meta = seed_entity_meta_from_hvts(load_scenario()["highValueTargets"])
        promote_tst(meta, "HVT-SCUD-01", sim_minutes=22.0, trigger="SCUD_LAUNCH")
        rows = build_task_rows(
            tasks=[
                {
                    "task_id": "TSK-1",
                    "target_entity_id": "HVT-SA6-01",
                    "target_name": "SA-6",
                    "role": "SEAD",
                    "priority": 2,
                    "lifecycle_state": "NEW",
                    "status": "NEW",
                    "assigned_at_sim": 25.0,
                }
            ],
            kill_chains=[],
            platforms=[],
            entity_meta=meta,
            hvt_by_id={},
            sim_minutes=25.0,
        )
        items = build_attention_queue(
            fkcm_targets=[],
            task_rows=rows,
            sim_minutes=25.0,
            entity_meta=meta,
        )
        self.assertGreater(len(items), 1)
        self.assertEqual(items[0]["kind"], "TST")
        self.assertIn("minutes_remaining", items[0])

    def test_attention_item_shape_for_ui(self) -> None:
        items = build_attention_queue(
            fkcm_targets=[],
            task_rows=[
                {
                    "task_id": "T1",
                    "lifecycle_state": "NEW",
                    "target_name": "SA-6",
                    "role": "SEAD",
                    "priority": 1,
                    "target_entity_id": "HVT-SA6-01",
                    "assigned_at_sim": 20.0,
                    "kill_chain_phase": "Target",
                    "blocking_reasons": [],
                }
            ],
            sim_minutes=20.0,
        )
        task = next(i for i in items if i["kind"] == "TASK")
        for key in ("id", "kind", "title", "detail", "sim_minutes", "entity_id", "urgency", "priority"):
            self.assertIn(key, task)


class EngineAttentionSnapshotTests(unittest.TestCase):
    def test_snapshot_attention_queue_updates_with_tst(self) -> None:
        engine, _ = make_engine()
        meta = seed_entity_meta_from_hvts(engine._scenario.get("highValueTargets", []))
        promote_tst(meta, "HVT-SCUD-01", sim_minutes=22.0, trigger="SCUD_LAUNCH")
        engine._entity_meta.update(meta)
        pump_platforms(engine, 2)
        snap = engine.snapshot()
        kinds = {i["kind"] for i in snap.attention_queue}
        self.assertIn("TST", kinds)


class ThreatPictureMappingTests(unittest.TestCase):
    def test_header_counts_match_entity_state(self) -> None:
        engine, _ = make_engine()
        pump_platforms(engine, 2)
        tick_engine(engine, 15.0)
        snap = engine.snapshot()
        tp = snap.threat_picture
        opfor_air = sum(
            1 for e in snap.entities if e.get("affiliation") == "OPFOR" and e.get("domain") == "AIR"
        )
        opfor_surface = sum(
            1 for e in snap.entities if e.get("affiliation") == "OPFOR" and e.get("domain") == "SURFACE"
        )
        self.assertEqual(tp["entity_count"], len(snap.entities))
        self.assertEqual(tp["air_threats"], opfor_air)
        self.assertEqual(tp["surface_threats"], opfor_surface)

    def test_active_tasks_excludes_executed_and_aborted(self) -> None:
        engine, _ = make_engine()
        pump_platforms(engine, 2)
        tick_engine(engine, 5.0)
        snap = engine.snapshot()
        expected = sum(
            1
            for t in engine._tasks.values()
            if normalize_lifecycle(t) in ("NEW", "QUEUED", "ANALYZING", "ASSIGNMENT", "ACCEPTED")
        )
        self.assertEqual(snap.threat_picture["active_tasks"], expected)


if __name__ == "__main__":
    unittest.main()
