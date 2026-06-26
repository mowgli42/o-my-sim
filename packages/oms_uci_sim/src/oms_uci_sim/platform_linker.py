"""Associate fused entities with OMS platform status (coalition blue-force correlation)."""

from __future__ import annotations

from uci_common.gw_messages import PlatformStatusReport
from uci_common.platform_fusion import build_platform_context, link_entities_to_platforms

from oms_uci_sim.platform_registry import PlatformRegistry


def link_entities_to_oms_platforms(
    entities,
    registry: PlatformRegistry,
    *,
    position_gate_nm: float = 4.0,
    track_by_id=None,
) -> dict[str, str]:
    """Thin wrapper: registry → platform_fusion linker."""
    platforms: dict[str, PlatformStatusReport] = {}
    for pid in registry.all_platform_ids():
        status = registry.get_status(pid)
        if status:
            platforms[pid] = status
            continue
        pos = registry.get_position(pid)
        model = registry.get_model(pid)
        if pos and model:
            platforms[pid] = PlatformStatusReport(
                platform_id=pid,
                callsign=model.callsign,
                platform_type=model.platform_type,
                latitude=pos.latitude,
                longitude=pos.longitude,
                fuel_percent=70.0,
                weapons_remaining=0,
            )
    return link_entities_to_platforms(
        entities,
        platforms,
        position_gate_nm=position_gate_nm,
        track_by_id=track_by_id,
    )


def enrich_platform_context(links: dict[str, str], registry: PlatformRegistry) -> list[dict[str, object]]:
    platforms: dict[str, PlatformStatusReport] = {}
    for pid in registry.all_platform_ids():
        status = registry.get_status(pid)
        if status:
            platforms[pid] = status
    return build_platform_context(links, platforms)


def platform_status_from_fixture(entry: dict[str, object], sim_time_min: float = 0.0) -> PlatformStatusReport:
    """Build a PlatformStatusReport from coalition fleet fixture + sim time."""
    from uci_common.gulfwar_sim.feeds import platform_status

    meta = platform_status(dict(entry), {}, sim_time_min)
    return PlatformStatusReport(**meta)
