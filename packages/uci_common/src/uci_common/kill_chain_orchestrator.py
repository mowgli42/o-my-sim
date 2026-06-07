"""F2T2EA kill-chain orchestrator (FOLLOW_ON §6)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from uci_common.gw_messages import KillChainState, TaskStatusMsg, build_killchain_xml
from uci_common.topics import TOPIC_KILLCHAIN

PublishFn = Callable[[str, str], None]

F2T2EA = ["Find", "Fix", "Track", "Target", "Engage", "Assess"]


@dataclass
class KillChainOrchestrator:
    scenario: dict[str, Any]
    publish: PublishFn
    kill_chains: dict[str, KillChainState] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.kill_chains:
            for hvt in self.scenario.get("highValueTargets", []):
                if hvt.get("killChain", {}).get("driver"):
                    eid = hvt["entityId"]
                    self.kill_chains[eid] = KillChainState(
                        target_entity_id=eid,
                        target_name=hvt.get("name", eid),
                        phase="Find",
                        notes="Awaiting sensor custody",
                    )

    def reset(self) -> None:
        self.kill_chains.clear()
        self.__post_init__()

    def set_phase(self, entity_id: str, phase: str, notes: str = "") -> None:
        kc = self.kill_chains.get(entity_id)
        if not kc:
            return
        kc.phase = phase
        if notes:
            kc.notes = notes
        self._emit(kc)

    def on_task_assigned(self, entity_id: str, task_id: str, role: str, platform_id: str) -> None:
        kc = self.kill_chains.get(entity_id)
        if not kc:
            return
        kc.phase = "Target"
        kc.active_task_id = task_id
        kc.notes = f"Task {role} → {platform_id}"
        self._emit(kc)

    def on_task_status(self, ts: TaskStatusMsg, target_entity_id: str) -> None:
        kc = self.kill_chains.get(target_entity_id)
        if not kc:
            return
        if ts.status.upper() == "IN_PROGRESS":
            kc.phase = "Engage"
            kc.notes = "Strike package commits"
            self._emit(kc)
        elif ts.status.upper() == "COMPLETE":
            kc.phase = "Assess"
            kc.notes = ts.reason or "BDA complete — restrike not required"
            self._emit(kc)

    def on_signal_fix(self, target_entity_id: str, report_id: str) -> None:
        kc = self.kill_chains.get(target_entity_id)
        if kc and kc.phase == "Find":
            kc.phase = "Fix"
            kc.notes = f"SAT cue {report_id} corroborates position"
            self._emit(kc)

    def on_entity_confidence(self, entity_id: str, confidence: float) -> None:
        kc = self.kill_chains.get(entity_id)
        if kc and kc.phase == "Find" and confidence >= 0.7:
            kc.phase = "Track"
            kc.notes = "Continuous custody established"
            self._emit(kc)

    def ingest_killchain(self, kc: KillChainState) -> None:
        self.kill_chains[kc.target_entity_id] = kc

    def _emit(self, kc: KillChainState) -> None:
        self.publish(TOPIC_KILLCHAIN, build_killchain_xml(kc))
