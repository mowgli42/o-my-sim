from __future__ import annotations

import math


def haversine_nm(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in nautical miles."""
    r_nm = 3440.065
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * r_nm * math.asin(min(1.0, math.sqrt(a)))


def point_in_ellipse_nm(
    lat: float,
    lon: float,
    center_lat: float,
    center_lon: float,
    semi_major_nm: float,
    semi_minor_nm: float,
    orientation_deg: float = 0.0,
) -> bool:
    """Approximate ellipse membership using local nm scaling."""
    dy_nm = (lat - center_lat) * 60.0
    dx_nm = (lon - center_lon) * 60.0 * math.cos(math.radians(center_lat))
    if orientation_deg:
        th = math.radians(orientation_deg)
        x = dx_nm * math.cos(th) + dy_nm * math.sin(th)
        y = -dx_nm * math.sin(th) + dy_nm * math.cos(th)
        dx_nm, dy_nm = x, y
    if semi_major_nm <= 0 or semi_minor_nm <= 0:
        return haversine_nm(lat, lon, center_lat, center_lon) <= semi_major_nm
    return (dx_nm / semi_major_nm) ** 2 + (dy_nm / semi_minor_nm) ** 2 <= 1.0


def point_in_bbox(lat: float, lon: float, bbox: dict[str, float]) -> bool:
    """True if lat/lon lies inside south/north/west/east bbox."""
    return (
        float(bbox["south"]) <= lat <= float(bbox["north"])
        and float(bbox["west"]) <= lon <= float(bbox["east"])
    )


def placement_bbox(scenario: dict, kind: str) -> dict[str, float]:
    """Resolve land, water, maritime, or main bbox for entity placement."""
    if kind == "water":
        return scenario.get("waterBbox") or scenario.get("maritimeBbox") or scenario.get("bbox", {})
    if kind == "land":
        return scenario.get("landBbox") or scenario.get("bbox", {})
    if kind == "maritime":
        return scenario.get("maritimeBbox") or scenario.get("waterBbox") or scenario.get("bbox", {})
    return scenario.get("bbox", {})
