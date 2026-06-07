"""Shared helpers for Gulf War engine workflow tests."""

from __future__ import annotations

import copy
from typing import Any

from uci_common.gulfwar_engine import GulfWarEngine
from uci_common.gw_messages import CorrelatedEntity, RawTrackUpdate, SignalReport


def mini_scenario() -> dict[str, Any]:
    """Small scenario without bulk demo scale — fast deterministic tests."""
    return {
        "scenarioId": "TEST-MINI-01",
        "description": "Minimal test battlespace",
        "demoScale": {"enabled": False},
        "bbox": {"south": 28.0, "north": 31.5, "west": 46.0, "east": 49.5},
        "coalitionPlatforms": [
            {
                "platformId": "COAL-F16C-01",
                "callsign": "VIPER01",
                "type": "F-16C",
                "role": "SEAD",
                "initialPosition": {"lat": 25.9, "lon": 55.4, "altitudeFeet": 15000},
                "capabilities": ["SEAD", "STRIKE"],
                "initialFuelPercent": 80,
                "weaponsRemaining": 6,
            },
            {
                "platformId": "COAL-E3-01",
                "callsign": "MAGIC01",
                "type": "E-3",
                "role": "AWACS",
                "orbit": {"lat": 30.2, "lon": 48.0, "radiusNm": 80, "altitudeFeet": 30000},
                "capabilities": ["ISR", "TRACK_FEED"],
                "initialFuelPercent": 85,
                "weaponsRemaining": 0,
            },
            {
                "platformId": "COAL-A10-01",
                "callsign": "HAWG01",
                "type": "A-10",
                "role": "CAS",
                "initialPosition": {"lat": 27.5, "lon": 49.0, "altitudeFeet": 8000},
                "capabilities": ["CAS", "ARMOR_KILL"],
                "initialFuelPercent": 90,
                "weaponsRemaining": 10,
            },
        ],
        "highValueTargets": [
            {
                "entityId": "HVT-SA6-01",
                "name": "SA-6 Gainful site",
                "type": "SAM_SITE",
                "priority": 1,
                "affiliation": "OPFOR",
                "initialPosition": {"lat": 29.6, "lon": 47.5},
                "movement": {"pattern": "fixed"},
                "killChain": {"driver": True, "preferredRoles": ["SEAD"]},
            },
            {
                "entityId": "HVT-SCUD-01",
                "name": "SCUD TEL #1",
                "type": "SCUD_LAUNCHER",
                "priority": 1,
                "affiliation": "OPFOR",
                "initialPosition": {"lat": 29.1, "lon": 48.1},
                "movement": {"pattern": "fixed"},
                "killChain": {"driver": True, "preferredRoles": ["STRIKE", "ISR"]},
            },
            {
                "entityId": "HVT-ARMOR-01",
                "name": "Armor column",
                "type": "ARMOR_COLUMN",
                "priority": 2,
                "affiliation": "OPFOR",
                "initialPosition": {"lat": 29.4, "lon": 47.9},
                "movement": {"pattern": "fixed"},
                "killChain": {"driver": True, "preferredRoles": ["CAS"]},
            },
        ],
        "airTaskingOrder": [
            {
                "taskKind": "ISR_COLLECTION",
                "entityId": "HVT-SCUD-01",
                "role": "ISR",
                "priority": 1,
                "assignedPlatformId": "COAL-E3-01",
                "notes": "ISR on SCUD",
            },
        ],
        "timeline": [],
        "taskAllocationDefaults": {
            "maxAssignDistanceNm": 500,
            "weights": {"distance": 1.0, "capabilityGap": 50.0, "fuelPenalty": 20.0, "busyPenalty": 15.0},
        },
        "correlationDefaults": {
            "positionGateNm": 5.0,
            "surfaceGateNm": 2.0,
            "signalCueAssociationNm": 3.0,
            "spawnThreshold": 12.0,
            "mergeThreshold": 8.0,
        },
        "sensorFeeds": [],
        "navalContacts": [],
        "satelliteCues": [],
    }


def make_engine(scenario: dict[str, Any] | None = None) -> tuple[GulfWarEngine, list[tuple[str, str]]]:
    published: list[tuple[str, str]] = []

    def pub(topic: str, body: str) -> None:
        published.append((topic, body))

    sc = copy.deepcopy(scenario or mini_scenario())
    engine = GulfWarEngine(publish=pub, scenario=sc)
    return engine, published


def pump_platforms(engine: GulfWarEngine, ticks: int = 2) -> None:
    """Publish platform status so task allocator has assets."""
    for _ in range(ticks):
        engine.tick(sim_delta_minutes=1.0)


def seed_entity(
    engine: GulfWarEngine,
    entity_id: str,
    *,
    lat: float = 29.5,
    lon: float = 47.5,
    confidence: float = 0.85,
    domain: str = "GROUND",
) -> None:
    ent = CorrelatedEntity(
        entity_id=entity_id,
        latitude=lat,
        longitude=lon,
        domain=domain,
        affiliation="OPFOR",
        platform_type="SAM_SITE",
        confidence=confidence,
        contributor_track_ids=[f"MTI-{entity_id}"],
    )
    engine._entities[entity_id] = ent
    engine._entity_meta[entity_id] = {"last_updated_sim": engine._sim_minutes, "confidence": confidence}


def inject_cue(
    engine: GulfWarEngine,
    target_entity_id: str,
    *,
    semi_major_nm: float = 1.5,
    confidence: float = 0.8,
) -> None:
    pos = engine._tick_positions.get(target_entity_id, {"lat": 29.5, "lon": 47.5})
    sig = SignalReport(
        report_id=f"TEST-CUE-{target_entity_id}",
        source_feed="SAT_IMINT",
        report_type="ENTITY_CUE",
        target_entity_id=target_entity_id,
        latitude=float(pos["lat"]),
        longitude=float(pos["lon"]),
        semi_major_nm=semi_major_nm,
        semi_minor_nm=semi_major_nm * 0.5,
        confidence=confidence,
        emitter_or_target_type="TEST",
    )
    engine._handle_signal(sig)


def allocate_and_finish(
    engine: GulfWarEngine,
    target_entity_id: str,
    role: str,
    priority: int = 1,
) -> str:
    """Run allocation synchronously (no threading.Timer)."""
    before = set(engine._tasks.keys())
    engine._allocate_task(target_entity_id, role, priority)
    new_ids = [t for t in engine._tasks if t not in before]
    if new_ids:
        task_id = new_ids[0]
    else:
        matches = [
            tid
            for tid, t in engine._tasks.items()
            if t.get("target_entity_id") == target_entity_id
            and t.get("lifecycle_state") not in ("EXECUTED", "ABORTED")
        ]
        if not matches:
            raise AssertionError(f"No task created for {target_entity_id}")
        task_id = matches[-1]
    engine._finish_allocate_task(task_id, target_entity_id, role, priority)
    return task_id


def advance_task_sync(engine: GulfWarEngine, task_id: str) -> None:
    engine._advance_task(task_id)
    engine._complete_task(task_id)


def task_by_id(snap_tasks: list[dict], task_id: str) -> dict:
    for t in snap_tasks:
        if t.get("task_id") == task_id:
            return t
    raise KeyError(task_id)


def row_by_target(fkcm_rows: list[dict], target_id: str) -> dict:
    for r in fkcm_rows:
        if r.get("target_id") == target_id:
            return r
    raise KeyError(target_id)
