"""Publish feed-fusion pipeline output to the Redis UCI bus."""

from __future__ import annotations

from typing import Any, Protocol

from uci_common.gw_messages import PlatformStatusReport, build_platform_status_xml
from uci_common.topics import TOPIC_PLATFORM_STATUS

from oms_uci_sim.feed_fusion import FeedFusionPipeline
from oms_uci_sim.mappers import observation_to_signal, sensed_track_to_raw
from oms_uci_sim.models import SensedTrack, SensorObservation


class BusPublisher(Protocol):
    def publish(self, topic: str, xml_body: str) -> None: ...


def publish_pipeline_messages(pipeline: FeedFusionPipeline, bus: BusPublisher) -> dict[str, int]:
    """Publish all messages recorded by the pipeline to the bus."""
    counts: dict[str, int] = {}
    for topic, xml_body in pipeline.published_messages():
        bus.publish(topic, xml_body)
        counts[topic] = counts.get(topic, 0) + 1
    return counts


def publish_sensed_feeds(
    bus: BusPublisher,
    tracks: list[SensedTrack],
    observations: list[SensorObservation],
    platform_status: list[PlatformStatusReport] | None = None,
) -> dict[str, int]:
    """Publish raw sensed feeds for microservice correlator path (no in-process fusion)."""
    from uci_common.gw_messages import build_raw_track_xml, build_signal_report_xml
    from uci_common.topics import TOPIC_RAW_TRACK, TOPIC_SIGNAL_REPORT

    counts: dict[str, int] = {}
    for track in tracks:
        raw = sensed_track_to_raw(track)
        bus.publish(TOPIC_RAW_TRACK, build_raw_track_xml(raw))
        counts[TOPIC_RAW_TRACK] = counts.get(TOPIC_RAW_TRACK, 0) + 1
    for obs in observations:
        sig = observation_to_signal(obs)
        bus.publish(TOPIC_SIGNAL_REPORT, build_signal_report_xml(sig))
        counts[TOPIC_SIGNAL_REPORT] = counts.get(TOPIC_SIGNAL_REPORT, 0) + 1
    for ps in platform_status or []:
        bus.publish(TOPIC_PLATFORM_STATUS, build_platform_status_xml(ps))
        counts[TOPIC_PLATFORM_STATUS] = counts.get(TOPIC_PLATFORM_STATUS, 0) + 1
    return counts


def publish_fixture_to_bus(bus: BusPublisher, fixture: dict[str, Any], *, fleet_path: str | None = None) -> FeedFusionPipeline:
    """Run offline fixture through pipeline and publish all UCI messages."""
    from oms_uci_sim.demo import run_feed_fusion_fixture

    pipeline = run_feed_fusion_fixture(fixture, fleet_path=fleet_path)
    pipeline.snapshot()
    publish_pipeline_messages(pipeline, bus)
    return pipeline
