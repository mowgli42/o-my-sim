"""Multi-feed ingestion, correlation, and OMS platform fusion pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from uci_common.correlation import CorrelationEngine
from uci_common.gw_messages import (
    CorrelatedEntity,
    CorrelationEvent,
    PlatformStatusReport,
    RawTrackUpdate,
    SignalReport,
    build_correlated_entity_xml,
    build_correlation_event_xml,
    build_platform_status_xml,
    build_raw_track_xml,
    build_signal_report_xml,
    parse_correlated_entity_xml,
    parse_correlation_event_xml,
    parse_platform_status_xml,
    parse_raw_track_xml,
    parse_signal_report_xml,
)
from uci_common.topics import (
    TOPIC_CORRELATED,
    TOPIC_CORRELATION_EVENT,
    TOPIC_PLATFORM_STATUS,
    TOPIC_RAW_TRACK,
    TOPIC_SIGNAL_REPORT,
)
from uci_common.view_models import build_fusion_rows

from oms_uci_sim.mappers import observation_to_signal, sensed_track_to_raw
from oms_uci_sim.models import SensedTrack, SensorObservation
from oms_uci_sim.platform_linker import enrich_platform_context, link_entities_to_oms_platforms as link_entities_to_platforms
from oms_uci_sim.platform_registry import PlatformRegistry


@dataclass
class FeedIngestSummary:
    source_feed: str
    tracks_ingested: int = 0
    observations_ingested: int = 0


@dataclass
class FusedBattlespaceSnapshot:
    sim_time_min: float
    entities: dict[str, CorrelatedEntity]
    correlation_events: list[CorrelationEvent]
    platform_links: dict[str, str]
    platform_context: list[dict[str, object]]
    feed_summaries: list[FeedIngestSummary]
    fusion_rows: list[dict[str, Any]] = field(default_factory=list)
    raw_tracks: list[dict[str, Any]] = field(default_factory=list)
    cues: list[dict[str, Any]] = field(default_factory=list)

    @property
    def entity_count(self) -> int:
        return len(self.entities)

    @property
    def feeds_seen(self) -> list[str]:
        return sorted({s.source_feed for s in self.feed_summaries if s.tracks_ingested or s.observations_ingested})


class FeedFusionPipeline:
    """Ingest external sensed feeds, fuse via CorrelationEngine, link to OMS platforms."""

    def __init__(
        self,
        *,
        correlation_defaults: dict[str, Any] | None = None,
        platform_registry: PlatformRegistry | None = None,
        platform_link_gate_nm: float = 4.0,
    ) -> None:
        self._engine = CorrelationEngine(correlation_defaults)
        self._registry = platform_registry or PlatformRegistry()
        self._platform_link_gate_nm = platform_link_gate_nm
        self._sim_time_min = 0.0
        self._feed_counts: dict[str, FeedIngestSummary] = {}
        self._raw_track_buffer: list[dict[str, Any]] = []
        self._raw_tracks_by_id: dict[str, RawTrackUpdate] = {}
        self._published: list[tuple[str, str]] = []

    @property
    def correlation_engine(self) -> CorrelationEngine:
        return self._engine

    @property
    def platform_registry(self) -> PlatformRegistry:
        return self._registry

    def set_sim_time(self, sim_time_min: float) -> None:
        self._sim_time_min = sim_time_min

    def ingest_platform_status(self, status: PlatformStatusReport) -> None:
        self._registry.register_status(status)

    def ingest_raw_track(self, tr: RawTrackUpdate) -> tuple[CorrelatedEntity, CorrelationEvent | None]:
        feed = tr.source_feed or "UNKNOWN"
        summary = self._feed_counts.setdefault(feed, FeedIngestSummary(source_feed=feed))
        summary.tracks_ingested += 1
        self._raw_tracks_by_id[tr.track_id] = tr
        ent, ev = self._engine.ingest_raw_track(tr)
        self._raw_track_buffer.append(
            {
                "track_id": tr.track_id,
                "source_feed": tr.source_feed,
                "domain": tr.domain,
                "platform_type": tr.platform_type,
                "affiliation": tr.affiliation,
                "track_quality": tr.track_quality,
                "sim_minutes": self._sim_time_min,
                "entity_id": ent.entity_id,
            }
        )
        if len(self._raw_track_buffer) > 500:
            self._raw_track_buffer.pop(0)
        self._published.append((TOPIC_RAW_TRACK, build_raw_track_xml(tr)))
        if ev:
            self._published.append((TOPIC_CORRELATION_EVENT, build_correlation_event_xml(ev)))
        self._published.append((TOPIC_CORRELATED, build_correlated_entity_xml(ent)))
        return ent, ev

    def ingest_sensed_track(self, track: SensedTrack) -> tuple[CorrelatedEntity, CorrelationEvent | None]:
        if track.sim_time_min:
            self._sim_time_min = track.sim_time_min
        return self.ingest_raw_track(sensed_track_to_raw(track))

    def ingest_signal(self, sig: SignalReport) -> CorrelatedEntity | None:
        feed = sig.source_feed or "SAT"
        summary = self._feed_counts.setdefault(feed, FeedIngestSummary(source_feed=feed))
        summary.observations_ingested += 1
        ent = self._engine.ingest_signal(sig)
        self._published.append((TOPIC_SIGNAL_REPORT, build_signal_report_xml(sig)))
        if self._engine.state.events:
            self._published.append(
                (TOPIC_CORRELATION_EVENT, build_correlation_event_xml(self._engine.state.events[-1]))
            )
        if ent:
            self._published.append((TOPIC_CORRELATED, build_correlated_entity_xml(ent)))
        return ent

    def ingest_observation(self, obs: SensorObservation) -> CorrelatedEntity | None:
        if obs.sim_time_min:
            self._sim_time_min = obs.sim_time_min
        return self.ingest_signal(observation_to_signal(obs))

    def snapshot(self) -> FusedBattlespaceSnapshot:
        entities = dict(self._engine.state.entities)
        links = link_entities_to_platforms(
            entities,
            self._registry,
            position_gate_nm=self._platform_link_gate_nm,
            track_by_id=self._raw_tracks_by_id,
        )
        cues = list(self._engine.state.cues)
        for cue in cues:
            cue.setdefault("sim_minutes", self._sim_time_min)
        corr_log = [
            {
                "event_type": ev.event_type,
                "track_id": ev.track_id,
                "entity_id": ev.entity_id,
                "score": ev.score,
                "source_feed": ev.source_feed,
                "sim_minutes": self._sim_time_min,
            }
            for ev in self._engine.state.events
        ]
        entity_dicts = [
            {
                "entity_id": e.entity_id,
                "latitude": e.latitude,
                "longitude": e.longitude,
                "domain": e.domain,
                "affiliation": e.affiliation,
                "platform_type": e.platform_type,
                "confidence": e.confidence,
                "contributor_track_ids": list(e.contributor_track_ids),
                "contributor_signal_ids": list(e.contributor_signal_ids),
                "platform_id": links.get(e.entity_id, ""),
            }
            for e in entities.values()
        ]
        fusion_rows = build_fusion_rows(
            correlation_events=corr_log,
            entities=entity_dicts,
            cues=cues,
            raw_tracks=self._raw_track_buffer,
        )
        return FusedBattlespaceSnapshot(
            sim_time_min=self._sim_time_min,
            entities=entities,
            correlation_events=list(self._engine.state.events),
            platform_links=links,
            platform_context=enrich_platform_context(links, self._registry),
            feed_summaries=list(self._feed_counts.values()),
            fusion_rows=fusion_rows,
            raw_tracks=list(self._raw_track_buffer),
            cues=cues,
        )

    def published_messages(self) -> list[tuple[str, str]]:
        return list(self._published)

    def verify_message_interfaces(self) -> dict[str, int]:
        """Round-trip all published XML on expected topics (interface contract check)."""
        ok: dict[str, int] = {}
        for topic, xml_body in self._published:
            if topic == TOPIC_RAW_TRACK:
                parse_raw_track_xml(xml_body)
            elif topic == TOPIC_SIGNAL_REPORT:
                parse_signal_report_xml(xml_body)
            elif topic == TOPIC_CORRELATED:
                parse_correlated_entity_xml(xml_body)
            elif topic == TOPIC_CORRELATION_EVENT:
                parse_correlation_event_xml(xml_body)
            elif topic == TOPIC_PLATFORM_STATUS:
                parse_platform_status_xml(xml_body)
            else:
                continue
            ok[topic] = ok.get(topic, 0) + 1
        return ok
