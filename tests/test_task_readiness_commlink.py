import unittest

from uci_common.gw_messages import PlatformStatusReport
from uci_common.task_readiness import assess_platform_comm_for_role, assess_task_readiness


class TaskReadinessCommlinkTests(unittest.TestCase):
    def test_strike_blocked_when_satcom_unavailable(self) -> None:
        platform = PlatformStatusReport(
            platform_id="COAL-F15C-01",
            callsign="EAGLE01",
            platform_type="F-15C",
            latitude=26.0,
            longitude=50.0,
            fuel_percent=80,
            weapons_remaining=4,
            subsystems={"satcom:res-iridium-lband": "UNAVAILABLE", "datalink": "ONLINE"},
        )
        reasons = assess_platform_comm_for_role(platform, "STRIKE")
        self.assertIn("comm_unavailable", reasons)

    def test_isr_not_blocked_by_comm(self) -> None:
        platform = PlatformStatusReport(
            platform_id="COAL-E3-01",
            callsign="MAGIC01",
            platform_type="E-3",
            latitude=30.0,
            longitude=48.0,
            fuel_percent=80,
            weapons_remaining=0,
            subsystems={"satcom:res-wgs-x2": "UNAVAILABLE"},
        )
        reasons, actionable = assess_task_readiness(
            task={},
            target_entity_id="HVT-001",
            role="ISR",
            entity=None,
            cues=[],
            platform=platform,
        )
        self.assertTrue(actionable)
        self.assertNotIn("comm_unavailable", reasons)

    def test_strike_assessment_includes_comm_gate(self) -> None:
        platform = PlatformStatusReport(
            platform_id="COAL-F15C-01",
            callsign="EAGLE01",
            platform_type="F-15C",
            latitude=26.0,
            longitude=50.0,
            fuel_percent=80,
            weapons_remaining=4,
            subsystems={"satcom:res-iridium-lband": "UNAVAILABLE"},
        )
        reasons, actionable = assess_task_readiness(
            task={},
            target_entity_id="HVT-001",
            role="STRIKE",
            entity={"confidence": 0.9, "latitude": 29.0, "longitude": 47.0},
            cues=[],
            kill_chain={"phase": "Track"},
            platform=platform,
        )
        self.assertFalse(actionable)
        self.assertIn("comm_unavailable", reasons)


if __name__ == "__main__":
    unittest.main()
