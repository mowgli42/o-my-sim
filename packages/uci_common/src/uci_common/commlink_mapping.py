"""Directory contact / resource mapping for OMS platform comm subsystems."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from uci_common.commlink_messages import CommLinkReservationReport, CommLinkStatusReport

METERED_MODELS = frozenset({"pay_per_minute", "pay_per_mb", "hybrid"})
UNAVAILABLE_SUBSYSTEM = "UNAVAILABLE"
DEGRADED_SUBSYSTEM = "DEGRADED"
ONLINE_SUBSYSTEM = "ONLINE"
RESERVED_SUBSYSTEM = "RESERVED"
REQUESTED_SUBSYSTEM = "REQUESTED"
METERED_ACTIVE_SUBSYSTEM = "METERED_ACTIVE"
CONFLICTED_SUBSYSTEM = "CONFLICTED"

_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_MAPPING = _REPO_ROOT / "fixtures" / "commlink_platform_mapping.json"


@dataclass(frozen=True)
class CommlinkPlatformMapping:
    contact_to_platform: dict[str, str]
    resource_kinds: dict[str, str]
    strike_roles_require_comms: frozenset[str]
    critical_subsystem_prefixes: tuple[str, ...]

    @classmethod
    def load(cls, path: Path | str | None = None) -> CommlinkPlatformMapping:
        p = Path(path) if path else _DEFAULT_MAPPING
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls(
            contact_to_platform=dict(data.get("contactToPlatform", {})),
            resource_kinds=dict(data.get("resourceKinds", {})),
            strike_roles_require_comms=frozenset(data.get("strikeRolesRequireComms", [])),
            critical_subsystem_prefixes=tuple(data.get("criticalSubsystemPrefixes", [])),
        )

    def platform_for_contact(self, contact_id: str) -> str | None:
        return self.contact_to_platform.get(contact_id)

    def subsystem_key(self, resource_id: str) -> str:
        kind = self.resource_kinds.get(resource_id, "comm")
        return f"{kind}:{resource_id}"


def map_status_to_subsystem_value(report: CommLinkStatusReport) -> str:
    if report.status == "unavailable":
        return UNAVAILABLE_SUBSYSTEM
    if report.status == "degraded":
        return DEGRADED_SUBSYSTEM
    if report.reservation_status == "requested":
        return REQUESTED_SUBSYSTEM
    if report.reservation_status in ("approved", "active"):
        return RESERVED_SUBSYSTEM
    if report.billing_model in METERED_MODELS and report.status == "active":
        return METERED_ACTIVE_SUBSYSTEM
    if report.status == "active":
        return ONLINE_SUBSYSTEM
    return DEGRADED_SUBSYSTEM


def map_reservation_to_subsystem_value(report: CommLinkReservationReport) -> str:
    if report.status == "requested":
        return REQUESTED_SUBSYSTEM
    if report.status in ("approved", "active"):
        return RESERVED_SUBSYSTEM
    if report.status in ("denied", "cancelled", "expired"):
        return UNAVAILABLE_SUBSYSTEM
    return ONLINE_SUBSYSTEM


def is_comm_subsystem_key(key: str) -> bool:
    return ":" in key and not key.startswith(("radar", "navigation", "weapons"))


def comm_subsystem_usable(status: str) -> bool:
    return status in (ONLINE_SUBSYSTEM, RESERVED_SUBSYSTEM, METERED_ACTIVE_SUBSYSTEM, DEGRADED_SUBSYSTEM)


def comm_subsystem_blocks_strike(status: str) -> bool:
    return status in (UNAVAILABLE_SUBSYSTEM, CONFLICTED_SUBSYSTEM, REQUESTED_SUBSYSTEM)


def platform_has_usable_comms(subsystems: dict[str, str], mapping: CommlinkPlatformMapping) -> bool:
    comm_entries = {k: v for k, v in subsystems.items() if is_comm_subsystem_key(k)}
    if not comm_entries:
        return True
    prefixes = mapping.critical_subsystem_prefixes
    relevant = [
        status
        for key, status in comm_entries.items()
        if not prefixes or any(key.startswith(p) for p in prefixes)
    ]
    if not relevant:
        relevant = list(comm_entries.values())
    return any(comm_subsystem_usable(s) and not comm_subsystem_blocks_strike(s) for s in relevant)
