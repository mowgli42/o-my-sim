"""Ingest o-my commlink bus messages and expose per-platform subsystem state."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from uci_common.commlink_mapping import (
    CommlinkPlatformMapping,
    map_reservation_to_subsystem_value,
    map_status_to_subsystem_value,
)
from uci_common.commlink_messages import (
    CommLinkReservationReport,
    CommLinkStatusReport,
    parse_inventory_report_xml,
    parse_reservation_report_xml,
    parse_status_report_xml,
)
from uci_common.topics import (
    TOPIC_COMMLINK_INVENTORY,
    TOPIC_COMMLINK_RESERVATION,
    TOPIC_COMMLINK_STATUS,
)

logger = logging.getLogger("platform-comm-state")

_default_mapping: CommlinkPlatformMapping | None = None
_default_state: PlatformCommState | None = None


class PlatformCommState:
    def __init__(self, mapping: CommlinkPlatformMapping | None = None) -> None:
        self._mapping = mapping or CommlinkPlatformMapping.load()
        self._lock = threading.Lock()
        self._link_statuses: dict[str, CommLinkStatusReport] = {}
        self._reservations: dict[str, CommLinkReservationReport] = {}
        self._platform_subsystems: dict[str, dict[str, str]] = {}

    def ingest(self, topic: str, xml_body: str) -> None:
        try:
            if topic == TOPIC_COMMLINK_STATUS:
                self._apply_status(parse_status_report_xml(xml_body))
            elif topic == TOPIC_COMMLINK_RESERVATION:
                self._apply_reservation(parse_reservation_report_xml(xml_body))
            elif topic == TOPIC_COMMLINK_INVENTORY:
                inv = parse_inventory_report_xml(xml_body)
                logger.info(
                    "Commlink inventory v%s (%d links)",
                    inv.directory_version,
                    inv.link_count,
                )
        except Exception:
            logger.exception("Failed to ingest commlink message on %s", topic)

    def _apply_status(self, report: CommLinkStatusReport) -> None:
        with self._lock:
            self._link_statuses[report.link_id] = report
            value = map_status_to_subsystem_value(report)
            key = self._mapping.subsystem_key(report.resource_id)
            refs = report.endpoint_contact_refs or []
            for contact_id in refs:
                platform_id = self._mapping.platform_for_contact(contact_id)
                if not platform_id:
                    continue
                subs = self._platform_subsystems.setdefault(platform_id, {})
                subs[key] = value
            self._rebuild_from_reservations_locked()

    def _apply_reservation(self, report: CommLinkReservationReport) -> None:
        with self._lock:
            self._reservations[report.reservation_id] = report
            self._rebuild_from_reservations_locked()

    def _rebuild_from_reservations_locked(self) -> None:
        for resv in self._reservations.values():
            if not resv.link_id:
                continue
            status = self._link_statuses.get(resv.link_id)
            if not status:
                continue
            key = self._mapping.subsystem_key(resv.resource_id)
            value = map_reservation_to_subsystem_value(resv)
            for contact_id in status.endpoint_contact_refs or []:
                platform_id = self._mapping.platform_for_contact(contact_id)
                if platform_id:
                    self._platform_subsystems.setdefault(platform_id, {})[key] = value

    def platform_subsystems(self, platform_id: str) -> dict[str, str]:
        with self._lock:
            return dict(self._platform_subsystems.get(platform_id, {}))

    def all_platform_subsystems(self) -> dict[str, dict[str, str]]:
        with self._lock:
            return {pid: dict(subs) for pid, subs in self._platform_subsystems.items()}


def get_platform_comm_state(mapping_path: Path | str | None = None) -> PlatformCommState:
    global _default_state, _default_mapping
    if _default_state is None:
        _default_mapping = CommlinkPlatformMapping.load(mapping_path)
        _default_state = PlatformCommState(_default_mapping)
    return _default_state


def reset_platform_comm_state() -> None:
    global _default_state, _default_mapping
    _default_state = None
    _default_mapping = None
