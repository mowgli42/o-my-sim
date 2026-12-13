"""Scenario director — timeline processing and feed activation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from uci_common.gulfwar_sim.messages import ScenarioEventMsg


@dataclass
class DirectorTickResult:
    sim_minutes: float
    narrative: str
    new_events: list[ScenarioEventMsg] = field(default_factory=list)
    activated_feeds: list[str] = field(default_factory=list)


class ScenarioDirector:
    """Replay scenario timeline; emit scenario events for sensor sims."""

    def __init__(self, scenario: dict[str, Any]) -> None:
        self._scenario = scenario
        self._sim_minutes = 0.0
        self._fired: set[int] = set()
        self._narrative = scenario.get("description", "")
        self._active_feeds: set[str] = set()
        self._disabled_feeds: set[str] = set()

    def load_scenario(self, scenario: dict[str, Any]) -> None:
        """Swap the active scenario fixture and reset clock/feeds."""
        self._scenario = scenario
        self.reset()

    @property
    def scenario(self) -> dict[str, Any]:
        return self._scenario

    @property
    def sim_minutes(self) -> float:
        return self._sim_minutes

    @property
    def narrative(self) -> str:
        return self._narrative

    @property
    def active_feeds(self) -> set[str]:
        return set(self._active_feeds)

    @property
    def scenario_id(self) -> str:
        return str(self._scenario.get("scenarioId", ""))

    def reset(self) -> None:
        self._sim_minutes = 0.0
        self._fired.clear()
        self._active_feeds.clear()
        self._disabled_feeds: set[str] = set()
        self._narrative = self._scenario.get("description", "")

    def seek_to(self, offset_minutes: float, *, tick_step: float = 1.0) -> DirectorTickResult:
        """Reset and fast-forward to scenario offset (replay timeline events)."""
        self.reset()
        last = DirectorTickResult(sim_minutes=0.0, narrative=self._narrative)
        step = max(0.1, float(tick_step))
        while self._sim_minutes < offset_minutes:
            delta = min(step, offset_minutes - self._sim_minutes)
            last = self.tick(delta)
        return last

    def set_feed_enabled(self, feed_id: str, enabled: bool) -> None:
        if enabled:
            self._disabled_feeds.discard(feed_id)
            self._active_feeds.add(feed_id)
        else:
            self._disabled_feeds.add(feed_id)
            self._active_feeds.discard(feed_id)

    def is_feed_enabled(self, feed_id: str) -> bool:
        return feed_id in self._active_feeds and feed_id not in self._disabled_feeds

    def tick(self, delta_minutes: float = 1.0) -> DirectorTickResult:
        self._sim_minutes += delta_minutes
        result = DirectorTickResult(sim_minutes=self._sim_minutes, narrative=self._narrative)

        # Fire by timeline index so multiple events at the same offset all run.
        for i, ev in enumerate(self._scenario.get("timeline", [])):
            t = int(ev.get("simOffsetMinutes", 0))
            if i in self._fired or self._sim_minutes < t:
                continue
            self._fired.add(i)
            self._narrative = ev.get("narrative", self._narrative)
            etype = ev.get("event", "")
            msg = ScenarioEventMsg(
                event_type=etype,
                sim_minutes=float(t),
                feed_id=ev.get("feedId", ""),
                cue_id=ev.get("cueId", ""),
                entity_id=ev.get("entityId", ""),
                phase=ev.get("phase", ""),
                role=ev.get("role", ""),
                priority=int(ev.get("priority", 0)),
                platform_id=ev.get("platformId", ""),
                narrative=ev.get("narrative", ""),
            )
            result.new_events.append(msg)
            if etype == "INJECT_RAW_TRACKS" and msg.feed_id:
                self._active_feeds.add(msg.feed_id)
                result.activated_feeds.append(msg.feed_id)
            elif etype == "INJECT_SIGNAL_REPORT" and msg.feed_id:
                self._active_feeds.add(msg.feed_id)
                result.activated_feeds.append(msg.feed_id)

        result.narrative = self._narrative
        return result

    def cue_by_id(self, cue_id: str) -> dict[str, Any] | None:
        for cue in self._scenario.get("satelliteCues", []):
            if cue["cueId"] == cue_id:
                return cue
        return None

    def feed_targets(self, feed_id: str) -> list[str]:
        for f in self._scenario.get("sensorFeeds", []):
            if f.get("feedId") == feed_id:
                return list(f.get("targets", []))
        return []

    def naval_contacts(self, affiliation: str | None = None) -> list[dict[str, Any]]:
        contacts = self._scenario.get("navalContacts", [])
        if affiliation:
            return [c for c in contacts if c.get("affiliation") == affiliation]
        return contacts
