"""Kill-chain orchestrator tests."""

from __future__ import annotations

import unittest

from uci_common.gw_messages import TaskStatusMsg
from uci_common.kill_chain_orchestrator import KillChainOrchestrator
from uci_common.scenario import load_scenario


class KillChainOrchestratorTests(unittest.TestCase):
    def test_phase_progression_on_task_status(self) -> None:
        published: list[tuple[str, str]] = []
        kc = KillChainOrchestrator(load_scenario(), publish=lambda t, x: published.append((t, x)))
        kc.set_phase("HVT-SA6-01", "Target", "tasking")
        kc.on_task_status(TaskStatusMsg(task_id="T1", status="IN_PROGRESS", reason="ack"), "HVT-SA6-01")
        self.assertEqual(kc.kill_chains["HVT-SA6-01"].phase, "Engage")
        kc.on_task_status(TaskStatusMsg(task_id="T1", status="COMPLETE", reason="bda"), "HVT-SA6-01")
        self.assertEqual(kc.kill_chains["HVT-SA6-01"].phase, "Assess")


if __name__ == "__main__":
    unittest.main()
