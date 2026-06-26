"""Time-sensitive target (TST) task allocation and alerting tests."""

from __future__ import annotations

import time
import unittest

from uci_common.gw_messages import PlatformStatusReport
from uci_common.mission_ui import build_attention_queue
from uci_common.scenario import load_scenario
from uci_common.task_allocation_core import platform_weapon_eligible, select_best_platform
from uci_common.task_allocator import TaskAllocator
from uci_common.tst_policy import (
    promote_tst,
    resolve_role_for_target,
    seed_entity_meta_from_hvts,
    tst_state,
)
from uci_common.view_models import build_task_rows


class TstPolicyTests(unittest.TestCase):
    def test_promote_tst_sets_expiry(self) -> None:
        meta: dict = {}
        promote_tst(meta, "HVT-SCUD-01", sim_minutes=22.0, window_minutes=12.0, trigger="SCUD_LAUNCH")
        state = tst_state(meta["HVT-SCUD-01"], 25.0)
        self.assertTrue(state["is_time_sensitive"])
        self.assertAlmostEqual(float(state["minutes_remaining"]), 9.0, places=1)

    def test_resolve_role_from_target_type(self) -> None:
        hvt = {"type": "SAM_SITE", "killChain": {"preferredRoles": ["SEAD"]}}
        self.assertEqual(resolve_role_for_target(requested_role="AUTO", hvt=hvt), "SEAD")

    def test_seed_entity_meta_from_hvts(self) -> None:
        scenario = load_scenario()
        meta = seed_entity_meta_from_hvts(scenario["highValueTargets"])
        self.assertEqual(meta["HVT-SCUD-01"]["target_type"], "SCUD_LAUNCHER")
        self.assertEqual(meta["HVT-SCUD-01"]["tst_config"]["windowMinutes"], 12)


class WeaponMatchingTests(unittest.TestCase):
    def test_depleted_weapons_block_strike(self) -> None:
        ps = PlatformStatusReport(
            platform_id="COAL-F16C-02",
            callsign="VIPER02",
            platform_type="F-16C",
            latitude=28.0,
            longitude=48.0,
            fuel_percent=80.0,
            weapons_remaining=0,
            subsystems={"weapons": "EMPTY", "harm": "READY"},
        )
        ok, reason = platform_weapon_eligible(ps, "STRIKE", "SCUD_LAUNCHER")
        self.assertFalse(ok)
        self.assertEqual(reason, "weapons_depleted")

    def test_sead_requires_harm_subsystem(self) -> None:
        ps = PlatformStatusReport(
            platform_id="COAL-F16C-02",
            callsign="VIPER02",
            platform_type="F-16C",
            latitude=28.0,
            longitude=48.0,
            fuel_percent=80.0,
            weapons_remaining=4,
            subsystems={"weapons": "READY", "harm": "EMPTY"},
        )
        ok, reason = platform_weapon_eligible(ps, "SEAD", "SAM_SITE")
        self.assertFalse(ok)
        self.assertEqual(reason, "harm_not_ready")


class TstAllocatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scenario = load_scenario()
        self.published: list[tuple[str, str]] = []
        self.allocator = TaskAllocator(
            self.scenario,
            publish=lambda t, x: self.published.append((t, x)),
        )
        for p in self.scenario["coalitionPlatforms"]:
            if p.get("role") not in ("SEAD", "STRIKE", "CAS"):
                continue
            pid = p["platformId"]
            ip = p.get("initialPosition", p.get("orbit", {"lat": 28, "lon": 48}))
            subs = dict(p.get("subsystems") or {})
            self.allocator.update_platform(
                PlatformStatusReport(
                    platform_id=pid,
                    callsign=p.get("callsign", pid),
                    platform_type=p.get("type", ""),
                    latitude=float(ip.get("lat", 28)),
                    longitude=float(ip.get("lon", 48)),
                    fuel_percent=80.0,
                    weapons_remaining=int(p.get("weaponsRemaining", 4)),
                    subsystems=subs,
                )
            )
        self.allocator.set_sim_minutes(22.0)
        self.allocator.promote_time_sensitive("HVT-SCUD-01", trigger="SCUD_LAUNCH")
        self.allocator.update_entity(
            "HVT-SCUD-01",
            {
                "entity_id": "HVT-SCUD-01",
                "latitude": 29.1,
                "longitude": 48.1,
                "confidence": 0.88,
                "affiliation": "OPFOR",
            },
        )

    def test_tst_scud_assigns_strike_platform_with_weapons(self) -> None:
        task_id = self.allocator.request_task("HVT-SCUD-01", "STRIKE", 1)
        deadline = time.time() + 3.0
        while time.time() < deadline:
            t = self.allocator.state.tasks.get(task_id)
            if t and t.get("assigned_platform_id"):
                break
            time.sleep(0.1)
        task = self.allocator.state.tasks[task_id]
        self.assertTrue(task.get("is_time_sensitive"))
        self.assertTrue(task.get("assigned_platform_id"))
        plat = self.allocator.state.platforms[task["assigned_platform_id"]]
        self.assertGreater(plat.weapons_remaining, 0)

    def test_sead_sam_site_prefers_harm_platform(self) -> None:
        self.allocator.set_sim_minutes(20.0)
        self.allocator.update_entity(
            "HVT-SA6-01",
            {
                "entity_id": "HVT-SA6-01",
                "latitude": 29.6,
                "longitude": 47.5,
                "confidence": 0.9,
                "affiliation": "OPFOR",
            },
        )
        task_id = self.allocator.request_task("HVT-SA6-01", "SEAD", 1)
        deadline = time.time() + 3.0
        while time.time() < deadline:
            t = self.allocator.state.tasks.get(task_id)
            if t and t.get("assigned_platform_id"):
                break
            time.sleep(0.1)
        task = self.allocator.state.tasks[task_id]
        assigned = task.get("assigned_platform_id", "")
        self.assertTrue(assigned)
        plat_fixture = next(p for p in self.scenario["coalitionPlatforms"] if p["platformId"] == assigned)
        self.assertIn("SEAD", plat_fixture.get("capabilities", []))


class TstAttentionQueueTests(unittest.TestCase):
    def test_attention_queue_includes_tst(self) -> None:
        meta = seed_entity_meta_from_hvts(load_scenario()["highValueTargets"])
        promote_tst(meta, "HVT-SCUD-01", sim_minutes=22.0, trigger="SCUD_LAUNCH")
        rows = build_task_rows(
            tasks=[
                {
                    "task_id": "TSK-1",
                    "target_entity_id": "HVT-SCUD-01",
                    "target_name": "SCUD TEL",
                    "role": "STRIKE",
                    "priority": 1,
                    "lifecycle_state": "NEW",
                    "status": "NEW",
                    "assigned_at_sim": 25.0,
                }
            ],
            kill_chains=[],
            platforms=[],
            entity_meta=meta,
            hvt_by_id={"HVT-SCUD-01": {"type": "SCUD_LAUNCHER"}},
            sim_minutes=25.0,
        )
        items = build_attention_queue(
            fkcm_targets=[],
            task_rows=rows,
            sim_minutes=25.0,
            entity_meta=meta,
        )
        kinds = {i["kind"] for i in items}
        self.assertIn("TST", kinds)


if __name__ == "__main__":
    unittest.main()
