"""Unit tests for oms_uci_sim UCI mappers."""

from __future__ import annotations

import unittest

from oms_uci_sim.mappers import observation_to_signal, sensed_track_to_raw
from oms_uci_sim.models import SensedTrack, SensorObservation
from uci_common.gw_messages import parse_raw_track_xml, parse_signal_report_xml, build_raw_track_xml, build_signal_report_xml


class OmsUciSimMapperTests(unittest.TestCase):
    def test_sensed_track_maps_to_raw_track_xml_roundtrip(self) -> None:
        track = SensedTrack(
            track_id="L16-TN-99",
            source_feed="LINK16",
            domain="AIR",
            latitude=29.5,
            longitude=47.5,
            affiliation="OPFOR",
            platform_type="MiG-29",
            track_quality=0.9,
        )
        raw = sensed_track_to_raw(track)
        self.assertEqual(raw.iff_mode, "HOSTILE")
        xml = build_raw_track_xml(raw)
        parsed = parse_raw_track_xml(xml)
        self.assertEqual(parsed.track_id, "L16-TN-99")
        self.assertEqual(parsed.source_feed, "LINK16")

    def test_observation_maps_to_signal_xml_roundtrip(self) -> None:
        obs = SensorObservation(
            observation_id="SAT-01",
            source_feed="SAT_SIGINT",
            observation_type="SIGNAL_CUE",
            latitude=29.1,
            longitude=48.1,
            confidence=0.8,
            target_entity_id="HVT-SCUD-01",
        )
        sig = observation_to_signal(obs)
        xml = build_signal_report_xml(sig)
        parsed = parse_signal_report_xml(xml)
        self.assertEqual(parsed.report_id, "SAT-01")
        self.assertEqual(parsed.target_entity_id, "HVT-SCUD-01")


if __name__ == "__main__":
    unittest.main()
