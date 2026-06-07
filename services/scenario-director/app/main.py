"""Scenario director — sim clock and timeline events for Gulf War sensor sims."""

from __future__ import annotations

import asyncio
import logging
import os
import threading

from fastapi import FastAPI

from uci_common.bus import RedisBus
from uci_common.gulfwar_sim.director import ScenarioDirector
from uci_common.gulfwar_sim.messages import (
    ScenarioClockMsg,
    build_scenario_clock_xml,
    build_scenario_event_xml,
)
from uci_common.scenario import load_scenario
from uci_common.topics import TOPIC_SCENARIO_CLOCK, TOPIC_SCENARIO_EVENT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("scenario-director")

app = FastAPI(title="Scenario Director", version="0.1.0")
bus = RedisBus()
director = ScenarioDirector(load_scenario())
_tick_min = float(os.getenv("SCENARIO_TICK_MINUTES", "1.0"))
_sleep = float(os.getenv("SCENARIO_TICK_SECONDS", "1.0"))
_ticks = 0


def _tick_once() -> None:
    global _ticks
    result = director.tick(_tick_min)
    _ticks += 1
    clock = ScenarioClockMsg(sim_minutes=result.sim_minutes, scenario_id=director.scenario_id)
    bus.publish(TOPIC_SCENARIO_CLOCK, build_scenario_clock_xml(clock))
    for ev in result.new_events:
        bus.publish(TOPIC_SCENARIO_EVENT, build_scenario_event_xml(ev))
        logger.info("Event T+%.0f: %s %s", ev.sim_minutes, ev.event_type, ev.feed_id or ev.cue_id or "")


async def _loop() -> None:
    director.reset()
    _tick_once()
    while True:
        await asyncio.sleep(_sleep)
        _tick_once()


@app.on_event("startup")
async def startup() -> None:
    asyncio.create_task(_loop())


@app.post("/api/demo/reset")
def reset() -> dict[str, str]:
    director.reset()
    global _ticks
    _ticks = 0
    _tick_once()
    return {"status": "ok"}


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "scenario-director",
        "sim_minutes": director.sim_minutes,
        "ticks": _ticks,
        "active_feeds": sorted(director.active_feeds),
    }
