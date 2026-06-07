"""Entity correlator — track/signal fusion (extracted from gulfwar_engine for microservices)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from uci_common.geo import haversine_nm, point_in_ellipse_nm
from uci_common.gw_messages import (
    CorrelatedEntity,
    CorrelationEvent,
    RawTrackUpdate,
    SignalReport,
    build_correlated_entity_xml,
    build_correlation_event_xml,
)


@dataclass
class CorrelationState:
    entities: dict[str, CorrelatedEntity] = field(default_factory=dict)
    track_to_entity: dict[str, str] = field(default_factory=dict)
    events: list[CorrelationEvent] = field(default_factory=list)
    cues: list[dict[str, Any]] = field(default_factory=list)


class CorrelationEngine:
    """Phase A gating + nearest-neighbor merge (FOLLOW_ON_GULF_WAR §4)."""

    def __init__(self, correlation_defaults: dict[str, Any] | None = None) -> None:
        self._corr = correlation_defaults or {}
        self.state = CorrelationState()

    def ingest_raw_track(self, tr: RawTrackUpdate) -> tuple[CorrelatedEntity, CorrelationEvent | None]:
        gate = float(self._corr.get("positionGateNm", 5.0))
        if tr.domain == "SURFACE":
            gate = float(self._corr.get("surfaceGateNm", 2.0))
        merge_threshold = float(self._corr.get("mergeThreshold", 8.0))
        spawn_threshold = float(self._corr.get("spawnThreshold", 12.0))

        best_id = None
        best_score = spawn_threshold
        for eid, ent in self.state.entities.items():
            if ent.domain != tr.domain and tr.domain != "GROUND":
                continue
            d = haversine_nm(tr.latitude, tr.longitude, ent.latitude, ent.longitude)
            score = d
            if tr.affiliation == ent.affiliation == "OPFOR":
                score *= 0.8
            if tr.source_feed == "LINK16" and tr.iff_mode == "HOSTILE":
                score *= 0.7
            if tr.track_id in ent.contributor_track_ids:
                score = 0.0
            if d <= gate and score < best_score:
                best_score = score
                best_id = eid

        if best_id and best_score < merge_threshold:
            ent = self.state.entities[best_id]
            ent.latitude = (ent.latitude + tr.latitude) / 2
            ent.longitude = (ent.longitude + tr.longitude) / 2
            if tr.track_id not in ent.contributor_track_ids:
                ent.contributor_track_ids.append(tr.track_id)
            ent.confidence = min(0.99, ent.confidence + 0.05)
            if tr.platform_type:
                ent.platform_type = tr.platform_type
            self.state.entities[best_id] = ent
            self.state.track_to_entity[tr.track_id] = best_id
            ev = CorrelationEvent("MERGE", tr.track_id, best_id, best_score, tr.source_feed)
            self.state.events.append(ev)
            return ent, ev

        eid = tr.track_id.replace("L16-TN-", "ENT-").replace("BW-", "ENT-").replace("AIS-", "ENT-").replace("MTI-", "")
        if tr.affiliation == "OPFOR" and tr.domain == "AIR":
            eid = f"ENT-AIR-{len(self.state.entities) + 1:03d}"
        ent = CorrelatedEntity(
            entity_id=eid,
            latitude=tr.latitude,
            longitude=tr.longitude,
            domain=tr.domain,
            affiliation=tr.affiliation,
            platform_type=tr.platform_type,
            confidence=tr.track_quality,
            contributor_track_ids=[tr.track_id],
        )
        self.state.entities[eid] = ent
        self.state.track_to_entity[tr.track_id] = eid
        ev = CorrelationEvent("SPAWN", tr.track_id, eid, spawn_threshold, tr.source_feed)
        self.state.events.append(ev)
        return ent, ev

    def ingest_signal(self, sig: SignalReport) -> CorrelatedEntity | None:
        cue = {
            "report_id": sig.report_id,
            "latitude": sig.latitude,
            "longitude": sig.longitude,
            "confidence": sig.confidence,
            "target_entity_id": sig.target_entity_id,
        }
        self.state.cues.append(cue)
        if len(self.state.cues) > 20:
            self.state.cues.pop(0)

        assoc_nm = float(self._corr.get("signalCueAssociationNm", 3.0))
        for eid, ent in list(self.state.entities.items()):
            if point_in_ellipse_nm(
                ent.latitude,
                ent.longitude,
                sig.latitude,
                sig.longitude,
                max(sig.semi_major_nm, assoc_nm),
                max(sig.semi_minor_nm, assoc_nm * 0.6),
                sig.orientation_deg,
            ):
                ent.contributor_signal_ids = list(set(ent.contributor_signal_ids + [sig.report_id]))
                ent.confidence = min(0.99, ent.confidence + 0.1)
                self.state.entities[eid] = ent
                self.state.events.append(
                    CorrelationEvent("CUE_ASSOC", sig.report_id, eid, 1.0 - sig.confidence, sig.source_feed)
                )
                return ent

        if sig.target_entity_id:
            ent = CorrelatedEntity(
                entity_id=sig.target_entity_id,
                latitude=sig.latitude,
                longitude=sig.longitude,
                domain="GROUND",
                affiliation="OPFOR",
                platform_type=sig.emitter_or_target_type,
                confidence=sig.confidence,
                contributor_signal_ids=[sig.report_id],
            )
            self.state.entities[ent.entity_id] = ent
            self.state.events.append(
                CorrelationEvent("CUE_SPAWN", sig.report_id, ent.entity_id, 1.0 - sig.confidence, sig.source_feed)
            )
            return ent
        return None

    @staticmethod
    def correlated_xml(ent: CorrelatedEntity) -> str:
        return build_correlated_entity_xml(ent)

    @staticmethod
    def event_xml(ev: CorrelationEvent) -> str:
        return build_correlation_event_xml(ev)
