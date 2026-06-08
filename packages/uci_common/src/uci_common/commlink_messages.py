"""UCI-lite commlink message builders and parsers (urn:omy:commlink:1.0)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

NS_UCI = "urn:uci:standard:1.0"
NS_CL = "urn:omy:commlink:1.0"

ET.register_namespace("uci", NS_UCI)
ET.register_namespace("cl", NS_CL)


@dataclass
class CommLinkInventoryReport:
    message_id: str
    directory_version: str
    exported: str | None
    contact_count: int
    resource_count: int
    link_count: int
    reservation_count: int
    link_ids: list[str]
    timestamp: str | None = None


@dataclass
class CommLinkStatusReport:
    message_id: str
    link_id: str
    resource_id: str
    status: str
    billing_model: str
    billing_label: str
    reservation_status: str
    used_minutes: int
    estimated_cost: float
    currency: str = "USD"
    endpoint_contact_refs: list[str] | None = None
    timestamp: str | None = None


@dataclass
class CommLinkReservationReport:
    message_id: str
    reservation_id: str
    resource_id: str
    link_id: str | None
    status: str
    priority: str
    mission: str
    window_start: str
    window_end: str
    timestamp: str | None = None


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _q(tag: str, ns: str, text: str | float | int) -> ET.Element:
    el = ET.Element(f"{{{ns}}}{tag}")
    el.text = str(text)
    return el


def _header(root: ET.Element, message_id: str, message_type: str, ts: str) -> None:
    header = ET.SubElement(root, f"{{{NS_UCI}}}Header")
    header.append(_q("MessageID", NS_UCI, message_id))
    header.append(_q("Timestamp", NS_UCI, ts))
    header.append(_q("Sender", NS_UCI, "Commlink-Status-Service-01"))
    header.append(_q("MessageType", NS_UCI, message_type))


def _text_el(parent: ET.Element | None, local: str, ns: str) -> str | None:
    if parent is None:
        return None
    el = parent.find(f"{{{ns}}}{local}")
    return el.text if el is not None else None


def build_inventory_report_xml(report: CommLinkInventoryReport) -> str:
    ts = report.timestamp or _utc_now()
    msg_id = report.message_id or f"CL-INV-{uuid4().hex[:12].upper()}"

    root = ET.Element(f"{{{NS_UCI}}}Message")
    _header(root, msg_id, "CommLinkInventoryReport", ts)

    body = ET.SubElement(root, f"{{{NS_CL}}}CommLinkInventoryReport")
    body.append(_q("DirectoryVersion", NS_CL, report.directory_version))
    if report.exported:
        body.append(_q("Exported", NS_CL, report.exported))
    body.append(_q("ContactCount", NS_CL, report.contact_count))
    body.append(_q("ResourceCount", NS_CL, report.resource_count))
    body.append(_q("LinkCount", NS_CL, report.link_count))
    body.append(_q("ReservationCount", NS_CL, report.reservation_count))

    links_el = ET.SubElement(body, f"{{{NS_CL}}}LinkIDs")
    for link_id in report.link_ids:
        links_el.append(_q("LinkID", NS_CL, link_id))

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


def build_status_report_xml(report: CommLinkStatusReport) -> str:
    ts = report.timestamp or _utc_now()
    msg_id = report.message_id or f"CL-STS-{uuid4().hex[:12].upper()}"

    root = ET.Element(f"{{{NS_UCI}}}Message")
    _header(root, msg_id, "CommLinkStatusReport", ts)

    body = ET.SubElement(root, f"{{{NS_CL}}}CommLinkStatusReport")
    body.append(_q("LinkID", NS_CL, report.link_id))
    body.append(_q("ResourceID", NS_CL, report.resource_id))
    body.append(_q("Status", NS_CL, report.status))
    body.append(_q("BillingModel", NS_CL, report.billing_model))
    body.append(_q("BillingLabel", NS_CL, report.billing_label))
    body.append(_q("ReservationStatus", NS_CL, report.reservation_status))
    body.append(_q("UsedMinutes", NS_CL, report.used_minutes))

    cost = ET.SubElement(body, f"{{{NS_CL}}}EstimatedCost")
    cost.set("currency", report.currency)
    cost.text = f"{report.estimated_cost:.2f}"

    if report.endpoint_contact_refs:
        eps = ET.SubElement(body, f"{{{NS_CL}}}Endpoints")
        for ref in report.endpoint_contact_refs:
            eps.append(_q("ContactRef", NS_CL, ref))

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


def build_reservation_report_xml(report: CommLinkReservationReport) -> str:
    ts = report.timestamp or _utc_now()
    msg_id = report.message_id or f"CL-RSV-{uuid4().hex[:12].upper()}"

    root = ET.Element(f"{{{NS_UCI}}}Message")
    _header(root, msg_id, "CommLinkReservationReport", ts)

    body = ET.SubElement(root, f"{{{NS_CL}}}CommLinkReservationReport")
    body.append(_q("ReservationID", NS_CL, report.reservation_id))
    body.append(_q("ResourceID", NS_CL, report.resource_id))
    if report.link_id:
        body.append(_q("LinkID", NS_CL, report.link_id))
    body.append(_q("Status", NS_CL, report.status))
    body.append(_q("Priority", NS_CL, report.priority))
    body.append(_q("Mission", NS_CL, report.mission))

    window = ET.SubElement(body, f"{{{NS_CL}}}Window")
    window.append(_q("Start", NS_CL, report.window_start))
    window.append(_q("End", NS_CL, report.window_end))

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


def parse_inventory_report_xml(xml_body: str) -> CommLinkInventoryReport:
    root = ET.fromstring(xml_body)
    header = root.find(f"{{{NS_UCI}}}Header")
    body = root.find(f"{{{NS_CL}}}CommLinkInventoryReport")
    links_el = body.find(f"{{{NS_CL}}}LinkIDs") if body is not None else None
    link_ids: list[str] = []
    if links_el is not None:
        for el in links_el.findall(f"{{{NS_CL}}}LinkID"):
            if el.text:
                link_ids.append(el.text)

    return CommLinkInventoryReport(
        message_id=_text_el(header, "MessageID", NS_UCI) or "",
        directory_version=_text_el(body, "DirectoryVersion", NS_CL) or "",
        exported=_text_el(body, "Exported", NS_CL),
        contact_count=int(_text_el(body, "ContactCount", NS_CL) or 0),
        resource_count=int(_text_el(body, "ResourceCount", NS_CL) or 0),
        link_count=int(_text_el(body, "LinkCount", NS_CL) or 0),
        reservation_count=int(_text_el(body, "ReservationCount", NS_CL) or 0),
        link_ids=link_ids,
        timestamp=_text_el(header, "Timestamp", NS_UCI),
    )


def parse_status_report_xml(xml_body: str) -> CommLinkStatusReport:
    root = ET.fromstring(xml_body)
    header = root.find(f"{{{NS_UCI}}}Header")
    body = root.find(f"{{{NS_CL}}}CommLinkStatusReport")
    cost_el = body.find(f"{{{NS_CL}}}EstimatedCost") if body is not None else None
    eps_el = body.find(f"{{{NS_CL}}}Endpoints") if body is not None else None
    endpoints: list[str] = []
    if eps_el is not None:
        for el in eps_el.findall(f"{{{NS_CL}}}ContactRef"):
            if el.text:
                endpoints.append(el.text)

    return CommLinkStatusReport(
        message_id=_text_el(header, "MessageID", NS_UCI) or "",
        link_id=_text_el(body, "LinkID", NS_CL) or "",
        resource_id=_text_el(body, "ResourceID", NS_CL) or "",
        status=_text_el(body, "Status", NS_CL) or "",
        billing_model=_text_el(body, "BillingModel", NS_CL) or "",
        billing_label=_text_el(body, "BillingLabel", NS_CL) or "",
        reservation_status=_text_el(body, "ReservationStatus", NS_CL) or "",
        used_minutes=int(_text_el(body, "UsedMinutes", NS_CL) or 0),
        estimated_cost=float(cost_el.text if cost_el is not None and cost_el.text else 0),
        currency=cost_el.get("currency", "USD") if cost_el is not None else "USD",
        endpoint_contact_refs=endpoints or None,
        timestamp=_text_el(header, "Timestamp", NS_UCI),
    )


def parse_reservation_report_xml(xml_body: str) -> CommLinkReservationReport:
    root = ET.fromstring(xml_body)
    header = root.find(f"{{{NS_UCI}}}Header")
    body = root.find(f"{{{NS_CL}}}CommLinkReservationReport")
    window = body.find(f"{{{NS_CL}}}Window") if body is not None else None

    return CommLinkReservationReport(
        message_id=_text_el(header, "MessageID", NS_UCI) or "",
        reservation_id=_text_el(body, "ReservationID", NS_CL) or "",
        resource_id=_text_el(body, "ResourceID", NS_CL) or "",
        link_id=_text_el(body, "LinkID", NS_CL),
        status=_text_el(body, "Status", NS_CL) or "",
        priority=_text_el(body, "Priority", NS_CL) or "",
        mission=_text_el(body, "Mission", NS_CL) or "",
        window_start=_text_el(window, "Start", NS_CL) or "",
        window_end=_text_el(window, "End", NS_CL) or "",
        timestamp=_text_el(header, "Timestamp", NS_UCI),
    )
