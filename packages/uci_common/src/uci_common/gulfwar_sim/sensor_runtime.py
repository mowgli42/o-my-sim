"""Shared runtime for Gulf War sensor sim microservices."""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable

from uci_common.bus import RedisBus
from uci_common.gulfwar_sim.messages import ScenarioEventMsg, parse_scenario_clock_xml, parse_scenario_event_xml
from uci_common.gulfwar_sim.motion import advance_positions, init_positions
from uci_common.scenario import load_scenario
from uci_common.topics import TOPIC_SCENARIO_CLOCK, TOPIC_SCENARIO_EVENT

logger = logging.getLogger("gulfwar-sensor")


class SensorSimRuntime:
    """Subscribe to scenario clock/events; maintain positions and active feeds."""

    def __init__(self, *, feed_ids: set[str] | None = None) -> None:
        self.bus = RedisBus()
        self.scenario = load_scenario()
        self.positions = init_positions(self.scenario)
        self.sim_minutes = 0.0
        self.active_feeds: set[str] = set(feed_ids or ())
        self._feed_filter = feed_ids
        self._on_clock: Callable[[float], None] | None = None
        self._on_event: Callable[[ScenarioEventMsg], None] | None = None
        self._lock = threading.Lock()

    def on_clock(self, handler: Callable[[float], None]) -> None:
        self._on_clock = handler

    def on_event(self, handler: Callable[[ScenarioEventMsg], None]) -> None:
        self._on_event = handler

    def _handle(self, topic: str, xml_body: str) -> None:
        try:
            if topic == TOPIC_SCENARIO_CLOCK:
                clock = parse_scenario_clock_xml(xml_body)
                with self._lock:
                    prev = self.sim_minutes
                    self.sim_minutes = clock.sim_minutes
                    if self.sim_minutes > prev:
                        advance_positions(self.scenario, self.positions, self.sim_minutes, self.sim_minutes - prev)
                    if self._on_clock:
                        self._on_clock(self.sim_minutes)
            elif topic == TOPIC_SCENARIO_EVENT:
                ev = parse_scenario_event_xml(xml_body)
                if ev.event_type == "SCENARIO_LOAD" and (ev.entity_id or ev.narrative):
                    slug = ev.entity_id or ev.narrative
                    with self._lock:
                        self.scenario = load_scenario(slug)
                        self.positions = init_positions(self.scenario)
                        self.sim_minutes = 0.0
                        self.active_feeds = set(self._feed_filter or ())
                    logger.info("Scenario reloaded: %s", slug)
                elif ev.event_type == "INJECT_RAW_TRACKS" and ev.feed_id:
                    if self._feed_filter is None or ev.feed_id in self._feed_filter:
                        self.active_feeds.add(ev.feed_id)
                        logger.info("Feed activated: %s", ev.feed_id)
                elif ev.event_type == "INJECT_SIGNAL_REPORT" and ev.feed_id:
                    if self._feed_filter is None or ev.feed_id in self._feed_filter:
                        self.active_feeds.add(ev.feed_id)
                if self._on_event:
                    self._on_event(ev)
        except Exception:
            logger.exception("Sensor runtime handler error on %s", topic)

    def start(self) -> None:
        topics = [TOPIC_SCENARIO_CLOCK, TOPIC_SCENARIO_EVENT]
        threading.Thread(target=lambda: self.bus.subscribe(topics, self._handle), daemon=True).start()

    def feed_active(self, feed_id: str) -> bool:
        return feed_id in self.active_feeds

    def hvt_by_id(self) -> dict[str, dict[str, Any]]:
        return {h["entityId"]: h for h in self.scenario.get("highValueTargets", [])}
