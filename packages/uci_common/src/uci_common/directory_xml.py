"""Parse Commlink-Directory XML v1.0 / v1.1 into inventory dataclasses."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field


@dataclass
class DirectoryContact:
    id: str
    platform: str
    name: str
    lat: float | None = None
    lon: float | None = None
    alt_m: float | None = None
    capabilities: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class DirectoryResource:
    id: str
    kind: str
    name: str
    provider: str
    status: str
    max_concurrent_links: int | None = None
    bandwidth_khz: float | None = None


@dataclass
class DirectoryContract:
    id: str
    resource_id: str
    billing_model: str
    label: str
    included_minutes: int | None = None
    included_data_mb: int | None = None
    overage_rate: float | None = None
    currency: str = "USD"


@dataclass
class DirectoryCommLink:
    id: str
    type: str
    subtype: str | None
    resource_id: str | None
    contract_id: str | None
    endpoint_contact_refs: list[str] = field(default_factory=list)
    schedule_start: str | None = None
    schedule_end: str | None = None
    frequency_mhz: float | None = None


@dataclass
class DirectoryReservation:
    id: str
    resource_id: str
    link_id: str | None
    status: str
    priority: str
    mission: str
    window_start: str
    window_end: str


@dataclass
class DirectoryDocument:
    version: str
    exported: str | None
    contacts: list[DirectoryContact] = field(default_factory=list)
    resources: list[DirectoryResource] = field(default_factory=list)
    contracts: list[DirectoryContract] = field(default_factory=list)
    comm_links: list[DirectoryCommLink] = field(default_factory=list)
    reservations: list[DirectoryReservation] = field(default_factory=list)


def _attr(el: ET.Element, name: str) -> str:
    return (el.get(name) or "").strip()


def _text(el: ET.Element | None, tag: str) -> str:
    if el is None:
        return ""
    child = el.find(tag)
    return (child.text or "").strip() if child is not None else ""


def _children(parent: ET.Element, tag: str) -> list[ET.Element]:
    return list(parent.findall(tag))


def _parse_contact(el: ET.Element) -> DirectoryContact:
    pos = el.find("Position")
    caps: list[tuple[str, str]] = []
    caps_el = el.find("Capabilities")
    if caps_el is not None:
        for cap in caps_el.findall("Capability"):
            caps.append((_attr(cap, "kind"), _attr(cap, "resourceRef")))

    lat = lon = alt = None
    if pos is not None:
        lat_s, lon_s, alt_s = _attr(pos, "lat"), _attr(pos, "lon"), _attr(pos, "alt_m")
        lat = float(lat_s) if lat_s else None
        lon = float(lon_s) if lon_s else None
        alt = float(alt_s) if alt_s else None

    return DirectoryContact(
        id=_attr(el, "id"),
        platform=_attr(el, "platform") or "site",
        name=_text(el, "Name"),
        lat=lat,
        lon=lon,
        alt_m=alt,
        capabilities=caps,
    )


def _parse_resource(el: ET.Element) -> DirectoryResource:
    cap = el.find("Capacity")
    max_links = None
    bw = None
    if cap is not None:
        ml = _attr(cap, "maxConcurrentLinks")
        max_links = int(ml) if ml else None
        bws = _attr(cap, "bandwidth_khz")
        bw = float(bws) if bws else None
    return DirectoryResource(
        id=_attr(el, "id"),
        kind=_attr(el, "kind"),
        name=_text(el, "Name"),
        provider=_attr(el, "provider"),
        status=_attr(el, "status") or "operational",
        max_concurrent_links=max_links,
        bandwidth_khz=bw,
    )


def _parse_contract(el: ET.Element) -> DirectoryContract:
    inc = el.find("Included")
    inc_data = el.find("IncludedData")
    ov = el.find("Overage")
    minutes = data_mb = None
    if inc is not None:
        m = _attr(inc, "minutes")
        d = _attr(inc, "data_mb")
        minutes = int(m) if m else None
        data_mb = int(d) if d else None
    if inc_data is not None:
        d = _attr(inc_data, "data_mb")
        data_mb = int(d) if d else data_mb
    rate = None
    currency = "USD"
    if ov is not None:
        rs = _attr(ov, "rate")
        rate = float(rs) if rs else None
        currency = _attr(ov, "currency") or "USD"
    return DirectoryContract(
        id=_attr(el, "id"),
        resource_id=_attr(el, "resourceRef"),
        billing_model=_attr(el, "billingModel"),
        label=_attr(el, "label"),
        included_minutes=minutes,
        included_data_mb=data_mb,
        overage_rate=rate,
        currency=currency,
    )


def _parse_comm_link(el: ET.Element) -> DirectoryCommLink:
    endpoints = [_attr(ep, "contactRef") for ep in _children(el, "Endpoint")]
    sched = el.find("Schedule")
    freq = el.find("Frequency")
    f_mhz = None
    if freq is not None:
        v = _attr(freq, "value_mhz")
        f_mhz = float(v) if v else None
    return DirectoryCommLink(
        id=_attr(el, "id"),
        type=_attr(el, "type"),
        subtype=_attr(el, "subtype") or None,
        resource_id=_attr(el, "resourceRef") or None,
        contract_id=_attr(el, "contractRef") or None,
        endpoint_contact_refs=endpoints,
        schedule_start=_attr(sched, "start") if sched is not None else None,
        schedule_end=_attr(sched, "end") if sched is not None else None,
        frequency_mhz=f_mhz,
    )


def _parse_reservation(el: ET.Element) -> DirectoryReservation:
    win = el.find("Window")
    return DirectoryReservation(
        id=_attr(el, "id"),
        resource_id=_attr(el, "resourceRef"),
        link_id=_attr(el, "linkRef") or None,
        status=_attr(el, "status") or "requested",
        priority=_attr(el, "priority") or "routine",
        mission=_text(el, "Mission"),
        window_start=_attr(win, "start") if win is not None else "",
        window_end=_attr(win, "end") if win is not None else "",
    )


def parse_directory_xml(xml_text: str) -> DirectoryDocument:
    """Parse EnterpriseContactDirectory XML into a DirectoryDocument."""
    root = ET.fromstring(xml_text)
    if root.tag != "EnterpriseContactDirectory":
        raise ValueError("Root element must be EnterpriseContactDirectory")

    doc = DirectoryDocument(
        version=_attr(root, "version") or "1.0",
        exported=_attr(root, "exported") or None,
    )

    contacts_wrapper = root.find("Contacts")
    if contacts_wrapper is not None:
        for el in _children(contacts_wrapper, "Contact"):
            doc.contacts.append(_parse_contact(el))
    for el in _children(root, "Contact"):
        doc.contacts.append(_parse_contact(el))

    resources_wrapper = root.find("Resources")
    if resources_wrapper is not None:
        for el in _children(resources_wrapper, "Resource"):
            doc.resources.append(_parse_resource(el))

    contracts_wrapper = root.find("Contracts")
    if contracts_wrapper is not None:
        for el in _children(contracts_wrapper, "Contract"):
            doc.contracts.append(_parse_contract(el))

    comm_links_wrapper = root.find("CommLinks")
    if comm_links_wrapper is not None:
        for el in _children(comm_links_wrapper, "CommLink"):
            doc.comm_links.append(_parse_comm_link(el))

    reservations_wrapper = root.find("Reservations")
    if reservations_wrapper is not None:
        for el in _children(reservations_wrapper, "Reservation"):
            doc.reservations.append(_parse_reservation(el))

    return doc
