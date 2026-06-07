"""Procedural bulk tracks and targets for a dense Monday demo battlespace."""

from __future__ import annotations

import hashlib
import math
from typing import Any

from uci_common.geo import placement_bbox


def _rng(seed: str) -> float:
    h = hashlib.md5(seed.encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def _pos_in_bbox(bbox: dict[str, float], seed: str) -> tuple[float, float]:
    south, north = float(bbox["south"]), float(bbox["north"])
    west, east = float(bbox["west"]), float(bbox["east"])
    lat = south + _rng(seed + "lat") * (north - south)
    lon = west + _rng(seed + "lon") * (east - west)
    return lat, lon


def build_bulk_catalog(scenario: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Generate synthetic air, AIS, MTI, and HVT catalogs when demoScale.enabled."""
    scale = scenario.get("demoScale") or {}
    if not scale.get("enabled"):
        return {"air": [], "ais": [], "mti": [], "hvts": []}

    bbox = scenario.get("bbox", {})
    land_bbox = placement_bbox(scenario, "land")
    water_bbox = placement_bbox(scenario, "water")
    air_n = int(scale.get("airTracks", 220))
    ais_n = int(scale.get("aisContacts", 120))
    mti_n = int(scale.get("mtiContacts", 100))
    hvt_n = int(scale.get("priorityTargets", 100))

    air_types_opfor = ["MiG-29", "MiG-23", "Su-24", "Mirage F1", "MiG-25"]
    air_types_coal = ["F-15C", "F-16C", "F/A-18C", "A-10", "E-3", "KC-135"]
    ground_types = ["SCUD_LAUNCHER", "SAM_SITE", "ARMOR_COLUMN", "ARTILLERY", "RADAR"]
    ship_types = ["FAST_ATTACK_CRAFT", "PATROL_CRAFT", "LANDING_SHIP", "MINE_LAYER"]

    air: list[dict[str, Any]] = []
    for i in range(air_n):
        opfor = i % 3 != 0  # ~2/3 OPFOR bandits for threat density
        lat, lon = _pos_in_bbox(bbox, f"air-{i}")
        pid = f"{'IRQ' if opfor else 'COAL'}-AIR-{i:03d}"
        air.append(
            {
                "platform_id": pid,
                "lat": lat,
                "lon": lon,
                "alt": 8000 + int(_rng(f"alt-{i}") * 22000),
                "affiliation": "OPFOR" if opfor else "COALITION",
                "platform_type": (air_types_opfor if opfor else air_types_coal)[i % 5],
                "heading_deg": int(_rng(f"hdg-{i}") * 360),
                "speed_kts": 280 + int(_rng(f"spd-{i}") * 200),
            }
        )

    ais: list[dict[str, Any]] = []
    for i in range(ais_n):
        opfor = i % 4 != 0
        lat, lon = _pos_in_bbox(water_bbox, f"ais-{i}")
        cid = f"{'IRQ' if opfor else 'COAL'}-AIS-{i:03d}"
        ais.append(
            {
                "contact_id": cid,
                "lat": lat,
                "lon": lon,
                "affiliation": "OPFOR" if opfor else "COALITION",
                "type": ship_types[i % len(ship_types)],
                "name": f"Contact {cid}",
                "mmsi": f"463{i:06d}" if opfor else f"366{i:06d}",
                "speed_kts": 8 + int(_rng(f"ais-spd-{i}") * 22),
            }
        )

    mti: list[dict[str, Any]] = []
    for i in range(mti_n):
        lat, lon = _pos_in_bbox(land_bbox, f"mti-{i}")
        eid = f"HVT-BULK-{i:03d}"
        mti.append(
            {
                "entity_id": eid,
                "lat": lat,
                "lon": lon,
                "type": ground_types[i % len(ground_types)],
                "name": f"Ground contact {i + 1}",
                "priority": 1 + (i % 5),
            }
        )

    hvts: list[dict[str, Any]] = []
    for i in range(hvt_n):
        lat, lon = _pos_in_bbox(land_bbox, f"hvt-{i}")
        eid = f"HVT-BULK-{i:03d}"
        hvts.append(
            {
                "entityId": eid,
                "name": f"Priority target {i + 1}",
                "type": ground_types[i % len(ground_types)],
                "priority": 1 + (i % 5),
                "affiliation": "OPFOR",
                "initialPosition": {"lat": lat, "lon": lon},
                "movement": {"pattern": "fixed"},
                "killChain": {"driver": i < 40, "preferredRoles": ["STRIKE", "SEAD", "CAS"]},
            }
        )

    return {"air": air, "ais": ais, "mti": mti, "hvts": hvts}


def apply_bulk_to_scenario(scenario: dict[str, Any], catalog: dict[str, list[dict[str, Any]]]) -> None:
    """Merge bulk HVTs into scenario lookup tables (first N drivers only)."""
    if not catalog.get("hvts"):
        return
    existing = {h["entityId"] for h in scenario.get("highValueTargets", [])}
    for h in catalog["hvts"]:
        if h["entityId"] not in existing:
            scenario.setdefault("highValueTargets", []).append(h)
