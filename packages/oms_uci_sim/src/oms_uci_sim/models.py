"""Pydantic models for OMS-UCI-SIM core entities.

Aligned with uci_common.gw_messages dataclasses; ground-truth and sensed layers
are explicitly separated.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class PlatformKind(str, Enum):
    FIGHTER = "fighter"
    AWACS = "awacs"
    SATELLITE = "satellite"
    TANKER = "tanker"
    STRIKE = "strike"
    EXTERNAL = "external"


class Position(BaseModel):
    latitude: float
    longitude: float
    altitude_feet: float = 0.0
    heading_deg: float = 0.0
    ground_speed_kts: float = 0.0


class PlatformModel(BaseModel):
    """OMS-style platform with capabilities and route reference."""

    platform_id: str
    callsign: str
    kind: PlatformKind
    platform_type: str = ""
    affiliation: Literal["COALITION", "OPFOR", "NEUTRAL", "UNKNOWN"] = "UNKNOWN"
    capabilities: list[str] = Field(default_factory=list)
    sensors_active: list[str] = Field(default_factory=list)
    route_name: str = ""
    spawn_offset_min: float = 0.0


class GroundTruthState(BaseModel):
    """Exact platform state at sim time — never published to UCI feeds directly."""

    platform_id: str
    sim_time_min: float
    position: Position


class SensedTrack(BaseModel):
    """Noisy track from a feed simulator — maps to UCI TrackReport / RawTrackUpdate."""

    track_id: str
    source_feed: str
    domain: str = "AIR"
    latitude: float
    longitude: float
    altitude_feet: float = 0.0
    heading_deg: float = 0.0
    ground_speed_kts: float = 0.0
    platform_type: str = ""
    affiliation: str = "UNKNOWN"
    callsign: str = ""
    track_quality: float = 0.8
    threat_level: str = "UNKNOWN"
    classification: str = "UNKNOWN"
    sim_time_min: float = 0.0


class SensorObservation(BaseModel):
    """Satellite or SIGINT collection cue — maps to SignalReport / SensorObservation UCI."""

    observation_id: str
    source_feed: str
    observation_type: str
    latitude: float
    longitude: float
    confidence: float
    target_entity_id: str = ""
    emitter_or_target_type: str = ""
    semi_major_nm: float = 1.0
    semi_minor_nm: float = 0.5
    orientation_deg: float = 0.0
    sim_time_min: float = 0.0
