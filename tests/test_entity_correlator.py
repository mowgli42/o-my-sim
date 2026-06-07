"""Entity correlator engine unit tests."""

from __future__ import annotations

import unittest

from uci_common.correlation import CorrelationEngine
from uci_common.gw_messages import RawTrackUpdate, SignalReport, parse_correlated_entity_xml, parse_correlation_event_xml


class EntityCorrelatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = CorrelationEngine(
            {
                "positionGateNm": 5.0,
                "mergeThreshold": 8.0,
                "spawnThreshold": 12.0,
                "signalCueAssociationNm": 3.0,
            }
        )

    def test_spawn_then_merge_link16_awacs(self) -> None:
        tr1 = RawTrackUpdate(
            track_id="L16-TN-01",
            source_feed="LINK16",
            latitude=29.5,
            longitude=47.5,
            domain="AIR",
            affiliation="OPFOR",
            iff_mode="HOSTILE",
            platform_type="MiG-29",
            track_quality=0.9,
        )
        ent1, ev1 = self.engine.ingest_raw_track(tr1)
        self.assertEqual(ev1.event_type if ev1 else "", "SPAWN")

        tr2 = RawTrackUpdate(
            track_id="BW-IRQ-MIG29-01",
            source_feed="AWACS",
            latitude=29.51,
            longitude=47.49,
            domain="AIR",
            affiliation="OPFOR",
            platform_type="MiG-29",
            track_quality=0.85,
        )
        ent2, ev2 = self.engine.ingest_raw_track(tr2)
        self.assertEqual(ent1.entity_id, ent2.entity_id)
        self.assertEqual(ev2.event_type if ev2 else "", "MERGE")

    def test_correlated_xml_roundtrip(self) -> None:
        tr = RawTrackUpdate(
            track_id="MTI-HVT-SCUD-01",
            source_feed="MTI",
            latitude=29.1,
            longitude=48.1,
            domain="GROUND",
            affiliation="OPFOR",
            platform_type="SCUD_LAUNCHER",
        )
        ent, _ = self.engine.ingest_raw_track(tr)
        xml = self.engine.correlated_xml(ent)
        parsed = parse_correlated_entity_xml(xml)
        self.assertEqual(parsed.entity_id, ent.entity_id)
        self.assertIn("MTI-HVT-SCUD-01", parsed.contributor_track_ids)

    def test_signal_cue_association(self) -> None:
        tr = RawTrackUpdate(
            track_id="MTI-HVT-SA6-01",
            source_feed="MTI",
            latitude=29.6,
            longitude=47.5,
            domain="GROUND",
            affiliation="OPFOR",
            platform_type="SAM_SITE",
        )
        self.engine.ingest_raw_track(tr)
        sig = SignalReport(
            report_id="SAT-SIGINT-SA6-01",
            source_feed="SAT_SIGINT",
            report_type="SIGNAL_CUE",
            latitude=29.6,
            longitude=47.5,
            confidence=0.72,
            target_entity_id="HVT-SA6-01",
            semi_major_nm=1.5,
            semi_minor_nm=0.8,
        )
        ent = self.engine.ingest_signal(sig)
        self.assertIsNotNone(ent)
        xml = self.engine.event_xml(self.engine.state.events[-1])
        ev = parse_correlation_event_xml(xml)
        self.assertIn(ev.event_type, ("CUE_ASSOC", "CUE_SPAWN"))


if __name__ == "__main__":
    unittest.main()
