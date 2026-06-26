"""Ground-truth position provider — internal state never published directly to UCI."""

from __future__ import annotations

import math
from typing import Any

from uci_common.platform_routes import advance_coalition_platform, init_platform_position

from oms_uci_sim.models import GroundTruthState, Position
from oms_uci_sim.retribution_loader import RetributionLoader, interpolate_waypoints


class GroundTruthProvider:
    """Exact platform/unit positions at sim time T from Retribution campaign data."""

    def __init__(self, loader: RetributionLoader) -> None:
        self._loader = loader
        self._positions: dict[str, dict[str, float]] = {}
        self._last_sim_min = -1.0
        for uid in loader.unit_ids():
            unit = loader.get_unit(uid)
            if unit is None:
                continue
            if unit.get("unitKind") == "ground":
                pos = unit.get("position", {})
                self._positions[uid] = {
                    "lat": float(pos.get("lat", 29.0)),
                    "lon": float(pos.get("lon", 48.0)),
                    "alt": float(pos.get("alt", 0)),
                    "heading": 0.0,
                    "speed": 0.0,
                }
            elif unit.get("unitKind") == "naval":
                ip = unit.get("initialPosition", {})
                self._positions[uid] = {
                    "lat": float(ip.get("lat", 29.0)),
                    "lon": float(ip.get("lon", 48.0)),
                    "alt": 0.0,
                    "heading": 0.0,
                    "speed": float(unit.get("movement", {}).get("speedKnots", 12)),
                }
            elif unit.get("route"):
                self._positions[uid] = init_platform_position(unit)
            elif unit.get("waypoints"):
                wp = unit["waypoints"][0]
                self._positions[uid] = {
                    "lat": float(wp["lat"]),
                    "lon": float(wp["lon"]),
                    "alt": float(wp.get("alt", 20000)),
                    "heading": 0.0,
                    "speed": float(wp.get("speed", 400)),
                }
            else:
                self._positions[uid] = {"lat": 29.5, "lon": 47.5, "alt": 20000, "heading": 0.0, "speed": 400.0}

    def advance_to(self, sim_time_min: float) -> None:
        if sim_time_min <= self._last_sim_min:
            return
        dt = sim_time_min - max(self._last_sim_min, 0.0)
        for uid in self._loader.unit_ids():
            unit = self._loader.get_unit(uid)
            if unit is None:
                continue
            pos = self._positions[uid]
            if unit.get("unitKind") == "ground":
                continue
            if unit.get("unitKind") == "naval":
                drift = 0.0003 * math.sin(sim_time_min / 30.0)
                pos["lat"] += drift
                pos["lon"] += drift * 1.1
                continue
            if unit.get("route"):
                advance_coalition_platform(unit, pos, sim_time_min, dt)
            elif unit.get("waypoints"):
                leg = float(unit.get("legMinutes", 20))
                interp = interpolate_waypoints(unit["waypoints"], sim_time_min, leg)
                pos.update(interp)
        self._last_sim_min = sim_time_min

    def position_at(self, unit_id: str, sim_time_min: float) -> GroundTruthState | None:
        self.advance_to(sim_time_min)
        pos = self._positions.get(unit_id)
        if pos is None:
            return None
        return GroundTruthState(
            platform_id=unit_id,
            sim_time_min=sim_time_min,
            position=Position(
                latitude=pos["lat"],
                longitude=pos["lon"],
                altitude_feet=pos.get("alt", 0),
                heading_deg=pos.get("heading", 0),
                ground_speed_kts=pos.get("speed", 0),
            ),
        )

    def all_positions(self, sim_time_min: float) -> dict[str, GroundTruthState]:
        self.advance_to(sim_time_min)
        return {
            uid: GroundTruthState(
                platform_id=uid,
                sim_time_min=sim_time_min,
                position=Position(
                    latitude=p["lat"],
                    longitude=p["lon"],
                    altitude_feet=p.get("alt", 0),
                    heading_deg=p.get("heading", 0),
                    ground_speed_kts=p.get("speed", 0),
                ),
            )
            for uid, p in self._positions.items()
        }

    def positions_dict(self, sim_time_min: float) -> dict[str, dict[str, float]]:
        self.advance_to(sim_time_min)
        return {uid: dict(p) for uid, p in self._positions.items()}
