"""External uci.task / uci.task.status ingestion (P1 — Redis multi-process)."""

from __future__ import annotations

import os
import threading
import time
import unittest

from uci_common.bus import RedisBus
from uci_common.gulfwar_engine import GulfWarEngine
from uci_common.gw_messages import TaskAllocation, TaskStatusMsg, build_task_status_xml, build_task_xml
from uci_common.topics import TOPIC_TASK, TOPIC_TASK_STATUS


class ExternalTaskIngestTests(unittest.TestCase):
    def test_ingest_advisor_isr_task_direct(self) -> None:
        engine = GulfWarEngine(publish=lambda *_: None)
        engine.reset()
        alloc = TaskAllocation(
            task_id="ADV-ISR-HVT-SA6-ABC123",
            target_entity_id="HVT-SA6",
            assigned_platform_id="E-3-MAGIC",
            role="ISR",
            priority=2,
        )
        engine.ingest_external_task(alloc)
        self.assertIn(alloc.task_id, engine._tasks)
        t = engine._tasks[alloc.task_id]
        self.assertEqual(t["assigned_platform_id"], "E-3-MAGIC")
        self.assertEqual(t["proposed_by"], "mission-advisor")

    def test_ingest_idempotent(self) -> None:
        engine = GulfWarEngine(publish=lambda *_: None)
        engine.reset()
        alloc = TaskAllocation(
            task_id="ADV-ISR-HVT-SA6-DUP",
            target_entity_id="HVT-SA6",
            assigned_platform_id="E-3-MAGIC",
            role="ISR",
            priority=2,
        )
        engine.ingest_external_task(alloc)
        engine.ingest_external_task(alloc)
        self.assertEqual(len([k for k in engine._tasks if k.startswith("ADV-ISR-HVT-SA6-DUP")]), 1)

    @unittest.skipUnless(os.getenv("REDIS_URL"), "Set REDIS_URL for integration test")
    def test_redis_bus_isr_task_reaches_engine(self) -> None:
        bus = RedisBus()
        engine = GulfWarEngine(publish=bus.publish)
        engine.reset()
        engine.wire_bus_handlers(bus)
        time.sleep(0.3)
        alloc = TaskAllocation(
            task_id="ADV-ISR-HVT-SCUD-REDIS1",
            target_entity_id="HVT-SCUD",
            assigned_platform_id="U-2-DRAGON",
            role="ISR",
            priority=2,
        )
        bus.publish(TOPIC_TASK, build_task_xml(alloc))
        deadline = time.time() + 5.0
        while time.time() < deadline:
            if alloc.task_id in engine._tasks:
                break
            time.sleep(0.1)
        self.assertIn(alloc.task_id, engine._tasks)
        ts = TaskStatusMsg(task_id=alloc.task_id, status="IN_PROGRESS", reason="test")
        bus.publish(TOPIC_TASK_STATUS, build_task_status_xml(ts))
        time.sleep(0.3)
        self.assertEqual(engine._tasks[alloc.task_id]["status"], "IN_PROGRESS")


if __name__ == "__main__":
    unittest.main()
