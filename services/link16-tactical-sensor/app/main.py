"""Link-16 tactical sensor sim — publishes uci.raw.track (sourceFeed=LINK16)."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from uci_common.gulfwar_sim.feeds import link16_track, raw_track_xml
from uci_common.gulfwar_sim.sensor_runtime import SensorSimRuntime
from uci_common.topics import TOPIC_RAW_TRACK

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("link16-tactical-sensor")

FEED_ID = "LINK16-TACTICAL"
DEFAULT_TARGETS = ["IRQ-MIG29-01", "IRQ-MIG23-01", "COAL-F15C-01", "COAL-F15C-02", "COAL-F16C-01"]

app = FastAPI(title="Link-16 Tactical Sensor", version="0.1.0")
runtime = SensorSimRuntime(feed_ids={FEED_ID})
_published = 0


def _on_clock(_sim: float) -> None:
    global _published
    if not runtime.feed_active(FEED_ID):
        return
    targets = runtime.scenario.get("sensorFeeds", [])
    pids = DEFAULT_TARGETS
    for f in targets:
        if f.get("feedId") == FEED_ID:
            pids = f.get("targets", DEFAULT_TARGETS)
            break
    for pid in pids:
        tr = link16_track(pid, runtime.positions)
        runtime.bus.publish(TOPIC_RAW_TRACK, raw_track_xml(tr))
        _published += 1


runtime.on_clock(_on_clock)


@app.on_event("startup")
def startup() -> None:
    runtime.start()
    logger.info("Link-16 sensor listening for %s activation", FEED_ID)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "link16-tactical-sensor",
        "feed_active": runtime.feed_active(FEED_ID),
        "published": _published,
        "sim_minutes": runtime.sim_minutes,
    }
