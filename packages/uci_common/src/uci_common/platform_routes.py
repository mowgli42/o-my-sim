"""Coalition OMS platform route patterns for scenario motion."""

from __future__ import annotations

import math
from typing import Any

NM_TO_DEG_LAT = 1.0 / 60.0


def _route_spec(platform: dict[str, Any]) -> dict[str, Any]:
    if platform.get("route"):
        return dict(platform["route"])
    if "orbit" in platform:
        o = platform["orbit"]
        return {
            "pattern": "orbit",
            "name": "ORBIT",
            "centerLat": o.get("lat"),
            "centerLon": o.get("lon"),
            "radiusNm": o.get("radiusNm", 60),
            "altitudeFeet": o.get("altitudeFeet", 30000),
            "speedKts": 400,
        }
    ip = platform.get("initialPosition", {})
    return {
        "pattern": "station",
        "name": "STATION",
        "centerLat": ip.get("lat", 27.0),
        "centerLon": ip.get("lon", 49.0),
        "altitudeFeet": ip.get("altitudeFeet", 15000),
    }


def init_platform_position(platform: dict[str, Any]) -> dict[str, float]:
    route = _route_spec(platform)
    pattern = route.get("pattern", "station")
    alt = float(route.get("altitudeFeet", platform.get("initialPosition", {}).get("altitudeFeet", 15000)))
    if pattern == "transit" and route.get("waypoints"):
        wp = route["waypoints"][0]
        return {"lat": float(wp["lat"]), "lon": float(wp["lon"]), "alt": alt, "heading": 0.0}
    clat = float(route.get("centerLat", 29.5))
    clon = float(route.get("centerLon", 47.5))
    return {"lat": clat, "lon": clon, "alt": alt, "heading": 0.0}


def advance_coalition_platform(
    platform: dict[str, Any],
    pos: dict[str, float],
    sim_minutes: float,
    dt_min: float,
) -> None:
    """Advance one coalition platform position along its route."""
    route = _route_spec(platform)
    pattern = route.get("pattern", "station")
    alt = float(route.get("altitudeFeet", pos.get("alt", 15000)))
    pos["alt"] = alt

    clat = float(route.get("centerLat", pos["lat"]))
    clon = float(route.get("centerLon", pos["lon"]))
    radius_nm = float(route.get("radiusNm", 40))
    speed_kts = float(route.get("speedKts", 420))
    # Angular rate: knots ≈ nm/hr → radians per minute
    omega = (speed_kts / max(radius_nm, 5.0)) / 60.0 * dt_min
    phase0 = (hash(platform.get("platformId", "")) % 360) * math.pi / 180.0
    t = sim_minutes * math.pi / 180.0 + phase0

    if pattern == "orbit":
        ang = t * 3.0
        pos["lat"] = clat + radius_nm * NM_TO_DEG_LAT * math.cos(ang)
        pos["lon"] = clon + radius_nm * NM_TO_DEG_LAT * math.sin(ang) / max(math.cos(math.radians(clat)), 0.2)
        pos["heading"] = math.degrees(ang + math.pi / 2) % 360
    elif pattern == "racetrack":
        ang = t * 2.2
        pos["lat"] = clat + radius_nm * 0.6 * NM_TO_DEG_LAT * math.sin(ang)
        pos["lon"] = clon + radius_nm * NM_TO_DEG_LAT * math.cos(ang) / max(math.cos(math.radians(clat)), 0.2)
        pos["heading"] = math.degrees(ang) % 360
    elif pattern == "cap_station":
        ang = t * 4.0
        r = radius_nm * 0.35 * NM_TO_DEG_LAT
        pos["lat"] = clat + r * math.sin(ang)
        pos["lon"] = clon + r * math.sin(ang * 2.0) / max(math.cos(math.radians(clat)), 0.2)
        pos["heading"] = math.degrees(ang) % 360
    elif pattern == "transit":
        wps = route.get("waypoints") or [{"lat": clat, "lon": clon}]
        leg_min = float(route.get("legMinutes", 25))
        t = max(0.0, float(sim_minutes) - float(route.get("startSimMinutes", 0)))
        loop = bool(route.get("loop", True))
        if loop:
            idx = int(t / leg_min) % len(wps)
            nxt = (idx + 1) % len(wps)
            frac = (t % leg_min) / max(leg_min, 1)
        else:
            max_leg = max(len(wps) - 1, 1)
            raw_idx = int(t / max(leg_min, 1))
            if raw_idx >= max_leg:
                idx = len(wps) - 1
                nxt = idx
                frac = 1.0
            else:
                idx = raw_idx
                nxt = idx + 1
                frac = (t % max(leg_min, 1)) / max(leg_min, 1)
        a, b = wps[idx], wps[nxt]
        pos["lat"] = float(a["lat"]) + (float(b["lat"]) - float(a["lat"])) * frac
        pos["lon"] = float(a["lon"]) + (float(b["lon"]) - float(a["lon"])) * frac
        if "altitudeFeet" in b or "altitudeFeet" in a:
            pos["alt"] = float(a.get("altitudeFeet", pos.get("alt", alt))) + (
                float(b.get("altitudeFeet", a.get("altitudeFeet", alt)))
                - float(a.get("altitudeFeet", pos.get("alt", alt)))
            ) * frac
        pos["heading"] = math.degrees(
            math.atan2(float(b["lon"]) - float(a["lon"]), float(b["lat"]) - float(a["lat"]))
        ) % 360
    else:
        drift = 0.0008 * math.sin(sim_minutes / 6.0 + phase0)
        pos["lat"] = clat + drift
        pos["lon"] = clon + drift * 1.2
