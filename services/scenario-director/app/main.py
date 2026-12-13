"""Scenario director — multi-scenario orchestrator clock and timeline events."""

from __future__ import annotations

import asyncio
import logging
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from uci_common.bus import RedisBus
from uci_common.gulfwar_sim.director import ScenarioDirector
from uci_common.gulfwar_sim.messages import (
    ScenarioClockMsg,
    ScenarioEventMsg,
    build_scenario_clock_xml,
    build_scenario_event_xml,
)
from uci_common.scenario import catalog_entry, list_scenarios, load_scenario, mission_plan_path_for
from uci_common.sim_control import build_sim_status
from uci_common.topics import TOPIC_SCENARIO_CLOCK, TOPIC_SCENARIO_EVENT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("scenario-director")

app = FastAPI(title="Scenario Director", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
bus = RedisBus()
scenario = load_scenario()
director = ScenarioDirector(scenario)
_tick_min = float(os.getenv("SCENARIO_TICK_MINUTES", "1.0"))
_sleep = float(os.getenv("SCENARIO_TICK_SECONDS", "1.0"))
_ticks = 0
_paused = False
_component_flags = {
    "scenario_clock": True,
    "platform_sim": True,
    "sensor_feeds": True,
    "correlation": True,
    "tasking": True,
    "kill_chain": True,
}


class SeekBody(BaseModel):
    offset_minutes: float = Field(ge=0)


class ToggleBody(BaseModel):
    enabled: bool


class LoadScenarioBody(BaseModel):
    """Optional body; path param is the catalog id/slug when using /api/scenarios/{id}/load."""

    scenario: str | None = None
    reset: bool = True


def _publish_tick(result) -> None:
    clock = ScenarioClockMsg(sim_minutes=result.sim_minutes, scenario_id=director.scenario_id)
    bus.publish(TOPIC_SCENARIO_CLOCK, build_scenario_clock_xml(clock))
    for ev in result.new_events:
        bus.publish(TOPIC_SCENARIO_EVENT, build_scenario_event_xml(ev))
        logger.info("Event T+%.0f: %s %s", ev.sim_minutes, ev.event_type, ev.feed_id or ev.cue_id or "")


def _tick_once() -> None:
    global _ticks
    result = director.tick(_tick_min)
    _ticks += 1
    _publish_tick(result)


def _status() -> dict:
    return build_sim_status(
        scenario=scenario,
        sim_minutes=director.sim_minutes,
        running=not _paused,
        active_feeds=director.active_feeds,
        disabled_feeds=director._disabled_feeds,
        components=_component_flags,
        ticks=_ticks,
        narrative=director.narrative,
    )


def _apply_scenario(key: str) -> dict:
    """Load catalog scenario, reset director, notify publishers via SCENARIO_LOAD."""
    global scenario, _ticks
    entry = catalog_entry(key)
    if entry and entry.get("status") == "planned":
        raise HTTPException(
            status_code=409,
            detail=f"Scenario '{key}' is planned (fixture not ready). Pick a ready catalog row.",
        )
    try:
        scenario = load_scenario(key)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    director.load_scenario(scenario)
    _ticks = 0
    slug = str(scenario.get("_catalogId") or key)
    load_ev = ScenarioEventMsg(
        event_type="SCENARIO_LOAD",
        sim_minutes=0.0,
        entity_id=slug,
        narrative=slug,
    )
    bus.publish(TOPIC_SCENARIO_EVENT, build_scenario_event_xml(load_ev))
    _tick_once()
    logger.info("Loaded scenario %s (%s)", slug, scenario.get("scenarioId"))
    return _status()


async def _loop() -> None:
    director.reset()
    _tick_once()
    while True:
        if not _paused:
            _tick_once()
        await asyncio.sleep(_sleep)


@app.on_event("startup")
async def startup() -> None:
    asyncio.create_task(_loop())


@app.get("/api/scenarios")
def scenarios(include_planned: bool = True) -> dict:
    rows = list_scenarios(include_planned=include_planned)
    current = scenario.get("_catalogId") or scenario.get("scenarioId")
    return {
        "current": current,
        "scenario_id": scenario.get("scenarioId", ""),
        "scenarios": rows,
    }


@app.get("/api/scenarios/current")
def scenarios_current() -> dict:
    mp = mission_plan_path_for(scenario)
    return {
        **_status(),
        "catalog_id": scenario.get("_catalogId", ""),
        "fixture_path": scenario.get("_fixturePath", ""),
        "mission_plan_path": str(mp) if mp else scenario.get("missionPlanPath", ""),
        "platform_count": len(scenario.get("coalitionPlatforms", [])),
        "hvt_count": len(scenario.get("highValueTargets", [])),
    }


@app.post("/api/scenarios/{scenario_id}/load")
def load_scenario_api(scenario_id: str, body: LoadScenarioBody | None = None) -> dict:
    key = (body.scenario if body and body.scenario else None) or scenario_id
    return _apply_scenario(key)


@app.post("/api/scenarios/load")
def load_scenario_body(body: LoadScenarioBody) -> dict:
    if not body.scenario:
        raise HTTPException(status_code=400, detail="body.scenario required")
    return _apply_scenario(body.scenario)


@app.get("/api/sim/status")
def sim_status() -> dict:
    return _status()


@app.post("/api/demo/reset")
def reset() -> dict[str, str]:
    director.reset()
    global _ticks
    _ticks = 0
    _tick_once()
    return {"status": "ok"}


@app.post("/api/sim/pause")
def pause() -> dict:
    global _paused
    _paused = True
    return {"status": "ok", "running": False}


@app.post("/api/sim/resume")
def resume() -> dict:
    global _paused
    _paused = False
    return {"status": "ok", "running": True}


@app.post("/api/sim/step")
def step() -> dict:
    _tick_once()
    return _status()


@app.post("/api/sim/seek")
def seek(body: SeekBody) -> dict:
    global _ticks
    result = director.seek_to(body.offset_minutes, tick_step=_tick_min)
    _ticks = int(body.offset_minutes / _tick_min) if _tick_min else 0
    _publish_tick(result)
    return _status()


@app.post("/api/sim/feeds/{feed_id}")
def toggle_feed(feed_id: str, body: ToggleBody) -> dict:
    director.set_feed_enabled(feed_id, body.enabled)
    return _status()


@app.post("/api/sim/components/{component_id}")
def toggle_component(component_id: str, body: ToggleBody) -> dict:
    if component_id not in _component_flags:
        return {"status": "error", "message": f"Unknown component: {component_id}"}
    _component_flags[component_id] = body.enabled
    if component_id == "scenario_clock":
        global _paused
        _paused = not body.enabled
    return _status()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "scenario-director",
        "sim_minutes": director.sim_minutes,
        "ticks": _ticks,
        "running": not _paused,
        "scenario_id": director.scenario_id,
        "scenario_slug": scenario.get("_catalogId", ""),
        "active_feeds": sorted(director.active_feeds),
    }
