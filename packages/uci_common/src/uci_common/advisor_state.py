"""In-memory battlespace picture for the mission advisor."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AdvisorWorldState:
    sim_minutes: float = 0.0
    narrative: str = ""
    entities: dict[str, dict[str, Any]] = field(default_factory=dict)
    kill_chains: dict[str, dict[str, Any]] = field(default_factory=dict)
    tasks: dict[str, dict[str, Any]] = field(default_factory=dict)
    platforms: dict[str, dict[str, Any]] = field(default_factory=dict)
    cues: list[dict[str, Any]] = field(default_factory=list)
    suggestions: list[dict[str, Any]] = field(default_factory=list)
    isr_assignments: list[dict[str, Any]] = field(default_factory=list)
    last_actions: list[dict[str, Any]] = field(default_factory=list)
    _dedup_keys: set[str] = field(default_factory=set)

    def snapshot(self) -> dict[str, Any]:
        return {
            "sim_minutes": self.sim_minutes,
            "narrative": self.narrative,
            "entities": list(self.entities.values()),
            "kill_chains": list(self.kill_chains.values()),
            "tasks": list(self.tasks.values()),
            "platforms": list(self.platforms.values()),
            "cues": list(self.cues[-30:]),
            "suggestions": list(self.suggestions[-50:]),
            "isr_assignments": list(self.isr_assignments[-30:]),
            "last_actions": list(self.last_actions[-40:]),
        }

    def log_action(self, action: dict[str, Any]) -> None:
        action["sim_minutes"] = self.sim_minutes
        self.last_actions.append(action)
        if len(self.last_actions) > 100:
            self.last_actions.pop(0)

    def should_emit(self, dedup_key: str, cooldown_sim_min: float = 15.0) -> bool:
        if dedup_key in self._dedup_keys:
            return False
        self._dedup_keys.add(dedup_key)
        if len(self._dedup_keys) > 500:
            self._dedup_keys.clear()
        return True

    def has_open_isr_task(self, target_entity_id: str) -> bool:
        for t in self.tasks.values():
            if t.get("target_entity_id") != target_entity_id:
                continue
            role = (t.get("role") or "").upper()
            kind = (t.get("task_kind") or "").upper()
            if role == "ISR" or kind in ("ISR", "ISR_COLLECTION"):
                if t.get("status") not in ("COMPLETE", "ABORTED", "EXECUTED"):
                    return True
        return False

    def has_open_strike_task(self, target_entity_id: str) -> bool:
        strike_roles = {"STRIKE", "SEAD", "CAS", "MARITIME_STRIKE"}
        for t in self.tasks.values():
            if t.get("target_entity_id") != target_entity_id:
                continue
            if (t.get("role") or "").upper() in strike_roles:
                if t.get("status") not in ("COMPLETE", "ABORTED", "EXECUTED"):
                    return True
        return False

    def pick_isr_platform(self) -> str | None:
        for pid, p in self.platforms.items():
            caps = p.get("capabilities") or []
            if "ISR" in caps or "TRACK_FEED" in caps:
                return pid
            if p.get("platform_type") == "E-3":
                return pid
        for pid in self.platforms:
            return pid
        return "COAL-E3-01"

    def entity_for(self, entity_id: str) -> dict[str, Any] | None:
        return self.entities.get(entity_id)
