from __future__ import annotations

import unittest

from uci_common.fkcm import build_fkcm_targets
from uci_common.gw_messages import CorrelatedEntity
from uci_common.mission_ui import build_attention_queue
from uci_common.task_readiness import assess_task_readiness
from uci_common.topics import TOPIC_KILLCHAIN, TOPIC_TASK, TOPIC_TASK_STATUS
from uci_common.view_models import build_task_rows, normalize_lifecycle

from gulfwar_test_helpers import (
    advance_task_sync,
    allocate_and_finish,
    inject_cue,
    make_engine,
    mini_scenario,
    pump_platforms,
    row_by_target,
    seed_entity,
    task_by_id,
)


class KillChainTaskWorkflowTests(unittest.TestCase):
    """Tasks must progress through F2T2EA without disappearing from task/kill-chain views."""

    def test_ato_tasks_survive_reset_and_appear_in_task_rows(self) -> None:
        engine, _ = make_engine()
        engine.reset()
        snap = engine.snapshot()
        self.assertGreaterEqual(len(snap.tasks), 1)
        rows = snap.task_rows
        self.assertEqual(len(rows), len(snap.tasks))
        isr_rows = [r for r in rows if r.get("role") == "ISR"]
        self.assertTrue(isr_rows)
        self.assertEqual(isr_rows[0]["lifecycle_state"], "ACCEPTED")
        self.assertEqual(isr_rows[0]["queue_status"], "active")

    def test_easy_sead_assignment_reaches_assignment(self) -> None:
        engine, published = make_engine()
        engine.reset()
        seed_entity(engine, "HVT-SA6-01", confidence=0.88)
        inject_cue(engine, "HVT-SA6-01", semi_major_nm=2.0)
        pump_platforms(engine, 2)

        task_id = allocate_and_finish(engine, "HVT-SA6-01", "SEAD", 1)
        task = engine._tasks[task_id]
        self.assertEqual(normalize_lifecycle(task), "ASSIGNMENT")
        self.assertTrue(task.get("assigned_platform_id"))
        self.assertIn(TOPIC_TASK, [t for t, _ in published])

        snap = engine.snapshot()
        row = next(r for r in snap.task_rows if r["task_id"] == task_id)
        self.assertEqual(row["kill_chain_phase"], "Target")
        self.assertTrue(row["is_actionable"])

    def test_full_kill_chain_lifecycle_not_lost(self) -> None:
        engine, _ = make_engine()
        engine.reset()
        seed_entity(engine, "HVT-SA6-01", confidence=0.9)
        inject_cue(engine, "HVT-SA6-01", semi_major_nm=1.5)
        pump_platforms(engine, 2)

        task_id = allocate_and_finish(engine, "HVT-SA6-01", "SEAD", 1)
        phases: list[str] = [engine._kill_chains["HVT-SA6-01"].phase]

        engine._advance_task(task_id)
        phases.append(engine._kill_chains["HVT-SA6-01"].phase)
        engine._complete_task(task_id)
        phases.append(engine._kill_chains["HVT-SA6-01"].phase)

        snap = engine.snapshot()
        task = task_by_id(snap.tasks, task_id)
        self.assertEqual(normalize_lifecycle(task), "EXECUTED")
        self.assertEqual(phases[0], "Target")
        self.assertEqual(phases[1], "Engage")
        self.assertEqual(phases[2], "Assess")
        self.assertEqual(engine._kill_chains["HVT-SA6-01"].phase, "Assess")
        self.assertEqual(engine._kill_chains["HVT-SA6-01"].active_task_id, task_id)

        row = next(r for r in snap.task_rows if r["task_id"] == task_id)
        self.assertEqual(row["lifecycle_state"], "EXECUTED")
        self.assertEqual(row["kill_chain_phase"], "Assess")
        self.assertGreaterEqual(len(row["history"]), 3)

    def test_strike_queued_when_ellipse_too_large(self) -> None:
        engine, published = make_engine()
        engine.reset()
        seed_entity(engine, "HVT-SCUD-01", confidence=0.9)
        inject_cue(engine, "HVT-SCUD-01", semi_major_nm=10.0)
        pump_platforms(engine, 2)

        task_id = allocate_and_finish(engine, "HVT-SCUD-01", "STRIKE", 1)
        task = engine._tasks[task_id]
        self.assertEqual(task["lifecycle_state"], "QUEUED")
        self.assertIn("ellipse_too_large", task.get("blocking_reasons", []))
        self.assertFalse(task.get("is_actionable", True))
        self.assertNotIn(TOPIC_TASK, [t for t, _ in published])

        snap = engine.snapshot()
        row = next(r for r in snap.task_rows if r["task_id"] == task_id)
        self.assertEqual(row["queue_status"], "blocked")
        self.assertIn("ellipse_too_large", row["blocking_reasons"])

    def test_isr_proceeds_despite_large_ellipse(self) -> None:
        engine, _ = make_engine()
        engine.reset()
        inject_cue(engine, "HVT-SCUD-01", semi_major_nm=15.0)
        pump_platforms(engine, 1)

        task_id = allocate_and_finish(engine, "HVT-SCUD-01", "ISR", 1)
        task = engine._tasks[task_id]
        self.assertIn(normalize_lifecycle(task), ("ASSIGNMENT", "ACCEPTED", "NEW", "ANALYZING"))

    def test_task_aborted_when_no_platform_in_range(self) -> None:
        sc = mini_scenario()
        sc["taskAllocationDefaults"]["maxAssignDistanceNm"] = 0.1
        engine, _ = make_engine(sc)
        engine.reset()
        seed_entity(engine, "HVT-SA6-01")
        pump_platforms(engine, 2)

        task_id = allocate_and_finish(engine, "HVT-SA6-01", "SEAD", 1)
        task = engine._tasks[task_id]
        self.assertEqual(task["lifecycle_state"], "ABORTED")
        snap = engine.snapshot()
        row = next(r for r in snap.task_rows if r["task_id"] == task_id)
        self.assertEqual(row["queue_status"], "aborted")

    def test_pending_task_in_attention_queue(self) -> None:
        engine, _ = make_engine()
        engine.reset()
        pump_platforms(engine, 1)
        engine._allocate_task("HVT-ARMOR-01", "CAS", 2)
        pending = [t for t in engine._tasks.values() if t.get("lifecycle_state") == "NEW"]
        self.assertTrue(pending)

        snap = engine.snapshot()
        q = snap.attention_queue
        self.assertTrue(any(i["kind"] == "TASK" for i in q))

    def test_multiple_tasks_same_target_preserve_kill_chain_link(self) -> None:
        engine, _ = make_engine()
        engine.reset()
        seed_entity(engine, "HVT-SCUD-01", confidence=0.9)
        inject_cue(engine, "HVT-SCUD-01", semi_major_nm=1.0)
        pump_platforms(engine, 2)

        isr_id = allocate_and_finish(engine, "HVT-SCUD-01", "ISR", 1)
        strike_id = allocate_and_finish(engine, "HVT-SCUD-01", "STRIKE", 1)
        self.assertNotEqual(isr_id, strike_id)
        scud_tasks = [t for t in engine._tasks.values() if t["target_entity_id"] == "HVT-SCUD-01"]
        self.assertGreaterEqual(len(scud_tasks), 2)
        kc = engine._kill_chains["HVT-SCUD-01"]
        self.assertIn(kc.active_task_id, {isr_id, strike_id})

    def test_tasks_persist_across_many_ticks(self) -> None:
        engine, _ = make_engine()
        engine.reset()
        seed_entity(engine, "HVT-SA6-01", confidence=0.85)
        inject_cue(engine, "HVT-SA6-01", semi_major_nm=2.0)
        pump_platforms(engine, 2)
        task_id = allocate_and_finish(engine, "HVT-SA6-01", "SEAD", 1)

        for _ in range(15):
            engine.tick(sim_delta_minutes=2.0)

        self.assertIn(task_id, engine._tasks)
        snap = engine.snapshot()
        self.assertTrue(any(r["task_id"] == task_id for r in snap.task_rows))

    def test_fkcm_awaiting_tasking_when_target_phase_stale(self) -> None:
        rows = build_fkcm_targets(
            sim_minutes=30.0,
            kill_chains=[
                {
                    "target_entity_id": "HVT-SA6-01",
                    "target_name": "SA-6",
                    "phase": "Target",
                    "active_task_id": "TSK-1",
                }
            ],
            entities=[
                {
                    "entity_id": "HVT-SA6-01",
                    "latitude": 29.6,
                    "longitude": 47.5,
                    "confidence": 0.8,
                    "affiliation": "OPFOR",
                    "sources": ["MTI-1"],
                }
            ],
            tasks=[
                {
                    "task_id": "TSK-1",
                    "target_entity_id": "HVT-SA6-01",
                    "role": "SEAD",
                    "status": "ASSIGNED",
                    "assigned_at_sim": 20.0,
                }
            ],
            entity_meta={"HVT-SA6-01": {"last_updated_sim": 24.0}},
        )
        self.assertIn("awaiting_tasking", rows[0]["flags"])

    def test_queued_task_surfaces_in_attention_queue(self) -> None:
        q = build_attention_queue(
            fkcm_targets=[],
            task_rows=[
                {
                    "task_id": "TSK-Q",
                    "lifecycle_state": "QUEUED",
                    "target_name": "SCUD",
                    "role": "STRIKE",
                    "priority": 1,
                    "blocking_reasons": ["ellipse_too_large"],
                    "kill_chain_phase": "Fix",
                }
            ],
            sim_minutes=10.0,
        )
        self.assertTrue(any("ellipse" in i.get("detail", "") for i in q))

    def test_timeline_task_request_integrates_with_kill_chain(self) -> None:
        sc = mini_scenario()
        sc["timeline"] = [
            {
                "simOffsetMinutes": 5,
                "event": "TASK_REQUEST",
                "entityId": "HVT-ARMOR-01",
                "role": "CAS",
                "priority": 2,
                "narrative": "CAS request",
            }
        ]
        engine, published = make_engine(sc)
        engine.reset()
        seed_entity(engine, "HVT-ARMOR-01", confidence=0.88)
        pump_platforms(engine, 2)

        for _ in range(4):
            engine.tick(sim_delta_minutes=2.0)

        armor_tasks = [t for t in engine._tasks.values() if t.get("target_entity_id") == "HVT-ARMOR-01"]
        self.assertTrue(armor_tasks)
        for t in list(armor_tasks):
            if t.get("lifecycle_state") in ("NEW", "ANALYZING"):
                allocate_and_finish(engine, "HVT-ARMOR-01", "CAS", 2)
                break
        armor_tasks = [t for t in engine._tasks.values() if t.get("target_entity_id") == "HVT-ARMOR-01"]
        self.assertTrue(
            any(normalize_lifecycle(t) in ("ASSIGNMENT", "ACCEPTED", "EXECUTED", "QUEUED", "ABORTED") for t in armor_tasks)
        )
        self.assertIn("HVT-ARMOR-01", engine._kill_chains)

    def test_kill_chain_row_matches_task_row_phase(self) -> None:
        engine, _ = make_engine()
        engine.reset()
        seed_entity(engine, "HVT-SA6-01", confidence=0.9)
        inject_cue(engine, "HVT-SA6-01", semi_major_nm=1.5)
        pump_platforms(engine, 2)
        task_id = allocate_and_finish(engine, "HVT-SA6-01", "SEAD", 1)
        snap = engine.snapshot()
        fkcm = row_by_target(snap.fkcm_targets, "HVT-SA6-01")
        task_row = next(r for r in snap.task_rows if r["task_id"] == task_id)
        self.assertEqual(fkcm["phase"], task_row["kill_chain_phase"])
        self.assertIn("SEAD", fkcm["assigned_task"])


class TaskRowIntegrityTests(unittest.TestCase):
    def test_build_task_rows_includes_blocking_metadata(self) -> None:
        rows = build_task_rows(
            tasks=[
                {
                    "task_id": "T1",
                    "target_entity_id": "HVT-SCUD-01",
                    "role": "STRIKE",
                    "lifecycle_state": "QUEUED",
                    "blocking_reasons": ["ellipse_too_large"],
                    "is_actionable": False,
                }
            ],
            kill_chains=[{"target_entity_id": "HVT-SCUD-01", "phase": "Fix"}],
            platforms=[],
            entities=[{"entity_id": "HVT-SCUD-01", "confidence": 0.9}],
            cues=[{"target_entity_id": "HVT-SCUD-01", "semi_major_nm": 9.0}],
        )
        self.assertEqual(rows[0]["queue_status"], "blocked")
        self.assertIn("ellipse_too_large", rows[0]["blocking_reasons"])

    def test_executed_task_not_dropped_from_grid_sort(self) -> None:
        rows = build_task_rows(
            tasks=[
                {"task_id": "T-old", "lifecycle_state": "EXECUTED", "assigned_at_sim": 40, "target_entity_id": "A"},
                {"task_id": "T-new", "lifecycle_state": "NEW", "assigned_at_sim": 5, "target_entity_id": "B"},
            ],
            kill_chains=[],
            platforms=[],
        )
        ids = [r["task_id"] for r in rows]
        self.assertIn("T-old", ids)
        self.assertIn("T-new", ids)


if __name__ == "__main__":
    unittest.main()
