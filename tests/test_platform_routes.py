"""Coalition platform route motion."""

from __future__ import annotations

import unittest

from uci_common.platform_routes import advance_coalition_platform, init_platform_position
from uci_common.scenario import load_scenario


class PlatformRouteTests(unittest.TestCase):
    def test_fleet_has_at_least_twelve_platforms(self) -> None:
        sc = load_scenario()
        self.assertGreaterEqual(len(sc["coalitionPlatforms"]), 12)

    def test_orbit_route_moves_position(self) -> None:
        plat = {
            "platformId": "COAL-TEST-01",
            "route": {
                "pattern": "orbit",
                "centerLat": 30.0,
                "centerLon": 48.0,
                "radiusNm": 50,
                "altitudeFeet": 25000,
            },
        }
        pos = init_platform_position(plat)
        lat0 = pos["lat"]
        lon0 = pos["lon"]
        advance_coalition_platform(plat, pos, 10.0, 2.0)
        advance_coalition_platform(plat, pos, 20.0, 2.0)
        moved = abs(pos["lat"] - lat0) > 1e-4 or abs(pos["lon"] - lon0) > 1e-4
        self.assertTrue(moved)


if __name__ == "__main__":
    unittest.main()
