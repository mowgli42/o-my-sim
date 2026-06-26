"""Feed fusion pipeline — multi-source ingest, correlate, OMS platform link."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from oms_uci_sim.demo import load_feed_fusion_fixture, run_feed_fusion_fixture
from oms_uci_sim.feed_fusion import FeedFusionPipeline
from oms_uci_sim.models import SensedTrack, SensorObservation
from oms_uci_sim.platform_registry import PlatformRegistry
from uci_common.gw_messages import PlatformStatusReport
from uci_common.topics import (
    TOPIC_CORRELATED,
    TOPIC_CORRELATION_EVENT,
    TOPIC_RAW_TRACK,
    TOPIC_SIGNAL_REPORT,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "oms_uci_sim" / "feed_fusion_demo.json"
GOLDEN = Path(__file__).resolve().parents[1] / "fixtures" / "golden" / "feed_fusion_multisource_sequence.json"
FLEET = Path(__file__).resolve().parents[1] / "fixtures" / "scenarios" / "coalition_fleet_addon.json"


class FeedFusionPipelineTests(unittest.TestCase):
    def test_link16_awacs_merge_in_pipeline(self) -> None:
        pipeline = FeedFusionPipeline(
            correlation_defaults={
                "positionGateNm": 5.0,
                "mergeThreshold": 8.0,
                "spawnThreshold": 12.0,
            }
        )
        pipeline.ingest_sensed_track(
            SensedTrack(
                track_id="L16-TN-01",
                source_feed="LINK16",
                latitude=29.5,
                longitude=47.5,
                domain="AIR",
                affiliation="OPFOR",
                platform_type="MiG-29",
            )
        )
        pipeline.ingest_sensed_track(
            SensedTrack(
                track_id="BW-IRQ-MIG29-01",
                source_feed="AWACS",
                latitude=29.51,
                longitude=47.49,
                domain="AIR",
                affiliation="OPFOR",
                platform_type="MiG-29",
            )
        )
        snap = pipeline.snapshot()
        self.assertEqual(snap.entity_count, 1)
        ent = next(iter(snap.entities.values()))
        self.assertEqual(len(ent.contributor_track_ids), 2)
        event_types = {ev.event_type for ev in snap.correlation_events}
        self.assertIn("SPAWN", event_types)
        self.assertIn("MERGE", event_types)

    def test_sat_cue_associates_with_mti_entity(self) -> None:
        pipeline = FeedFusionPipeline(
            correlation_defaults={"signalCueAssociationNm": 3.0, "spawnThreshold": 12.0, "mergeThreshold": 8.0}
        )
        pipeline.ingest_sensed_track(
            SensedTrack(
                track_id="MTI-HVT-SCUD-01",
                source_feed="MTI",
                latitude=29.1,
                longitude=48.1,
                domain="GROUND",
                affiliation="OPFOR",
                platform_type="SCUD_LAUNCHER",
            )
        )
        pipeline.ingest_observation(
            SensorObservation(
                observation_id="SAT-SIGINT-SCUD-01",
                source_feed="SAT_SIGINT",
                observation_type="SIGNAL_CUE",
                latitude=29.1,
                longitude=48.1,
                confidence=0.78,
                target_entity_id="HVT-SCUD-01",
            )
        )
        snap = pipeline.snapshot()
        scud = next(e for e in snap.entities.values() if "SCUD" in e.platform_type or e.domain == "GROUND")
        self.assertIn("SAT-SIGINT-SCUD-01", scud.contributor_signal_ids)

    def test_coalition_track_links_to_oms_platform(self) -> None:
        registry = PlatformRegistry.from_json_file(FLEET)
        pipeline = FeedFusionPipeline(
            correlation_defaults={"positionGateNm": 5.0, "mergeThreshold": 8.0, "spawnThreshold": 12.0},
            platform_registry=registry,
            platform_link_gate_nm=5.0,
        )
        pipeline.ingest_platform_status(
            PlatformStatusReport(
                platform_id="COAL-F15C-03",
                callsign="EAGLE03",
                platform_type="F-15C",
                latitude=28.8,
                longitude=48.8,
                fuel_percent=74.0,
                weapons_remaining=4,
                readiness="GREEN",
            )
        )
        pipeline.ingest_sensed_track(
            SensedTrack(
                track_id="L16-COAL-F15-03",
                source_feed="LINK16",
                latitude=28.81,
                longitude=48.79,
                domain="AIR",
                affiliation="COALITION",
                callsign="EAGLE03",
                platform_type="F-15C",
            )
        )
        snap = pipeline.snapshot()
        self.assertGreaterEqual(len(snap.platform_links), 1)
        self.assertTrue(any(pid == "COAL-F15C-03" for pid in snap.platform_links.values()))

    def test_demo_fixture_expectations(self) -> None:
        data = load_feed_fusion_fixture(FIXTURE)
        pipeline = run_feed_fusion_fixture(data)
        snap = pipeline.snapshot()
        expect = data["expect"]
        self.assertGreaterEqual(snap.entity_count, expect["min_entities"])
        for feed in expect["feeds"]:
            self.assertIn(feed, snap.feeds_seen)
        if expect.get("merged_opfor_air"):
            air_opfor = [e for e in snap.entities.values() if e.domain == "AIR" and e.affiliation == "OPFOR"]
            self.assertTrue(any(len(e.contributor_track_ids) >= 2 for e in air_opfor))
        event_types = {ev.event_type for ev in snap.correlation_events}
        for et in expect["correlation_event_types"]:
            self.assertIn(et, event_types)


class FeedFusionInterfaceTests(unittest.TestCase):
    def test_published_messages_roundtrip_on_uci_topics(self) -> None:
        data = load_feed_fusion_fixture(FIXTURE)
        pipeline = run_feed_fusion_fixture(data)
        pipeline.snapshot()
        interfaces = pipeline.verify_message_interfaces()
        self.assertGreater(interfaces.get(TOPIC_RAW_TRACK, 0), 0)
        self.assertGreater(interfaces.get(TOPIC_SIGNAL_REPORT, 0), 0)
        self.assertGreater(interfaces.get(TOPIC_CORRELATED, 0), 0)
        self.assertGreater(interfaces.get(TOPIC_CORRELATION_EVENT, 0), 0)

    def test_golden_feed_fusion_sequence(self) -> None:
        golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
        fixture_path = Path(__file__).resolve().parents[1] / golden["fixture"]
        data = load_feed_fusion_fixture(fixture_path)
        pipeline = run_feed_fusion_fixture(data)
        snap = pipeline.snapshot()
        expect = golden["expect"]
        self.assertGreaterEqual(snap.entity_count, expect["min_entities"])
        self.assertGreaterEqual(len(snap.correlation_events), expect["min_correlation_events"])
        self.assertEqual(snap.feeds_seen, expect["feeds_seen"])
        if expect.get("has_platform_link"):
            self.assertGreater(len(snap.platform_links), 0)
        interfaces = pipeline.verify_message_interfaces()
        for topic in expect["interface_topics"]:
            self.assertGreater(interfaces.get(topic, 0), 0, msg=f"missing interface checks for {topic}")


if __name__ == "__main__":
    unittest.main()
