"""AWACS tracker sim — air picture on uci.raw.track (sourceFeed=AWACS)."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from uci_common.gulfwar_sim.feeds import awacs_track, raw_track_xml
from uci_common.gulfwar_sim.sensor_runtime import SensorSimRuntime
from uci_common.topics import TOPIC_RAW_TRACK

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("awacs-tracker")

FEED_ID = "AWACS-MAGIC"
DEFAULT_TARGETS = ["IRQ-MIG29-01", "COAL-F15C-02"]

app = FastAPI(title="AWACS Tracker", version="0.1.0")
runtime = SensorSimRuntime(feed_ids={FEED_ID})
_published = 0


def _on_clock(_sim: float) -> None:
    global _published
    if not runtime.feed_active(FEED_ID):
        return
    pids = DEFAULT_TARGETS
    for f in runtime.scenario.get("sensorFeeds", []):
        if f.get("feedId") == FEED_ID:
            pids = f.get("targets", DEFAULT_TARGETS)
            break
    for pid in pids:
        tr = awacs_track(pid, runtime.positions)
        runtime.bus.publish(TOPIC_RAW_TRACK, raw_track_xml(tr))
        _published += 1


runtime.on_clock(_on_clock)


@app.on_event("startup")
def startup() -> None:
    runtime.start()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "awacs-tracker", "feed_active": runtime.feed_active(FEED_ID), "published": _published}
