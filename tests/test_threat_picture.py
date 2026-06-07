"""Threat picture builder tests."""

from __future__ import annotations

import unittest

from uci_common.gw_messages import parse_threat_picture_xml
from uci_common.threat_picture import threat_picture_xml


class ThreatPictureTests(unittest.TestCase):
    def test_counts_opfor_by_domain(self) -> None:
        entities = [
            {"affiliation": "OPFOR", "domain": "AIR"},
            {"affiliation": "OPFOR", "domain": "SURFACE"},
            {"affiliation": "COALITION", "domain": "AIR"},
        ]
        xml = threat_picture_xml(entities, cues=[{"id": "c1"}], narrative="test")
        tp = parse_threat_picture_xml(xml)
        self.assertEqual(tp.air_threats, 1)
        self.assertEqual(tp.surface_threats, 1)
        self.assertEqual(tp.active_cues, 1)


if __name__ == "__main__":
    unittest.main()
