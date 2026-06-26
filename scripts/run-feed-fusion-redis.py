#!/usr/bin/env python3
"""Publish feed-fusion / Retribution sensed data to Redis for microservices stack."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "uci_common" / "src"))
sys.path.insert(0, str(ROOT / "packages" / "oms_uci_sim" / "src"))

from uci_common.bus import RedisBus  # noqa: E402

from oms_uci_sim.bus_publisher import publish_fixture_to_bus, publish_sensed_feeds  # noqa: E402
from oms_uci_sim.config import FeedConfig  # noqa: E402
from oms_uci_sim.demo import load_feed_fusion_fixture  # noqa: E402
from oms_uci_sim.feed_simulator import FeedSimulator  # noqa: E402
from oms_uci_sim.ground_truth import GroundTruthProvider  # noqa: E402
from oms_uci_sim.retribution_loader import RetributionLoader  # noqa: E402
from uci_common.gulfwar_sim.feeds import platform_status  # noqa: E402
from uci_common.gw_messages import PlatformStatusReport  # noqa: E402


def publish_retribution_tick(bus: RedisBus, sim_minutes: float, campaign_path: Path) -> dict[str, int]:
    loader = RetributionLoader.from_file(campaign_path)
    truth = GroundTruthProvider(loader)
    sim = FeedSimulator(loader, awacs=FeedConfig(detection_probability=0.95), seed=1991)
    truths = truth.all_positions(sim_minutes)
    active = {f.get("feedId", "") for f in loader.feed_configs() if f.get("feedId")}
    tracks, observations = sim.generate_tick(truths, active)
    platform_reports: list[PlatformStatusReport] = []
    positions = truth.positions_dict(sim_minutes)
    for flight in loader.campaign.get("flights", []):
        if flight.get("affiliation") != "COALITION":
            continue
        pid = flight["id"]
        if pid not in positions:
            continue
        meta = platform_status(flight, positions, sim_minutes)
        platform_reports.append(PlatformStatusReport(**meta))
    return publish_sensed_feeds(bus, tracks, observations, platform_reports)


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish OMS-UCI-SIM feeds to Redis")
    parser.add_argument("--mode", choices=("fixture", "retribution"), default="fixture")
    parser.add_argument("--fixture", default=str(ROOT / "fixtures" / "oms_uci_sim" / "feed_fusion_demo.json"))
    parser.add_argument("--campaign", default=str(ROOT / "fixtures" / "scenarios" / "gulf_war_retribution.json"))
    parser.add_argument("--sim-minutes", type=float, default=15.0)
    parser.add_argument("--watch", action="store_true", help="Republish retribution tick every 5s")
    args = parser.parse_args()

    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    bus = RedisBus(redis_url)
    print(f"Redis: {redis_url}")

    if args.mode == "fixture":
        fixture = load_feed_fusion_fixture(args.fixture)
        pipeline = publish_fixture_to_bus(bus, fixture)
        snap = pipeline.snapshot()
        print(f"Published fixture batch: {snap.entity_count} entities, feeds={snap.feeds_seen}")
        print(f"Platform links: {snap.platform_links}")
        return 0

    if args.watch:
        while True:
            counts = publish_retribution_tick(bus, args.sim_minutes, Path(args.campaign))
            print(f"T+{args.sim_minutes} published: {counts}")
            time.sleep(5.0)
    counts = publish_retribution_tick(bus, args.sim_minutes, Path(args.campaign))
    print(f"Retribution T+{args.sim_minutes}: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
