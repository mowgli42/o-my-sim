"""Link fused entities to OMS platform telemetry for battlespace display."""

from __future__ import annotations

from typing import Any

from uci_common.geo import haversine_nm
from uci_common.gw_messages import CorrelatedEntity, PlatformStatusReport, RawTrackUpdate


def link_entities_to_platforms(
    entities: dict[str, CorrelatedEntity] | list[dict[str, Any]],
    platforms: dict[str, PlatformStatusReport] | list[dict[str, Any]],
    *,
    position_gate_nm: float = 4.0,
    track_by_id: dict[str, RawTrackUpdate | dict[str, Any]] | None = None,
) -> dict[str, str]:
    """Return entity_id → platform_id for coalition entities near OMS platforms."""
    track_by_id = track_by_id or {}
    ent_items: list[tuple[str, Any]] = []
    if isinstance(entities, dict):
        for eid, ent in entities.items():
            ent_items.append((eid, ent))
    else:
        for ent in entities:
            ent_items.append((ent["entity_id"], ent))

    plat_items: list[tuple[str, float, float, str]] = []
    if isinstance(platforms, dict):
        for pid, ps in platforms.items():
            plat_items.append((pid, ps.latitude, ps.longitude, ps.callsign))
    else:
        for p in platforms:
            plat_items.append((p["platform_id"], float(p["latitude"]), float(p["longitude"]), p.get("callsign", "")))

    links: dict[str, str] = {}
    for eid, ent in ent_items:
        affiliation = ent.affiliation if isinstance(ent, CorrelatedEntity) else ent.get("affiliation", "")
        if affiliation != "COALITION":
            continue
        lat = ent.latitude if isinstance(ent, CorrelatedEntity) else float(ent.get("latitude", 0))
        lon = ent.longitude if isinstance(ent, CorrelatedEntity) else float(ent.get("longitude", 0))
        contributor_ids = (
            ent.contributor_track_ids
            if isinstance(ent, CorrelatedEntity)
            else list(ent.get("contributor_track_ids") or [])
        )
        entity_callsign = ""
        for tid in contributor_ids:
            tr = track_by_id.get(tid)
            if tr is None:
                continue
            cs = tr.callsign if isinstance(tr, RawTrackUpdate) else tr.get("callsign", "")
            if cs:
                entity_callsign = str(cs)
                break

        best_pid: str | None = None
        best_dist = position_gate_nm
        for pid, plat_lat, plat_lon, plat_cs in plat_items:
            if entity_callsign and plat_cs and entity_callsign.upper() == plat_cs.upper():
                links[eid] = pid
                best_pid = None
                break
            d = haversine_nm(lat, lon, plat_lat, plat_lon)
            if d < best_dist:
                best_dist = d
                best_pid = pid
        if best_pid and eid not in links:
            links[eid] = best_pid
    return links


def build_platform_context(
    links: dict[str, str],
    platforms: dict[str, PlatformStatusReport] | list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build review rows tying fused entities to OMS platform telemetry."""
    plat_by_id: dict[str, Any] = {}
    if isinstance(platforms, dict):
        for pid, ps in platforms.items():
            plat_by_id[pid] = ps
    else:
        for p in platforms:
            plat_by_id[p["platform_id"]] = p

    rows: list[dict[str, Any]] = []
    for eid, pid in sorted(links.items()):
        ps = plat_by_id.get(pid)
        if ps is None:
            rows.append({"entity_id": eid, "platform_id": pid, "callsign": pid, "readiness": "—"})
            continue
        if isinstance(ps, PlatformStatusReport):
            rows.append(
                {
                    "entity_id": eid,
                    "platform_id": pid,
                    "callsign": ps.callsign,
                    "platform_type": ps.platform_type,
                    "readiness": ps.readiness,
                    "active_task_id": ps.active_task_id,
                    "fuel_percent": ps.fuel_percent,
                    "weapons_remaining": ps.weapons_remaining,
                    "subsystems": dict(ps.subsystems),
                }
            )
        else:
            rows.append(
                {
                    "entity_id": eid,
                    "platform_id": pid,
                    "callsign": ps.get("callsign", pid),
                    "platform_type": ps.get("platform_type", ""),
                    "readiness": ps.get("readiness", "—"),
                    "active_task_id": ps.get("active_task_id", ""),
                    "fuel_percent": ps.get("fuel_percent"),
                    "weapons_remaining": ps.get("weapons_remaining"),
                    "subsystems": dict(ps.get("subsystems") or {}),
                }
            )
    return rows
