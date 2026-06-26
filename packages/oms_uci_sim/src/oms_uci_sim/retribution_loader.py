"""Phase 1 — load Retribution-shaped campaign JSON into OMS-UCI-SIM structures."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from oms_uci_sim.models import PlatformKind, PlatformModel


def load_campaign(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _kind_for_unit(unit: dict[str, Any]) -> PlatformKind:
    aircraft = str(unit.get("aircraft", unit.get("type", ""))).upper()
    role = str(unit.get("role", "")).upper()
    if "E-3" in aircraft or role == "AWACS":
        return PlatformKind.AWACS
    if "KC" in aircraft:
        return PlatformKind.TANKER
    if role in ("STRIKE", "SEAD"):
        return PlatformKind.STRIKE
    return PlatformKind.FIGHTER


class RetributionLoader:
    """Parse campaign JSON and expose platform catalog entries."""

    def __init__(self, campaign: dict[str, Any]) -> None:
        self.campaign = campaign
        self.scenario_id = campaign.get("scenarioId", campaign.get("campaignId", "retribution"))
        self._units: dict[str, dict[str, Any]] = {}
        for flight in campaign.get("flights", []):
            uid = flight["id"]
            self._units[uid] = {**flight, "unitKind": "flight"}
        for ground in campaign.get("groundUnits", []):
            uid = ground["id"]
            self._units[uid] = {**ground, "unitKind": "ground"}
        for naval in campaign.get("navalContacts", []):
            uid = naval["id"]
            self._units[uid] = {**naval, "unitKind": "naval"}

    @classmethod
    def from_file(cls, path: str | Path) -> RetributionLoader:
        return cls(load_campaign(path))

    def unit_ids(self) -> list[str]:
        return sorted(self._units)

    def get_unit(self, unit_id: str) -> dict[str, Any] | None:
        return self._units.get(unit_id)

    def platform_models(self) -> list[PlatformModel]:
        models: list[PlatformModel] = []
        for uid, unit in self._units.items():
            if unit.get("unitKind") == "ground":
                continue
            models.append(
                PlatformModel(
                    platform_id=uid,
                    callsign=unit.get("callsign", unit.get("name", uid)),
                    kind=_kind_for_unit(unit),
                    platform_type=unit.get("aircraft", unit.get("type", "")),
                    affiliation=unit.get("affiliation", "UNKNOWN"),
                    route_name=(unit.get("route") or {}).get("name", ""),
                )
            )
        return models

    def correlation_defaults(self) -> dict[str, Any]:
        return dict(self.campaign.get("correlationDefaults") or {})

    def feed_configs(self) -> list[dict[str, Any]]:
        return list(self.campaign.get("feeds") or [])

    def satellite_cues(self) -> list[dict[str, Any]]:
        return list(self.campaign.get("satelliteCues") or [])


def interpolate_waypoints(waypoints: list[dict[str, Any]], sim_minutes: float, leg_minutes: float) -> dict[str, float]:
    if not waypoints:
        return {"lat": 29.5, "lon": 47.5, "alt": 20000, "heading": 90.0, "speed": 400.0}
    idx = int(sim_minutes / max(leg_minutes, 1)) % len(waypoints)
    nxt = (idx + 1) % len(waypoints)
    a, b = waypoints[idx], waypoints[nxt]
    frac = (sim_minutes % max(leg_minutes, 1)) / max(leg_minutes, 1)
    lat = float(a["lat"]) + (float(b["lat"]) - float(a["lat"])) * frac
    lon = float(a["lon"]) + (float(b["lon"]) - float(a["lon"])) * frac
    alt = float(a.get("alt", a.get("altitudeFeet", 20000)))
    speed = float(a.get("speed", a.get("speedKts", 400)))
    heading = math.degrees(math.atan2(float(b["lon"]) - float(a["lon"]), float(b["lat"]) - float(a["lat"]))) % 360
    return {"lat": lat, "lon": lon, "alt": alt, "heading": heading, "speed": speed}
