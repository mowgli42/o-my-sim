"""GulfWarEngine platform_context in snapshot."""

from __future__ import annotations

import unittest

from uci_common.gulfwar_engine import GulfWarEngine
from uci_common.gw_messages import CorrelatedEntity, PlatformStatusReport, RawTrackUpdate


class EnginePlatformContextTests(unittest.TestCase):
    def test_snapshot_includes_platform_context(self) -> None:
        engine = GulfWarEngine(publish=lambda *_: None)
        engine._external_processing = True
        engine.reset()
        engine.ingest_platform_status_bus(
            PlatformStatusReport(
                platform_id="COAL-F15C-03",
                callsign="EAGLE03",
                platform_type="F-15C",
                latitude=28.8,
                longitude=48.8,
                fuel_percent=74.0,
                weapons_remaining=4,
                readiness="GREEN",
            )
        )
        engine.ingest_correlated_entity(
            CorrelatedEntity(
                entity_id="L16-COAL-F15-03",
                latitude=28.81,
                longitude=48.79,
                domain="AIR",
                affiliation="COALITION",
                platform_type="F-15C",
                confidence=0.95,
                contributor_track_ids=["L16-COAL-F15-03"],
            )
        )
        tr = RawTrackUpdate(
            track_id="L16-COAL-F15-03",
            source_feed="LINK16",
            latitude=28.81,
            longitude=48.79,
            affiliation="COALITION",
            callsign="EAGLE03",
            platform_type="F-15C",
        )
        engine.ingest_raw_track_bus_display(tr)
        snap = engine.snapshot()
        self.assertGreater(len(snap.platform_context), 0)
        self.assertEqual(snap.platform_context[0]["platform_id"], "COAL-F15C-03")
        ent = next(e for e in snap.entities if e["entity_id"] == "L16-COAL-F15-03")
        self.assertEqual(ent.get("platform_id"), "COAL-F15C-03")


if __name__ == "__main__":
    unittest.main()
