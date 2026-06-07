from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

NS_UCI = "urn:uci:standard:1.0"
NS_ENTITY = "urn:uci:entity:1.0"
NS_CAT = "urn:uci:categorization:1.0"

ET.register_namespace("uci", NS_UCI)
ET.register_namespace("entity", NS_ENTITY)
ET.register_namespace("cat", NS_CAT)


@dataclass
class TrackReport:
    message_id: str
    track_id: str
    callsign: str
    icao_address: str
    latitude: float
    longitude: float
    altitude_feet: float
    ground_speed_kts: float
    heading_deg: float
    aircraft_type: str = "Commercial Jet"
    category: str = "Passenger"
    squawk: str = "1200"
    timestamp: str | None = None


@dataclass
class CategorizedEntity:
    message_id: str
    reference_message_id: str
    original_track_id: str
    primary_category: str
    sub_category: str
    threat_level: str
    confidence: float
    tags: list[str]
    sort_criteria: str
    timestamp: str | None = None


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _q(tag: str, ns: str, text: str | float) -> ET.Element:
    el = ET.Element(f"{{{ns}}}{tag}")
    el.text = str(text)
    return el


def build_track_report_xml(track: TrackReport) -> str:
    ts = track.timestamp or _utc_now()
    msg_id = track.message_id or f"TRACK-{uuid4().hex[:12].upper()}"

    root = ET.Element(f"{{{NS_UCI}}}Message")
    header = ET.SubElement(root, f"{{{NS_UCI}}}Header")
    header.append(_q("MessageID", NS_UCI, msg_id))
    header.append(_q("Timestamp", NS_UCI, ts))
    header.append(_q("Sender", NS_UCI, "ADS-B-Sensor-Service-01"))
    header.append(_q("MessageType", NS_UCI, "TrackReport"))
    header.append(_q("Priority", NS_UCI, "High"))

    body = ET.SubElement(root, f"{{{NS_ENTITY}}}TrackReport")
    body.append(_q("TrackID", NS_ENTITY, track.track_id))
    body.append(_q("Callsign", NS_ENTITY, track.callsign))
    body.append(_q("ICAOAddress", NS_ENTITY, track.icao_address))
    if track.squawk and track.squawk != "1200":
        body.append(_q("Squawk", NS_ENTITY, track.squawk))

    pos = ET.SubElement(body, f"{{{NS_ENTITY}}}Position")
    pos.append(_q("Latitude", NS_ENTITY, round(track.latitude, 4)))
    pos.append(_q("Longitude", NS_ENTITY, round(track.longitude, 4)))
    pos.append(_q("AltitudeFeet", NS_ENTITY, int(track.altitude_feet)))
    pos.append(_q("AltitudeType", NS_ENTITY, "Pressure"))

    vel = ET.SubElement(body, f"{{{NS_ENTITY}}}Velocity")
    vel.append(_q("GroundSpeedKts", NS_ENTITY, int(track.ground_speed_kts)))
    vel.append(_q("HeadingDeg", NS_ENTITY, int(track.heading_deg)))
    vel.append(_q("VerticalRateFpm", NS_ENTITY, 0))

    ident = ET.SubElement(body, f"{{{NS_ENTITY}}}Identification")
    ident.append(_q("AircraftType", NS_ENTITY, track.aircraft_type))
    ident.append(_q("Category", NS_ENTITY, track.category))

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


def build_categorized_entity_xml(cat: CategorizedEntity) -> str:
    ts = cat.timestamp or _utc_now()
    msg_id = cat.message_id or f"CAT-{uuid4().hex[:12].upper()}"

    root = ET.Element(f"{{{NS_UCI}}}Message")
    header = ET.SubElement(root, f"{{{NS_UCI}}}Header")
    header.append(_q("MessageID", NS_UCI, msg_id))
    header.append(_q("Timestamp", NS_UCI, ts))
    header.append(_q("Sender", NS_UCI, "Entity-Sorter-Service-01"))
    header.append(_q("MessageType", NS_UCI, "CategorizedEntity"))
    header.append(_q("ReferenceMessageID", NS_UCI, cat.reference_message_id))

    body = ET.SubElement(root, f"{{{NS_CAT}}}CategorizedEntity")
    body.append(_q("OriginalTrackID", NS_CAT, cat.original_track_id))
    body.append(_q("PrimaryCategory", NS_CAT, cat.primary_category))
    body.append(_q("SubCategory", NS_CAT, cat.sub_category))

    threat = ET.SubElement(body, f"{{{NS_CAT}}}ThreatAssessment")
    threat.append(_q("Level", NS_CAT, cat.threat_level))
    threat.append(_q("Confidence", NS_CAT, cat.confidence))

    tags_el = ET.SubElement(body, f"{{{NS_CAT}}}Tags")
    for tag in cat.tags:
        tags_el.append(_q("Tag", NS_CAT, tag))

    meta = ET.SubElement(body, f"{{{NS_CAT}}}SortingMetadata")
    meta.append(_q("SortCriteria", NS_CAT, cat.sort_criteria))

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


def _text(parent: ET.Element | None, local: str, ns: str) -> str | None:
    if parent is None:
        return None
    el = parent.find(f"{{{ns}}}{local}")
    return el.text if el is not None else None


def parse_track_report_xml(xml_body: str) -> TrackReport:
    root = ET.fromstring(xml_body)
    header = root.find(f"{{{NS_UCI}}}Header")
    body = root.find(f"{{{NS_ENTITY}}}TrackReport")
    pos = body.find(f"{{{NS_ENTITY}}}Position") if body is not None else None
    vel = body.find(f"{{{NS_ENTITY}}}Velocity") if body is not None else None
    ident = body.find(f"{{{NS_ENTITY}}}Identification") if body is not None else None

    return TrackReport(
        message_id=_text(header, "MessageID", NS_UCI) or "",
        track_id=_text(body, "TrackID", NS_ENTITY) or "",
        callsign=_text(body, "Callsign", NS_ENTITY) or "",
        icao_address=_text(body, "ICAOAddress", NS_ENTITY) or "",
        latitude=float(_text(pos, "Latitude", NS_ENTITY) or 0),
        longitude=float(_text(pos, "Longitude", NS_ENTITY) or 0),
        altitude_feet=float(_text(pos, "AltitudeFeet", NS_ENTITY) or 0),
        ground_speed_kts=float(_text(vel, "GroundSpeedKts", NS_ENTITY) or 0),
        heading_deg=float(_text(vel, "HeadingDeg", NS_ENTITY) or 0),
        aircraft_type=_text(ident, "AircraftType", NS_ENTITY) or "",
        category=_text(ident, "Category", NS_ENTITY) or "",
        squawk=_text(body, "Squawk", NS_ENTITY) or "1200",
        timestamp=_text(header, "Timestamp", NS_UCI),
    )


def parse_categorized_entity_xml(xml_body: str) -> CategorizedEntity:
    root = ET.fromstring(xml_body)
    header = root.find(f"{{{NS_UCI}}}Header")
    body = root.find(f"{{{NS_CAT}}}CategorizedEntity")
    threat = body.find(f"{{{NS_CAT}}}ThreatAssessment") if body is not None else None
    tags_el = body.find(f"{{{NS_CAT}}}Tags") if body is not None else None
    meta = body.find(f"{{{NS_CAT}}}SortingMetadata") if body is not None else None
    tags: list[str] = []
    if tags_el is not None:
        for tag in tags_el.findall(f"{{{NS_CAT}}}Tag"):
            if tag.text:
                tags.append(tag.text)

    return CategorizedEntity(
        message_id=_text(header, "MessageID", NS_UCI) or "",
        reference_message_id=_text(header, "ReferenceMessageID", NS_UCI) or "",
        original_track_id=_text(body, "OriginalTrackID", NS_CAT) or "",
        primary_category=_text(body, "PrimaryCategory", NS_CAT) or "",
        sub_category=_text(body, "SubCategory", NS_CAT) or "",
        threat_level=_text(threat, "Level", NS_CAT) or "Unknown",
        confidence=float(_text(threat, "Confidence", NS_CAT) or 0),
        tags=tags,
        sort_criteria=_text(meta, "SortCriteria", NS_CAT) or "",
        timestamp=_text(header, "Timestamp", NS_UCI),
    )
