"""OMS platform registry — load coalition fleet fixtures and resolve positions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from uci_common.gw_messages import PlatformStatusReport

from oms_uci_sim.models import PlatformKind, PlatformModel, Position


def _route_anchor(platform: dict[str, Any]) -> Position:
    """Approximate platform position from route metadata (demo / Phase 1)."""
    route = platform.get("route") or {}
    pattern = route.get("pattern", "station")
    if pattern == "cap_station":
        return Position(
            latitude=float(route.get("centerLat", 28.0)),
            longitude=float(route.get("centerLon", 48.0)),
            altitude_feet=float(route.get("altitudeFeet", 25000)),
            ground_speed_kts=float(route.get("speedKts", 400)),
        )
    waypoints = route.get("waypoints") or []
    if waypoints:
        wp = waypoints[0]
        return Position(
            latitude=float(wp.get("lat", 28.0)),
            longitude=float(wp.get("lon", 48.0)),
            altitude_feet=float(route.get("altitudeFeet", 20000)),
            ground_speed_kts=float(route.get("speedKts", 400)),
        )
    return Position(
        latitude=float(route.get("centerLat", 28.0)),
        longitude=float(route.get("centerLon", 48.0)),
        altitude_feet=float(route.get("altitudeFeet", 25000)),
    )


def platform_model_from_fixture(entry: dict[str, Any]) -> PlatformModel:
    kind_map = {
        "CAP": PlatformKind.FIGHTER,
        "STRIKE": PlatformKind.STRIKE,
        "SEAD": PlatformKind.STRIKE,
        "AWACS": PlatformKind.AWACS,
        "TANKER": PlatformKind.TANKER,
    }
    role = str(entry.get("role", "")).upper()
    ptype = str(entry.get("type", "")).upper()
    if "E-3" in ptype or "AWACS" in ptype:
        kind = PlatformKind.AWACS
    elif "KC" in ptype:
        kind = PlatformKind.TANKER
    else:
        kind = kind_map.get(role, PlatformKind.FIGHTER)
    route = entry.get("route") or {}
    return PlatformModel(
        platform_id=entry["platformId"],
        callsign=entry.get("callsign", entry["platformId"]),
        kind=kind,
        platform_type=entry.get("type", ""),
        affiliation="COALITION",
        capabilities=list(entry.get("capabilities") or []),
        route_name=route.get("name", ""),
    )


class PlatformRegistry:
    """In-memory OMS platform catalog with approximate positions for fusion linking."""

    def __init__(self, platforms: list[dict[str, Any]] | None = None) -> None:
        self._fixtures: dict[str, dict[str, Any]] = {}
        self._models: dict[str, PlatformModel] = {}
        self._positions: dict[str, Position] = {}
        self._status: dict[str, PlatformStatusReport] = {}
        for entry in platforms or []:
            self.register_fixture(entry)

    @classmethod
    def from_json_file(cls, path: str | Path) -> PlatformRegistry:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            entries = data.get("platforms", [])
        else:
            entries = data
        return cls(entries)

    def register_fixture(self, entry: dict[str, Any]) -> None:
        pid = entry["platformId"]
        self._fixtures[pid] = entry
        self._models[pid] = platform_model_from_fixture(entry)
        self._positions[pid] = _route_anchor(entry)

    def register_status(self, status: PlatformStatusReport) -> None:
        self._status[status.platform_id] = status
        self._positions[status.platform_id] = Position(
            latitude=status.latitude,
            longitude=status.longitude,
        )

    def get_model(self, platform_id: str) -> PlatformModel | None:
        return self._models.get(platform_id)

    def get_position(self, platform_id: str) -> Position | None:
        if platform_id in self._status:
            s = self._status[platform_id]
            return Position(latitude=s.latitude, longitude=s.longitude)
        return self._positions.get(platform_id)

    def get_status(self, platform_id: str) -> PlatformStatusReport | None:
        return self._status.get(platform_id)

    def all_platform_ids(self) -> list[str]:
        return sorted(set(self._fixtures) | set(self._status))

    def all_status_reports(self) -> list[PlatformStatusReport]:
        return list(self._status.values())
