"""Task allocator unit tests."""

from __future__ import annotations

import unittest

from uci_common.gw_messages import PlatformStatusReport
from uci_common.scenario import load_scenario
from uci_common.task_allocator import TaskAllocator


class TaskAllocatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scenario = load_scenario()
        self.published: list[tuple[str, str]] = []
        self.allocator = TaskAllocator(
            self.scenario,
            publish=lambda t, x: self.published.append((t, x)),
        )
        for p in self.scenario["coalitionPlatforms"][:3]:
            pid = p["platformId"]
            pos = p.get("initialPosition", p.get("orbit", {"lat": 27, "lon": 49}))
            self.allocator.update_platform(
                PlatformStatusReport(
                    platform_id=pid,
                    callsign=p.get("callsign", pid),
                    platform_type=p.get("type", ""),
                    latitude=float(pos.get("lat", 27)),
                    longitude=float(pos.get("lon", 49)),
                    fuel_percent=80.0,
                    weapons_remaining=4,
                )
            )
        self.allocator.update_entity(
            "HVT-SA6-01",
            {
                "entity_id": "HVT-SA6-01",
                "latitude": 29.6,
                "longitude": 47.5,
                "confidence": 0.85,
                "affiliation": "OPFOR",
            },
        )

    def test_request_task_publishes_assignment(self) -> None:
        import time

        task_id = self.allocator.request_task("HVT-SA6-01", "SEAD", 1)
        self.assertTrue(task_id)
        deadline = time.time() + 3.0
        while time.time() < deadline and not self.published:
            time.sleep(0.1)
        topics = {t for t, _ in self.published}
        self.assertIn("uci.task", topics)


if __name__ == "__main__":
    unittest.main()
