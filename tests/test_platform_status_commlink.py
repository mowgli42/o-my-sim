import unittest

from uci_common.gulfwar_sim.feeds import comm_degraded_readiness, merge_comm_subsystems, platform_status


class PlatformStatusCommlinkTests(unittest.TestCase):
    def test_merge_comm_subsystems(self) -> None:
        base = {"radar": "ONLINE", "datalink": "ONLINE"}
        comm = {"satcom:res-iridium-lband": "METERED_ACTIVE"}
        merged = merge_comm_subsystems(base, comm)
        self.assertEqual(merged["radar"], "ONLINE")
        self.assertEqual(merged["satcom:res-iridium-lband"], "METERED_ACTIVE")

    def test_comm_unavailable_elevates_readiness(self) -> None:
        subs = {
            "radar": "ONLINE",
            "satcom:res-iridium-lband": "UNAVAILABLE",
        }
        self.assertEqual(comm_degraded_readiness(subs, "GREEN"), "YELLOW")

    def test_platform_status_includes_comm_subsystems(self) -> None:
        plat = {
            "platformId": "COAL-F15C-01",
            "callsign": "EAGLE01",
            "type": "F-15C",
            "role": "CAP",
            "initialFuelPercent": 80,
            "weaponsRemaining": 4,
        }
        meta = platform_status(
            plat,
            {"COAL-F15C-01": {"lat": 26.0, "lon": 50.0}},
            sim_minutes=0,
            comm_subsystems={"satcom:res-iridium-lband": "RESERVED"},
        )
        self.assertIn("satcom:res-iridium-lband", meta["subsystems"])
        self.assertEqual(meta["subsystems"]["satcom:res-iridium-lband"], "RESERVED")


if __name__ == "__main__":
    unittest.main()
