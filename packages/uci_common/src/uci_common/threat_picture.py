"""Threat picture aggregation for entity-sorter / displays (FOLLOW_ON §3.1)."""

from __future__ import annotations

from typing import Any

from uci_common.gw_messages import ThreatPictureUpdate, build_threat_picture_xml


def build_threat_picture(
    entities: list[dict[str, Any]],
    *,
    cues: list[dict[str, Any]] | None = None,
    narrative: str = "",
) -> ThreatPictureUpdate:
    air = sum(1 for e in entities if e.get("affiliation") == "OPFOR" and e.get("domain") == "AIR")
    surface = sum(1 for e in entities if e.get("affiliation") == "OPFOR" and e.get("domain") == "SURFACE")
    return ThreatPictureUpdate(
        air_threats=air,
        surface_threats=surface,
        active_cues=len(cues or []),
        narrative=narrative,
    )


def threat_picture_xml(
    entities: list[dict[str, Any]],
    *,
    cues: list[dict[str, Any]] | None = None,
    narrative: str = "",
) -> str:
    return build_threat_picture_xml(build_threat_picture(entities, cues=cues, narrative=narrative))
