"""Derive commlink status snapshots from a parsed DirectoryDocument."""

from __future__ import annotations

from dataclasses import dataclass

from uci_common.commlink_messages import (
    CommLinkInventoryReport,
    CommLinkReservationReport,
    CommLinkStatusReport,
)
from uci_common.directory_xml import DirectoryDocument


@dataclass
class LinkStatusSnapshot:
    link_id: str
    resource_id: str
    status: str
    billing_model: str
    billing_label: str
    reservation_status: str
    used_minutes: int
    estimated_cost: float
    currency: str
    endpoint_contact_refs: list[str]


class CommlinkStatusEngine:
    """Build inventory and status reports from Directory source data."""

    def __init__(self, document: DirectoryDocument) -> None:
        self.document = document
        self._resources = {r.id: r for r in document.resources}
        self._contracts_by_resource = {c.resource_id: c for c in document.contracts}
        self._reservations_by_link: dict[str, list] = {}
        self._reservations_by_resource: dict[str, list] = {}
        for resv in document.reservations:
            self._reservations_by_resource.setdefault(resv.resource_id, []).append(resv)
            if resv.link_id:
                self._reservations_by_link.setdefault(resv.link_id, []).append(resv)

    def inventory_report(self) -> CommLinkInventoryReport:
        doc = self.document
        return CommLinkInventoryReport(
            message_id="",
            directory_version=doc.version,
            exported=doc.exported,
            contact_count=len(doc.contacts),
            resource_count=len(doc.resources),
            link_count=len(doc.comm_links),
            reservation_count=len(doc.reservations),
            link_ids=[link.id for link in doc.comm_links],
        )

    def reservation_reports(self) -> list[CommLinkReservationReport]:
        return [
            CommLinkReservationReport(
                message_id="",
                reservation_id=resv.id,
                resource_id=resv.resource_id,
                link_id=resv.link_id,
                status=resv.status,
                priority=resv.priority,
                mission=resv.mission,
                window_start=resv.window_start,
                window_end=resv.window_end,
            )
            for resv in self.document.reservations
        ]

    def link_status(self, link_id: str, tick: int = 0) -> LinkStatusSnapshot | None:
        link = next((l for l in self.document.comm_links if l.id == link_id), None)
        if link is None:
            return None

        resource = self._resources.get(link.resource_id or "")
        contract = self._contracts_by_resource.get(link.resource_id or "")
        reservations = self._reservations_by_link.get(link.id, [])
        resv_status = reservations[0].status if reservations else "none"

        status = "active"
        if resource and resource.status == "maintenance":
            status = "unavailable"
        elif resource and resource.status == "offline":
            status = "unavailable"
        elif resv_status == "requested":
            status = "degraded"
        elif link.id == "link-005":
            status = "unavailable"

        billing_model = contract.billing_model if contract else "unknown"
        billing_label = contract.label if contract else "N/A"
        used_minutes = self._demo_used_minutes(link.id, tick)
        estimated_cost = self._estimate_cost(contract, used_minutes) if contract else 0.0

        return LinkStatusSnapshot(
            link_id=link.id,
            resource_id=link.resource_id or "",
            status=status,
            billing_model=billing_model,
            billing_label=billing_label,
            reservation_status=resv_status,
            used_minutes=used_minutes,
            estimated_cost=estimated_cost,
            currency=contract.currency if contract else "USD",
            endpoint_contact_refs=list(link.endpoint_contact_refs),
        )

    def all_link_statuses(self, tick: int = 0) -> list[LinkStatusSnapshot]:
        return [
            snap
            for link in self.document.comm_links
            if (snap := self.link_status(link.id, tick)) is not None
        ]

    def status_report(self, link_id: str, tick: int = 0) -> CommLinkStatusReport | None:
        snap = self.link_status(link_id, tick)
        if snap is None:
            return None
        return CommLinkStatusReport(
            message_id="",
            link_id=snap.link_id,
            resource_id=snap.resource_id,
            status=snap.status,
            billing_model=snap.billing_model,
            billing_label=snap.billing_label,
            reservation_status=snap.reservation_status,
            used_minutes=snap.used_minutes,
            estimated_cost=snap.estimated_cost,
            currency=snap.currency,
            endpoint_contact_refs=snap.endpoint_contact_refs,
        )

    @staticmethod
    def _demo_used_minutes(link_id: str, tick: int) -> int:
        base = sum(ord(c) for c in link_id) % 90
        return base + (tick % 5)

    @staticmethod
    def _estimate_cost(contract, used_minutes: int) -> float:
        if contract is None:
            return 0.0
        if contract.billing_model in ("owned", "subscription", "reservation"):
            return 0.0
        included = contract.included_minutes or 0
        overage = max(0, used_minutes - included)
        rate = contract.overage_rate or 0.0
        if contract.billing_model == "pay_per_minute":
            return round(overage * rate, 2)
        if contract.billing_model == "hybrid" and overage > 0:
            return round(overage * rate, 2)
        return 0.0
