#!/usr/bin/env python3
"""Run feed-fusion demo for stakeholder review (multi-feed → correlate → OMS link)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "uci_common" / "src"))
sys.path.insert(0, str(ROOT / "packages" / "oms_uci_sim" / "src"))

from oms_uci_sim.demo import load_feed_fusion_fixture, run_feed_fusion_fixture  # noqa: E402


def main() -> int:
    fixture = ROOT / "fixtures" / "oms_uci_sim" / "feed_fusion_demo.json"
    data = load_feed_fusion_fixture(fixture)
    pipeline = run_feed_fusion_fixture(data)
    snap = pipeline.snapshot()
    interfaces = pipeline.verify_message_interfaces()

    print("=" * 60)
    print("o-my-sim Feed Fusion Demo — external feeds + OMS platform data")
    print("=" * 60)
    print(f"Scenario:     {data.get('scenario_id')}")
    print(f"Sim time:     {snap.sim_time_min} min")
    print(f"Feeds:        {', '.join(snap.feeds_seen)}")
    print(f"Entities:     {snap.entity_count}")
    print(f"Corr events:  {len(snap.correlation_events)}")
    print(f"Platform links: {len(snap.platform_links)}")
    print()
    print("Fused entities:")
    for eid, ent in snap.entities.items():
        plat = snap.platform_links.get(eid, "—")
        tracks = ",".join(ent.contributor_track_ids)
        signals = ",".join(ent.contributor_signal_ids) or "—"
        print(f"  {eid:20} {ent.affiliation:10} {ent.domain:8} conf={ent.confidence:.2f} plat={plat}")
        print(f"    tracks=[{tracks}] signals=[{signals}]")
    print()
    print("Correlation timeline:")
    for ev in snap.correlation_events:
        print(f"  {ev.event_type:10} {ev.source_feed:12} {ev.track_id} → {ev.entity_id} (score={ev.score:.2f})")
    print()
    print("OMS platform context:")
    for row in snap.platform_context:
        print(f"  {row['entity_id']} → {row['platform_id']} ({row['callsign']}) readiness={row['readiness']}")
    print()
    print("UCI bus interface checks (XML round-trip):")
    for topic, count in sorted(interfaces.items()):
        print(f"  {topic}: {count} OK")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
