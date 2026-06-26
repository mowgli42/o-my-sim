"""Associate fused entities with OMS platform status (coalition blue-force correlation)."""

from __future__ import annotations

from uci_common.geo import haversine_nm
from uci_common.gw_messages import CorrelatedEntity, PlatformStatusReport

from oms_uci_sim.platform_registry import PlatformRegistry


def link_entities_to_platforms(
    entities: dict[str, CorrelatedEntity],
    registry: PlatformRegistry,
    *,
    position_gate_nm: float = 4.0,
    track_by_id: dict[str, object] | None = None,
) -> dict[str, str]:
    """Return entity_id → platform_id for coalition tracks near OMS platform positions."""
    track_by_id = track_by_id or {}
    links: dict[str, str] = {}
    for eid, ent in entities.items():
        if ent.affiliation != "COALITION":
            continue
        entity_callsign = ""
        for tid in ent.contributor_track_ids:
            tr = track_by_id.get(tid)
            if tr is not None and getattr(tr, "callsign", ""):
                entity_callsign = str(getattr(tr, "callsign"))
                break
        best_pid: str | None = None
        best_dist = position_gate_nm
        for pid in registry.all_platform_ids():
            pos = registry.get_position(pid)
            if pos is None:
                continue
            model = registry.get_model(pid)
            if model and entity_callsign and entity_callsign.upper() == model.callsign.upper():
                links[eid] = pid
                best_pid = None
                break
            d = haversine_nm(ent.latitude, ent.longitude, pos.latitude, pos.longitude)
            if d < best_dist:
                best_dist = d
                best_pid = pid
        if best_pid and eid not in links:
            links[eid] = best_pid
    return links


def enrich_platform_context(
    links: dict[str, str],
    registry: PlatformRegistry,
) -> list[dict[str, object]]:
    """Build review rows tying fused entities to OMS platform telemetry."""
    rows: list[dict[str, object]] = []
    for eid, pid in sorted(links.items()):
        status = registry.get_status(pid)
        model = registry.get_model(pid)
        rows.append(
            {
                "entity_id": eid,
                "platform_id": pid,
                "callsign": (status.callsign if status else (model.callsign if model else pid)),
                "platform_type": (status.platform_type if status else (model.platform_type if model else "")),
                "readiness": status.readiness if status else "—",
                "active_task_id": status.active_task_id if status else "",
                "subsystems": dict(status.subsystems) if status else {},
            }
        )
    return rows


def platform_status_from_fixture(entry: dict[str, object], sim_time_min: float = 0.0) -> PlatformStatusReport:
    """Build a PlatformStatusReport from coalition fleet fixture + sim time."""
    from uci_common.gulfwar_sim.feeds import platform_status

    meta = platform_status(dict(entry), {}, sim_time_min)
    return PlatformStatusReport(**meta)
