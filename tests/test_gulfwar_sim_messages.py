"""Gulf War scenario control message XML round-trip tests."""

from __future__ import annotations

import unittest

from uci_common.gulfwar_sim.messages import (
    ScenarioClockMsg,
    ScenarioEventMsg,
    build_scenario_clock_xml,
    build_scenario_event_xml,
    parse_scenario_clock_xml,
    parse_scenario_event_xml,
)
from uci_common.gulfwar_sim.validate import validate_scenario_clock_xml, validate_scenario_event_xml


class GulfWarSimMessageTests(unittest.TestCase):
    def test_scenario_clock_roundtrip(self) -> None:
        clock = ScenarioClockMsg(sim_minutes=12.5, scenario_id="OMY-GW-1991-01")
        xml = build_scenario_clock_xml(clock)
        self.assertEqual(validate_scenario_clock_xml(xml), [])
        parsed = parse_scenario_clock_xml(xml)
        self.assertAlmostEqual(parsed.sim_minutes, 12.5)
        self.assertEqual(parsed.scenario_id, "OMY-GW-1991-01")

    def test_scenario_event_roundtrip(self) -> None:
        ev = ScenarioEventMsg(
            event_type="INJECT_RAW_TRACKS",
            sim_minutes=3.0,
            feed_id="LINK16-TACTICAL",
            narrative="Link-16 picture live",
        )
        xml = build_scenario_event_xml(ev)
        self.assertEqual(validate_scenario_event_xml(xml), [])
        parsed = parse_scenario_event_xml(xml)
        self.assertEqual(parsed.event_type, "INJECT_RAW_TRACKS")
        self.assertEqual(parsed.feed_id, "LINK16-TACTICAL")


if __name__ == "__main__":
    unittest.main()
