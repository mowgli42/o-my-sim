"""Scenario motion model for platforms, HVTs, and naval contacts."""

from __future__ import annotations

import math
from typing import Any

from uci_common.platform_routes import advance_coalition_platform, init_platform_position


def init_positions(scenario: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Build position table keyed by platformId, entityId, or contactId."""
    positions: dict[str, dict[str, float]] = {}

    for p in scenario.get("coalitionPlatforms", []):
        pid = p["platformId"]
        positions[pid] = init_platform_position(p)

    for t in scenario.get("threatPlatforms", []):
        pid = t["platformId"]
        ip = t["initialPosition"]
        positions[pid] = {"lat": float(ip["lat"]), "lon": float(ip["lon"]), "alt": float(ip.get("altitudeFeet", 20000))}

    for h in scenario.get("highValueTargets", []):
        eid = h["entityId"]
        ip = h.get("initialPosition", {"lat": 29.5, "lon": 47.5})
        positions[eid] = {"lat": float(ip["lat"]), "lon": float(ip["lon"]), "alt": 0.0}

    for n in scenario.get("navalContacts", []):
        cid = n["contactId"]
        ip = n["initialPosition"]
        positions[cid] = {"lat": float(ip["lat"]), "lon": float(ip["lon"]), "alt": 0.0}

    return positions


def advance_positions(
    scenario: dict[str, Any],
    positions: dict[str, dict[str, float]],
    sim_minutes: float,
    dt_min: float,
) -> None:
    """Advance HVT and platform positions one sim step."""
    for hvt in scenario.get("highValueTargets", []):
        eid = hvt["entityId"]
        if eid not in positions:
            continue
        mov = hvt.get("movement", {})
        if mov.get("pattern") == "road_march":
            spd = mov.get("speedKph", 20) / 60.0 * dt_min / 111.0
            hdg = math.radians(mov.get("headingDeg", 180))
            positions[eid]["lat"] += spd * math.cos(hdg)
            positions[eid]["lon"] += spd * math.sin(hdg) / math.cos(math.radians(positions[eid]["lat"]))
        elif mov.get("pattern") == "relocate_periodic":
            positions[eid]["lon"] += 0.002 * math.sin(sim_minutes / 10.0)

    for p in scenario.get("coalitionPlatforms", []):
        pid = p["platformId"]
        if pid in positions:
            advance_coalition_platform(p, positions[pid], sim_minutes, dt_min)

    for nid, pos in list(positions.items()):
        if nid.startswith("IRQ-"):
            pos["lon"] += 0.001 * math.sin(sim_minutes / 5.0 + hash(nid) % 7)
