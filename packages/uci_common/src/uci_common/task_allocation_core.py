"""Shared platform selection for task allocation (capabilities, weapons, TST)."""

from __future__ import annotations

from typing import Any

from uci_common.commlink_mapping import CommlinkPlatformMapping, platform_has_usable_comms
from uci_common.geo import haversine_nm
from uci_common.gw_messages import PlatformStatusReport
from uci_common.task_readiness import STRIKE_ROLES, assess_platform_comm_for_role
from uci_common.tst_policy import (
    min_weapons_for_role,
    required_capabilities_for_role,
    required_weapon_subsystem,
    tst_priority_boost,
)


def preferred_role_bonus(platform_caps: set[str], preferred_roles: list[str], role: str) -> float:
    """Tie-breaker when HVT lists preferred roles."""
    if not preferred_roles:
        return 0.0
    if role in preferred_roles:
        return -15.0
    if preferred_roles and role not in preferred_roles:
        return 20.0
    return 0.0


def platform_weapon_eligible(
    ps: PlatformStatusReport,
    role: str,
    target_type: str,
) -> tuple[bool, str]:
    """Check weapons_remaining and subsystem readiness for strike roles."""
    if role not in STRIKE_ROLES and role not in ("CAP", "MARITIME_STRIKE"):
        return True, ""
    min_wpn = min_weapons_for_role(role, target_type)
    if min_wpn and ps.weapons_remaining < min_wpn:
        return False, "weapons_depleted"
    sub_key = required_weapon_subsystem(role, target_type)
    if sub_key:
        status = (ps.subsystems or {}).get(sub_key, "")
        if status in ("EMPTY", "OFF", "N/A", "UNAVAILABLE"):
            return False, f"{sub_key}_not_ready"
    weapons_sub = (ps.subsystems or {}).get("weapons", "")
    if weapons_sub == "EMPTY" and role in STRIKE_ROLES:
        return False, "weapons_empty"
    return True, ""


def select_best_platform(
    *,
    scenario: dict[str, Any],
    platforms: dict[str, PlatformStatusReport],
    target_position: dict[str, float],
    role: str,
    target_type: str,
    entity_meta: dict[str, Any] | None,
    sim_minutes: float,
    task_defaults: dict[str, Any],
    comm_mapping: CommlinkPlatformMapping | None = None,
) -> tuple[str | None, float, int, list[str]]:
    """
    Return (platform_id, cost, comm_capable_count, ineligible_reasons_aggregate).

    Picks lowest cost coalition platform meeting capability, weapon, comm, and range gates.
    """
    comm_mapping = comm_mapping or CommlinkPlatformMapping.load()
    caps_needed = required_capabilities_for_role(role, target_type)
    preferred_roles = list((entity_meta or {}).get("preferred_roles") or [])
    weights = task_defaults.get("weights", {})
    max_dist = float(task_defaults.get("maxAssignDistanceNm", 250))
    tst_boost = tst_priority_boost(entity_meta, sim_minutes)

    best_pid: str | None = None
    best_cost = 1e9
    comm_capable = 0
    reject_reasons: list[str] = []

    for pid, ps in platforms.items():
        plat = next((x for x in scenario.get("coalitionPlatforms", []) if x["platformId"] == pid), None)
        if not plat:
            continue
        if role in comm_mapping.strike_roles_require_comms or role in STRIKE_ROLES:
            if ps.subsystems and not platform_has_usable_comms(ps.subsystems, comm_mapping):
                reject_reasons.append("comm_unavailable")
                continue
            if assess_platform_comm_for_role(ps, role, mapping=comm_mapping):
                reject_reasons.append("comm_blocked")
                continue
            comm_capable += 1

        wpn_ok, wpn_reason = platform_weapon_eligible(ps, role, target_type)
        if not wpn_ok:
            reject_reasons.append(wpn_reason)
            continue

        plat_caps = set(plat.get("capabilities", []))
        gap = 0.0 if caps_needed & plat_caps else 50.0
        d = haversine_nm(ps.latitude, ps.longitude, float(target_position["lat"]), float(target_position["lon"]))
        if d > max_dist:
            reject_reasons.append("out_of_range")
            continue

        cost = (
            weights.get("distance", 1.0) * d
            + weights.get("capabilityGap", 50.0) * gap
            + weights.get("fuelPenalty", 20.0) * (1 - ps.fuel_percent / 100.0)
            + weights.get("busyPenalty", 15.0) * ps.active_task_count
            + weights.get("weaponsPenalty", 25.0) * max(0, min_weapons_for_role(role, target_type) - ps.weapons_remaining)
            + preferred_role_bonus(plat_caps, preferred_roles, role)
            + tst_boost
        )
        if cost < best_cost:
            best_cost = cost
            best_pid = pid

    return best_pid, best_cost if best_pid else 1e9, comm_capable, reject_reasons
