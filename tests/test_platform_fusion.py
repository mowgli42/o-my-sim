"""Platform fusion linking for OMS battlespace display."""

from __future__ import annotations

import unittest

from uci_common.gw_messages import CorrelatedEntity, PlatformStatusReport, RawTrackUpdate
from uci_common.platform_fusion import build_platform_context, link_entities_to_platforms


class PlatformFusionTests(unittest.TestCase):
    def test_link_coalition_by_callsign(self) -> None:
        ent = CorrelatedEntity(
            entity_id="ENT-COAL-01",
            latitude=28.81,
            longitude=48.79,
            domain="AIR",
            affiliation="COALITION",
            platform_type="F-15C",
            confidence=0.9,
            contributor_track_ids=["L16-COAL-01"],
        )
        ps = PlatformStatusReport(
            platform_id="COAL-F15C-03",
            callsign="EAGLE03",
            platform_type="F-15C",
            latitude=28.8,
            longitude=48.8,
            fuel_percent=74.0,
            weapons_remaining=4,
        )
        tr = RawTrackUpdate(
            track_id="L16-COAL-01",
            source_feed="LINK16",
            latitude=28.81,
            longitude=48.79,
            affiliation="COALITION",
            callsign="EAGLE03",
        )
        links = link_entities_to_platforms(
            {"ENT-COAL-01": ent},
            {"COAL-F15C-03": ps},
            track_by_id={"L16-COAL-01": tr},
        )
        self.assertEqual(links["ENT-COAL-01"], "COAL-F15C-03")
        ctx = build_platform_context(links, {"COAL-F15C-03": ps})
        self.assertEqual(ctx[0]["callsign"], "EAGLE03")
        self.assertEqual(ctx[0]["readiness"], "GREEN")


if __name__ == "__main__":
    unittest.main()
