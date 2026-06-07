"""Kill-chain service maps uci.task → target for F2T2EA status transitions."""

from __future__ import annotations

import os
import threading
import time
import unittest

from uci_common.bus import RedisBus
from uci_common.gw_messages import (
    TaskAllocation,
    TaskStatusMsg,
    build_task_status_xml,
    build_task_xml,
    parse_task_status_xml,
    parse_task_xml,
)
from uci_common.kill_chain_orchestrator import KillChainOrchestrator
from uci_common.scenario import load_scenario
from uci_common.topics import TOPIC_KILLCHAIN, TOPIC_TASK, TOPIC_TASK_STATUS


def _kc_handle(
    orchestrator: KillChainOrchestrator,
    task_targets: dict[str, str],
    topic: str,
    xml_body: str,
) -> None:
    """Mirror kill-chain-service handler (task map + status)."""
    if topic == TOPIC_TASK:
        task = parse_task_xml(xml_body)
        if task.task_id and task.target_entity_id:
            task_targets[task.task_id] = task.target_entity_id
            if task.assigned_platform_id:
                orchestrator.on_task_assigned(
                    task.target_entity_id,
                    task.task_id,
                    task.role,
                    task.assigned_platform_id,
                )
    elif topic == TOPIC_TASK_STATUS:
        ts = parse_task_status_xml(xml_body)
        eid = task_targets.get(ts.task_id, "")
        if eid:
            orchestrator.on_task_status(ts, eid)


class KillChainServiceTaskMapTests(unittest.TestCase):
    def test_task_xml_populates_target_for_status(self) -> None:
        published: list[tuple[str, str]] = []
        orchestrator = KillChainOrchestrator(load_scenario(), publish=lambda t, x: published.append((t, x)))
        targets: dict[str, str] = {}
        alloc = TaskAllocation(
            task_id="TSK-KC-01",
            target_entity_id="HVT-SA6-01",
            assigned_platform_id="F-16C-01",
            role="SEAD",
            priority=1,
        )
        _kc_handle(orchestrator, targets, TOPIC_TASK, build_task_xml(alloc))
        self.assertEqual(targets["TSK-KC-01"], "HVT-SA6-01")
        self.assertEqual(orchestrator.kill_chains["HVT-SA6-01"].phase, "Target")
        ts = TaskStatusMsg(task_id="TSK-KC-01", status="IN_PROGRESS", reason="commit")
        _kc_handle(orchestrator, targets, TOPIC_TASK_STATUS, build_task_status_xml(ts))
        self.assertEqual(orchestrator.kill_chains["HVT-SA6-01"].phase, "Engage")


class KillChainServiceRedisTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("REDIS_URL"), "Set REDIS_URL for integration test")
    def test_task_status_advances_killchain_on_bus(self) -> None:
        published: list[tuple[str, str]] = []
        bus = RedisBus()
        orchestrator = KillChainOrchestrator(load_scenario(), publish=lambda t, x: published.append((t, x)))
        orchestrator.set_phase("HVT-SA6-01", "Target", "tasking")
        targets: dict[str, str] = {}

        def handle(topic: str, xml: str) -> None:
            _kc_handle(orchestrator, targets, topic, xml)

        threading.Thread(
            target=lambda: bus.subscribe([TOPIC_TASK, TOPIC_TASK_STATUS], handle),
            daemon=True,
        ).start()
        time.sleep(0.3)
        alloc = TaskAllocation(
            task_id="TSK-REDIS-KC1",
            target_entity_id="HVT-SA6-01",
            assigned_platform_id="F-15C-01",
            role="SEAD",
            priority=1,
        )
        bus.publish(TOPIC_TASK, build_task_xml(alloc))
        time.sleep(0.2)
        bus.publish(
            TOPIC_TASK_STATUS,
            build_task_status_xml(TaskStatusMsg(task_id="TSK-REDIS-KC1", status="IN_PROGRESS", reason="ack")),
        )
        deadline = time.time() + 5.0
        while time.time() < deadline:
            if orchestrator.kill_chains["HVT-SA6-01"].phase == "Engage":
                break
            time.sleep(0.1)
        self.assertEqual(orchestrator.kill_chains["HVT-SA6-01"].phase, "Engage")
        self.assertTrue(any(t == TOPIC_KILLCHAIN for t, _ in published))


if __name__ == "__main__":
    unittest.main()
