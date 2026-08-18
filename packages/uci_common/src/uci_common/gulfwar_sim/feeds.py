"""Sensor feed generators — produce UCI-lite RawTrackUpdate / SignalReport objects."""

from __future__ import annotations

from typing import Any

from uci_common.gw_messages import RawTrackUpdate, SignalReport, build_raw_track_xml, build_signal_report_xml


def link16_track(platform_id: str, positions: dict[str, dict[str, float]]) -> RawTrackUpdate:
    pos = positions.get(platform_id, {"lat": 29.5, "lon": 47.5, "alt": 20000})
    threat = platform_id.startswith("IRQ-")
    ptype = "MiG-29" if "MIG29" in platform_id else "F-15C" if "F15" in platform_id else "FIGHTER"
    return RawTrackUpdate(
        track_id=f"L16-TN-{platform_id[-2:]}",
        source_feed="LINK16",
        domain="AIR",
        latitude=pos["lat"],
        longitude=pos["lon"],
        altitude_feet=pos.get("alt", 20000),
        heading_deg=90.0,
        ground_speed_kts=420.0 if threat else 380.0,
        platform_type=ptype,
        iff_mode="HOSTILE" if threat else "FRIEND",
        affiliation="OPFOR" if threat else "COALITION",
        callsign=platform_id,
        track_quality=0.92,
    )


def awacs_track(platform_id: str, positions: dict[str, dict[str, float]]) -> RawTrackUpdate:
    pos = positions.get(platform_id, {"lat": 29.5, "lon": 47.5, "alt": 20000})
    threat = platform_id.startswith("IRQ-")
    return RawTrackUpdate(
        track_id=f"BW-{platform_id}",
        source_feed="AWACS",
        domain="AIR",
        latitude=pos["lat"] + 0.01,
        longitude=pos["lon"] - 0.01,
        altitude_feet=pos.get("alt", 20000),
        heading_deg=85.0,
        ground_speed_kts=400.0,
        platform_type="MiG-29" if threat else "F-15C",
        iff_mode="UNKNOWN",
        affiliation="OPFOR" if threat else "COALITION",
        callsign=f"AWACS-{platform_id}",
        track_quality=0.85,
    )


def ais_track(contact: dict[str, Any], positions: dict[str, dict[str, float]]) -> RawTrackUpdate:
    cid = contact["contactId"]
    pos = positions.get(cid, contact["initialPosition"])
    return RawTrackUpdate(
        track_id=f"AIS-{contact.get('mmsiSim', cid)}",
        source_feed="AIS",
        domain="SURFACE",
        latitude=float(pos["lat"]),
        longitude=float(pos["lon"]),
        platform_type=contact.get("type", "SHIP"),
        affiliation=contact.get("affiliation", "OPFOR"),
        mmsi=contact.get("mmsiSim", ""),
        callsign=contact.get("name", cid),
        ground_speed_kts=float(contact.get("movement", {}).get("speedKnots", 12)),
        track_quality=0.88,
    )


def mti_track(entity_id: str, hvt_by_id: dict[str, dict], positions: dict[str, dict[str, float]]) -> RawTrackUpdate | None:
    pos = positions.get(entity_id)
    if not pos:
        return None
    domain = "SURFACE" if "NAV" in entity_id else "GROUND"
    return RawTrackUpdate(
        track_id=f"MTI-{entity_id}",
        source_feed="MTI",
        domain=domain,
        latitude=pos["lat"],
        longitude=pos["lon"],
        platform_type=hvt_by_id.get(entity_id, {}).get("type", "UNKNOWN"),
        affiliation="OPFOR",
        track_quality=0.75,
    )


def signal_from_cue(cue: dict[str, Any]) -> SignalReport:
    geo = cue["geo"]
    return SignalReport(
        report_id=cue["cueId"],
        source_feed=cue["sourceFeed"],
        report_type=cue["reportType"],
        target_entity_id=cue.get("targetEntityId", ""),
        latitude=float(geo["lat"]),
        longitude=float(geo["lon"]),
        semi_major_nm=float(geo.get("semiMajorNm", 1)),
        semi_minor_nm=float(geo.get("semiMinorNm", 0.5)),
        orientation_deg=float(geo.get("orientationDeg", 0)),
        confidence=float(cue.get("confidence", 0.5)),
        emitter_or_target_type=cue.get("emitterOrTargetType", ""),
    )


def merge_comm_subsystems(
    base_subsystems: dict[str, str],
    comm_subsystems: dict[str, str] | None,
) -> dict[str, str]:
    merged = dict(base_subsystems)
    if comm_subsystems:
        merged.update(comm_subsystems)
    return merged


def comm_degraded_readiness(
    subsystems: dict[str, str],
    readiness: str,
    *,
    active_task_id: str = "",
) -> str:
    if active_task_id:
        return readiness
    comm_values = [
        v
        for k, v in subsystems.items()
        if ":" in k and k.split(":", 1)[0] in ("satcom", "radio", "mcc", "voip", "xmpp", "comm")
    ]
    if not comm_values:
        return readiness
    if any(v in ("UNAVAILABLE", "CONFLICTED") for v in comm_values):
        return "YELLOW" if readiness == "GREEN" else readiness
    if any(v in ("DEGRADED", "REQUESTED") for v in comm_values):
        return "YELLOW" if readiness == "GREEN" else readiness
    return readiness


def platform_status(
    platform: dict[str, Any],
    positions: dict[str, dict[str, float]],
    sim_minutes: float,
    active_tasks: int = 0,
    *,
    active_task_id: str = "",
    comm_subsystems: dict[str, str] | None = None,
) -> dict[str, Any]:
    pid = platform["platformId"]
    pos = positions.get(pid, {"lat": 27.0, "lon": 49.0})
    route = platform.get("route") or {}
    route_name = route.get("name", "ORBIT" if "orbit" in platform else "STATION")
    wpn = int(platform.get("weaponsRemaining", 0))
    subs = dict(platform.get("subsystems") or {})
    if not subs:
        subs = {"radar": "ONLINE", "datalink": "ONLINE", "navigation": "ONLINE"}
        if wpn > 0:
            subs["weapons"] = "READY"
    elif wpn == 0 and subs.get("weapons") == "READY":
        subs["weapons"] = "EMPTY"
    readiness = "GREEN"
    if float(platform.get("initialFuelPercent", 70)) - sim_minutes * 0.2 < 35:
        readiness = "YELLOW"
    if active_task_id:
        readiness = "BLUE"
    subs = merge_comm_subsystems(subs, comm_subsystems)
    readiness = comm_degraded_readiness(subs, readiness, active_task_id=active_task_id)
    return {
        "platform_id": pid,
        "callsign": platform.get("callsign", pid),
        "platform_type": platform.get("type", ""),
        "latitude": float(pos["lat"]),
        "longitude": float(pos["lon"]),
        "fuel_percent": max(30.0, float(platform.get("initialFuelPercent", 70)) - sim_minutes * 0.2),
        "weapons_remaining": wpn,
        "active_task_count": active_tasks,
        "readiness": readiness,
        "operational_role": platform.get("role", ""),
        "route_name": route_name,
        "active_task_id": active_task_id,
        "subsystems": subs,
        "mission_plan_id": str(platform.get("missionPlanId") or ""),
        "altitude_feet": float(pos.get("alt", route.get("altitudeFeet", 0)) or 0),
    }


def raw_track_xml(tr: RawTrackUpdate) -> str:
    return build_raw_track_xml(tr)


def signal_report_xml(sig: SignalReport) -> str:
    return build_signal_report_xml(sig)
