"""Display engine ingests uci.raw.track / uci.signal.report in microservices mode."""

from __future__ import annotations

import os
import threading
import time
import unittest

from uci_common.bus import RedisBus
from uci_common.gulfwar_engine import GulfWarEngine
from uci_common.gw_messages import (
    CorrelatedEntity,
    RawTrackUpdate,
    SignalReport,
    build_correlated_entity_xml,
    build_raw_track_xml,
    build_signal_report_xml,
)
from uci_common.topics import TOPIC_CORRELATED, TOPIC_RAW_TRACK, TOPIC_SIGNAL_REPORT


class ExternalFusionDisplayUnitTests(unittest.TestCase):
    def test_raw_track_and_signal_display_ingest(self) -> None:
        engine = GulfWarEngine(publish=lambda *_: None)
        engine._external_processing = True
        engine.reset()

        tr = RawTrackUpdate(
            track_id="L16-TEST-1",
            source_feed="LINK16",
            domain="AIR",
            latitude=29.5,
            longitude=47.5,
            platform_type="MiG-29",
            affiliation="OPFOR",
            track_quality=0.85,
        )
        engine.ingest_raw_track_bus_display(tr)
        sig = SignalReport(
            report_id="SAT-CUE-TEST",
            source_feed="SAT-IMINT",
            report_type="IMINT",
            latitude=29.1,
            longitude=48.1,
            confidence=0.72,
            emitter_or_target_type="SCUD",
            target_entity_id="HVT-SCUD-01",
            semi_major_nm=2.0,
        )
        engine.ingest_signal_report_bus_display(sig)

        snap = engine.snapshot()
        self.assertTrue(any(r["track_id"] == "L16-TEST-1" for r in snap.raw_tracks))
        self.assertTrue(any(c["report_id"] == "SAT-CUE-TEST" for c in snap.cues))
        fusion_kinds = {r["kind"] for r in snap.fusion_rows}
        self.assertIn("RAW_TRACK", fusion_kinds)
        self.assertTrue(any(r["kind"] == "SIGNAL" for r in snap.fusion_rows))
        self.assertGreater(engine._feed_tick_counts.get("LINK16", 0), 0)
        self.assertGreater(engine._feed_tick_counts.get("SAT", 0), 0)

    def test_correlated_entity_links_raw_track_entity_id(self) -> None:
        engine = GulfWarEngine(publish=lambda *_: None)
        engine._external_processing = True
        engine.reset()
        ent = CorrelatedEntity(
            entity_id="HVT-SA6-01",
            latitude=29.6,
            longitude=47.5,
            domain="GROUND",
            affiliation="OPFOR",
            platform_type="SA-6",
            confidence=0.88,
            contributor_track_ids=["L16-SA6-1"],
        )
        engine.ingest_correlated_entity(ent)
        tr = RawTrackUpdate(
            track_id="L16-SA6-1",
            source_feed="LINK16",
            domain="AIR",
            latitude=29.6,
            longitude=47.5,
            affiliation="OPFOR",
            track_quality=0.8,
        )
        engine.ingest_raw_track_bus_display(tr)
        row = next(r for r in engine.snapshot().raw_tracks if r["track_id"] == "L16-SA6-1")
        self.assertEqual(row["entity_id"], "HVT-SA6-01")


class ExternalFusionDisplayRedisTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("REDIS_URL"), "Set REDIS_URL for integration test")
    def test_bus_raw_and_signal_reach_display_buffers(self) -> None:
        bus = RedisBus()
        engine = GulfWarEngine(publish=bus.publish)
        engine._external_processing = True
        engine.reset()
        engine.wire_bus_handlers(bus)
        time.sleep(0.3)

        tr = RawTrackUpdate(
            track_id="L16-REDIS-1",
            source_feed="AWACS",
            domain="AIR",
            latitude=30.0,
            longitude=48.0,
            affiliation="OPFOR",
            track_quality=0.9,
        )
        bus.publish(TOPIC_RAW_TRACK, build_raw_track_xml(tr))
        sig = SignalReport(
            report_id="SAT-REDIS-1",
            source_feed="SAT-IMINT",
            report_type="IMINT",
            latitude=29.0,
            longitude=48.0,
            confidence=0.8,
            target_entity_id="HVT-SCUD-01",
        )
        bus.publish(TOPIC_SIGNAL_REPORT, build_signal_report_xml(sig))
        ent = CorrelatedEntity(
            entity_id="HVT-SCUD-01",
            latitude=29.0,
            longitude=48.0,
            domain="GROUND",
            affiliation="OPFOR",
            platform_type="SCUD",
            confidence=0.85,
            contributor_track_ids=["L16-REDIS-1"],
        )
        bus.publish(TOPIC_CORRELATED, build_correlated_entity_xml(ent))

        deadline = time.time() + 5.0
        while time.time() < deadline:
            snap = engine.snapshot()
            if any(r.get("track_id") == "L16-REDIS-1" for r in snap.raw_tracks) and any(
                c.get("report_id") == "SAT-REDIS-1" for c in snap.cues
            ):
                break
            time.sleep(0.1)

        snap = engine.snapshot()
        self.assertTrue(any(r.get("track_id") == "L16-REDIS-1" for r in snap.raw_tracks))
        self.assertTrue(any(c.get("report_id") == "SAT-REDIS-1" for c in snap.cues))
        raw_row = next(r for r in snap.raw_tracks if r.get("track_id") == "L16-REDIS-1")
        self.assertEqual(raw_row.get("entity_id"), "HVT-SCUD-01")
        feeds_live = [f for f in snap.feed_status if f.get("tracks_last_tick", 0) > 0]
        self.assertTrue(feeds_live)


if __name__ == "__main__":
    unittest.main()
