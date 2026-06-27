"""Time-sensitive target (TST) policy and target-type → role/weapon requirements."""

from __future__ import annotations

from typing import Any

TARGET_TYPE_POLICY: dict[str, dict[str, Any]] = {
    "SCUD_LAUNCHER": {
        "roles": ["STRIKE", "ISR"],
        "capabilities": {"STRIKE", "DEEP_STRIKE"},
        "weapon_subsystem": "weapons",
        "min_weapons": 1,
        "default_tst_window_min": 12,
    },
    "SAM_SITE": {
        "roles": ["SEAD", "STRIKE"],
        "capabilities": {"SEAD"},
        "weapon_subsystem": "harm",
        "min_weapons": 1,
    },
    "ARMOR_COLUMN": {
        "roles": ["CAS"],
        "capabilities": {"CAS", "ARMOR_KILL"},
        "weapon_subsystem": "weapons",
        "min_weapons": 2,
    },
    "AIR_THREAT": {
        "roles": ["CAP"],
        "capabilities": {"CAP", "AIR_SUPERIORITY"},
        "weapon_subsystem": "weapons",
        "min_weapons": 2,
    },
    "FAST_ATTACK_CRAFT": {
        "roles": ["MARITIME_STRIKE"],
        "capabilities": {"MARITIME_STRIKE", "STRIKE"},
        "weapon_subsystem": "weapons",
        "min_weapons": 2,
    },
}

ROLE_WEAPON_SUBSYSTEM: dict[str, str] = {
    "SEAD": "harm",
    "STRIKE": "weapons",
    "CAS": "weapons",
    "MARITIME_STRIKE": "weapons",
    "CAP": "weapons",
    "DEEP_STRIKE": "weapons",
}


def seed_entity_meta_from_hvts(hvts: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Bootstrap allocator/engine entity_meta from scenario highValueTargets."""
    meta: dict[str, dict[str, Any]] = {}
    for hvt in hvts:
        eid = hvt["entityId"]
        ip = hvt.get("initialPosition") or {}
        entry: dict[str, Any] = {
            "target_type": hvt.get("type", "UNKNOWN"),
            "priority": int(hvt.get("priority", 5)),
            "lat": ip.get("lat"),
            "lon": ip.get("lon"),
            "initialPosition": ip,
            "preferred_roles": list((hvt.get("killChain") or {}).get("preferredRoles") or []),
        }
        ts = hvt.get("timeSensitive")
        if ts:
            entry["tst_config"] = dict(ts)
        meta[eid] = entry
    return meta


def policy_for_target_type(target_type: str) -> dict[str, Any]:
    return dict(TARGET_TYPE_POLICY.get(target_type, {}))


def resolve_role_for_target(
    *,
    requested_role: str,
    hvt: dict[str, Any] | None,
    entity_meta: dict[str, Any] | None = None,
) -> str:
    """Pick task role from request, HVT preferred roles, or target-type policy."""
    if requested_role and requested_role not in ("", "AUTO"):
        return requested_role
    meta = entity_meta or {}
    preferred = meta.get("preferred_roles") or []
    if hvt:
        preferred = preferred or list((hvt.get("killChain") or {}).get("preferredRoles") or [])
    if preferred:
        return str(preferred[0])
    target_type = meta.get("target_type") or (hvt.get("type") if hvt else "")
    policy = policy_for_target_type(str(target_type))
    roles = policy.get("roles") or []
    return str(roles[0]) if roles else "STRIKE"


def required_capabilities_for_role(role: str, target_type: str = "") -> set[str]:
    policy = policy_for_target_type(target_type)
    if policy.get("capabilities"):
        caps = set(policy["capabilities"])
        if role in caps:
            return caps
    from uci_common.task_allocator import ROLE_CAPABILITIES

    return ROLE_CAPABILITIES.get(role, {role})


def required_weapon_subsystem(role: str, target_type: str = "") -> str | None:
    policy = policy_for_target_type(target_type)
    if policy.get("weapon_subsystem"):
        return str(policy["weapon_subsystem"])
    return ROLE_WEAPON_SUBSYSTEM.get(role)


def min_weapons_for_role(role: str, target_type: str = "") -> int:
    policy = policy_for_target_type(target_type)
    return int(policy.get("min_weapons", 1 if role in ("STRIKE", "SEAD", "CAS", "MARITIME_STRIKE") else 0))


def promote_tst(
    entity_meta: dict[str, dict[str, Any]],
    entity_id: str,
    *,
    sim_minutes: float,
    window_minutes: float | None = None,
    trigger: str = "",
    hvt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Mark entity as time-sensitive with expiry."""
    meta = entity_meta.setdefault(entity_id, {})
    target_type = meta.get("target_type") or (hvt.get("type") if hvt else "")
    policy = policy_for_target_type(str(target_type))
    tst_cfg = meta.get("tst_config") or (hvt.get("timeSensitive") if hvt else {}) or {}
    window = window_minutes
    if window is None:
        window = float(tst_cfg.get("windowMinutes", policy.get("default_tst_window_min", 10)))
    expires = sim_minutes + window
    meta.update(
        {
            "time_sensitive": True,
            "tst_trigger": trigger,
            "tst_promoted_at_sim": sim_minutes,
            "tst_expires_at_sim": expires,
            "tst_window_minutes": window,
            "last_updated_sim": sim_minutes,
        }
    )
    return meta


def tst_state(entity_meta: dict[str, Any] | None, sim_minutes: float) -> dict[str, Any]:
    """Derived TST fields for UI and allocation."""
    meta = entity_meta or {}
    if not meta.get("time_sensitive"):
        return {"is_time_sensitive": False, "minutes_remaining": None, "expired": False}
    expires = float(meta.get("tst_expires_at_sim", 0))
    remaining = max(0.0, expires - sim_minutes)
    return {
        "is_time_sensitive": True,
        "minutes_remaining": round(remaining, 1),
        "expired": remaining <= 0,
        "tst_expires_at_sim": expires,
        "tst_trigger": meta.get("tst_trigger", ""),
    }


def tst_priority_boost(entity_meta: dict[str, Any] | None, sim_minutes: float) -> float:
    """Negative cost offset — larger when window is tighter."""
    state = tst_state(entity_meta, sim_minutes)
    if not state["is_time_sensitive"]:
        return 0.0
    if state["expired"]:
        return -80.0
    remaining = float(state["minutes_remaining"] or 0)
    if remaining <= 3:
        return -120.0
    if remaining <= 8:
        return -60.0
    return -30.0


def enrich_task_tst_fields(
    task: dict[str, Any],
    *,
    entity_meta: dict[str, Any] | None,
    sim_minutes: float,
    hvt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Attach TST and target-type fields to a task dict for display."""
    meta = entity_meta or {}
    target_type = meta.get("target_type") or (hvt.get("type") if hvt else "")
    role = task.get("role", "")
    tst = tst_state(meta, sim_minutes)
    task = dict(task)
    task["target_type"] = target_type
    task["is_time_sensitive"] = tst["is_time_sensitive"] or int(task.get("priority", 5)) <= 1
    task["tst_minutes_remaining"] = tst["minutes_remaining"]
    task["tst_expires_at_sim"] = tst.get("tst_expires_at_sim")
    task["tst_expired"] = tst.get("expired", False)
    task["required_weapon"] = required_weapon_subsystem(role, str(target_type))
    task["required_capabilities"] = sorted(required_capabilities_for_role(role, str(target_type)))
    return task
