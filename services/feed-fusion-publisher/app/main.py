"""OMS-UCI-SIM feed fusion publisher — ground-truth sensed feeds to Redis uci.* topics."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI

from uci_common.bus import RedisBus
from uci_common.gulfwar_sim.feeds import platform_status
from uci_common.gulfwar_sim.messages import parse_scenario_clock_xml, parse_scenario_event_xml
from uci_common.gw_messages import PlatformStatusReport
from uci_common.topics import TOPIC_SCENARIO_CLOCK, TOPIC_SCENARIO_EVENT

from oms_uci_sim.bus_publisher import publish_sensed_feeds
from oms_uci_sim.config import FeedConfig
from oms_uci_sim.feed_simulator import FeedSimulator
from oms_uci_sim.ground_truth import GroundTruthProvider
from oms_uci_sim.retribution_loader import RetributionLoader

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("feed-fusion-publisher")

CAMPAIGN_PATH = os.getenv(
    "RETRIBUTION_CAMPAIGN_PATH",
    "/app/fixtures/scenarios/gulf_war_retribution.json",
)
PUBLISH_MODE = os.getenv("FEED_FUSION_MODE", "retribution")  # retribution | fixture
FIXTURE_PATH = os.getenv("FEED_FUSION_FIXTURE", "/app/fixtures/oms_uci_sim/feed_fusion_demo.json")

app = FastAPI(title="Feed Fusion Publisher", version="0.1.0")
bus = RedisBus()
_loader = RetributionLoader.from_file(CAMPAIGN_PATH)
_ground_truth = GroundTruthProvider(_loader)
_feed_sim = FeedSimulator(_loader, awacs=FeedConfig(detection_probability=0.9), seed=1991)
_active_feeds: set[str] = set()
_published_tracks = 0
_published_obs = 0
_published_platforms = 0
_last_sim = 0.0


def _on_clock(xml_body: str) -> None:
    global _published_tracks, _published_obs, _published_platforms, _last_sim
    clock = parse_scenario_clock_xml(xml_body)
    _last_sim = clock.sim_minutes
    truths = _ground_truth.all_positions(clock.sim_minutes)
    tracks, observations = _feed_sim.generate_tick(truths, _active_feeds)
    platform_reports: list[PlatformStatusReport] = []
    for flight in _loader.campaign.get("flights", []):
        if flight.get("affiliation") != "COALITION":
            continue
        pid = flight["id"]
        pos = _ground_truth.positions_dict(clock.sim_minutes).get(pid)
        if not pos:
            continue
        meta = platform_status(flight, {pid: pos}, clock.sim_minutes)
        platform_reports.append(PlatformStatusReport(**meta))
    counts = publish_sensed_feeds(bus, tracks, observations, platform_reports)
    _published_tracks += counts.get("uci.raw.track", 0)
    _published_obs += counts.get("uci.signal.report", 0)
    _published_platforms += counts.get("uci.platform.status", 0)


def _on_event(xml_body: str) -> None:
    ev = parse_scenario_event_xml(xml_body)
    if ev.event_type in ("INJECT_RAW_TRACKS", "INJECT_SIGNAL_REPORT") and ev.feed_id:
        _active_feeds.add(ev.feed_id)
        logger.info("Feed activated: %s", ev.feed_id)


def _publish_fixture_once() -> None:
    global _published_tracks, _published_obs, _published_platforms
    from oms_uci_sim.bus_publisher import publish_fixture_to_bus
    from oms_uci_sim.demo import load_feed_fusion_fixture

    fixture = load_feed_fusion_fixture(Path(FIXTURE_PATH))
    pipeline = publish_fixture_to_bus(bus, fixture)
    snap = pipeline.snapshot()
    _published_tracks = len(snap.raw_tracks)
    _published_obs = len(snap.cues)
    _published_platforms = len(snap.platform_context)
    logger.info("Fixture batch published: %d tracks", _published_tracks)


@app.on_event("startup")
def startup() -> None:
    if PUBLISH_MODE == "fixture":
        _publish_fixture_once()
        logger.info("Feed fusion publisher started in fixture one-shot mode")
        return
    for feed in _loader.feed_configs():
        fid = feed.get("feedId")
        if fid:
            _active_feeds.add(fid)
    bus.subscribe(TOPIC_SCENARIO_CLOCK, _on_clock)
    bus.subscribe(TOPIC_SCENARIO_EVENT, _on_event)
    logger.info("Feed fusion publisher listening (campaign=%s)", _loader.scenario_id)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "feed-fusion-publisher",
        "mode": PUBLISH_MODE,
        "scenario_id": _loader.scenario_id,
        "active_feeds": sorted(_active_feeds),
        "sim_minutes": _last_sim,
        "published_tracks": _published_tracks,
        "published_observations": _published_obs,
        "published_platform_status": _published_platforms,
    }
