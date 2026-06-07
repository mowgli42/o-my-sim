"""Golden message-sequence replay for F2T2EA kill-chain (Grok review item #5)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from uci_common.gw_messages import TaskStatusMsg
from uci_common.kill_chain_orchestrator import KillChainOrchestrator
from uci_common.scenario import load_scenario

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "golden" / "mini_f2t2ea_sequence.json"


class GoldenBusReplayTests(unittest.TestCase):
    def test_mini_f2t2ea_sequence_fixture(self) -> None:
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        target = data["target_entity_id"]
        published: list[tuple[str, str]] = []
        orch = KillChainOrchestrator(load_scenario(), publish=lambda t, x: published.append((t, x)))

        for step in data["steps"]:
            action = step["action"]
            if action == "set_phase":
                orch.set_phase(target, step["phase"], step.get("notes", ""))
            elif action == "task_status":
                orch.on_task_status(
                    TaskStatusMsg(
                        task_id=step["task_id"],
                        status=step["status"],
                        reason=step.get("reason", ""),
                    ),
                    target,
                )
            elif action == "expect_phase":
                self.assertEqual(
                    orch.kill_chains[target].phase,
                    step["phase"],
                    msg=f"expected phase {step['phase']} after prior steps",
                )
            else:
                self.fail(f"unknown step action: {action}")

        self.assertGreater(len(published), 0, "orchestrator should emit kill-chain XML on transitions")


if __name__ == "__main__":
    unittest.main()
