"""Platform status UCI XML with OMS subsystems."""

from __future__ import annotations

import unittest

from uci_common.gw_messages import PlatformStatusReport, build_platform_status_xml, parse_platform_status_xml


class PlatformStatusSubsystemTests(unittest.TestCase):
    def test_subsystems_roundtrip(self) -> None:
        ps = PlatformStatusReport(
            platform_id="COAL-B52-01",
            callsign="BUFF01",
            platform_type="B-52H",
            latitude=29.5,
            longitude=47.0,
            fuel_percent=80.0,
            weapons_remaining=12,
            active_task_count=1,
            readiness="BLUE",
            operational_role="STRATEGIC_BOMB",
            route_name="HEAVY_STRIKE_ORBIT",
            active_task_id="TSK-ABC123",
            subsystems={"radar": "ONLINE", "weapons": "READY", "datalink": "ONLINE"},
        )
        xml = build_platform_status_xml(ps)
        back = parse_platform_status_xml(xml)
        self.assertEqual(back.platform_id, "COAL-B52-01")
        self.assertEqual(back.route_name, "HEAVY_STRIKE_ORBIT")
        self.assertEqual(back.active_task_id, "TSK-ABC123")
        self.assertEqual(back.subsystems.get("weapons"), "READY")


if __name__ == "__main__":
    unittest.main()
