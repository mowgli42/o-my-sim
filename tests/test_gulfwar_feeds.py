"""Sensor feed generator format validation tests."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from uci_common.gulfwar_sim.feeds import (
    ais_track,
    awacs_track,
    link16_track,
    mti_track,
    raw_track_xml,
    signal_from_cue,
    signal_report_xml,
)
from uci_common.gulfwar_sim.motion import init_positions
from uci_common.gulfwar_sim.validate import validate_raw_track_xml, validate_signal_xml
from uci_common.gw_messages import parse_raw_track_xml, parse_signal_report_xml

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "scenarios" / "gulf_war_1991.json"


class GulfWarFeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.scenario = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.positions = init_positions(cls.scenario)
        cls.hvt = {h["entityId"]: h for h in cls.scenario["highValueTargets"]}

    def test_link16_xml_valid(self) -> None:
        tr = link16_track("IRQ-MIG29-01", self.positions)
        xml = raw_track_xml(tr)
        self.assertEqual(validate_raw_track_xml(xml), [])
        parsed = parse_raw_track_xml(xml)
        self.assertEqual(parsed.source_feed, "LINK16")
        self.assertEqual(parsed.iff_mode, "HOSTILE")

    def test_ais_surface_domain(self) -> None:
        contact = self.scenario["navalContacts"][0]
        tr = ais_track(contact, self.positions)
        xml = raw_track_xml(tr)
        parsed = parse_raw_track_xml(xml)
        self.assertEqual(parsed.domain, "SURFACE")
        self.assertEqual(parsed.source_feed, "AIS")

    def test_awacs_xml_valid(self) -> None:
        tr = awacs_track("COAL-F15C-02", self.positions)
        self.assertEqual(validate_raw_track_xml(raw_track_xml(tr)), [])

    def test_mti_ground_or_surface(self) -> None:
        tr = mti_track("HVT-SCUD-01", self.hvt, self.positions)
        assert tr is not None
        self.assertEqual(tr.source_feed, "MTI")
        self.assertIn(tr.domain, ("GROUND", "SURFACE"))

    def test_sat_cue_signal_xml(self) -> None:
        cue = self.scenario["satelliteCues"][0]
        sig = signal_from_cue(cue)
        xml = signal_report_xml(sig)
        self.assertEqual(validate_signal_xml(xml), [])
        parsed = parse_signal_report_xml(xml)
        self.assertTrue(parsed.source_feed.startswith("SAT"))


if __name__ == "__main__":
    unittest.main()
