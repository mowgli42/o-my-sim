"""Ground MTI sensor sim — slow movers on uci.raw.track."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from uci_common.gulfwar_sim.feeds import mti_track, raw_track_xml
from uci_common.gulfwar_sim.sensor_runtime import SensorSimRuntime
from uci_common.topics import TOPIC_RAW_TRACK

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mti-sensor")

FEED_ID = "MTI-KUWAIT"
DEFAULT_TARGETS = ["HVT-SCUD-01", "HVT-ARMOR-01", "HVT-NAV-01"]

app = FastAPI(title="MTI Sensor", version="0.1.0")
runtime = SensorSimRuntime(feed_ids={FEED_ID})
_published = 0


def _on_clock(sim: float) -> None:
    global _published
    if not runtime.feed_active(FEED_ID) and sim < 10:
        return
    hvt = runtime.hvt_by_id()
    targets = DEFAULT_TARGETS
    for f in runtime.scenario.get("sensorFeeds", []):
        if f.get("feedId") == FEED_ID:
            targets = f.get("targets", DEFAULT_TARGETS)
            break
    for eid in targets:
        tr = mti_track(eid, hvt, runtime.positions)
        if tr:
            runtime.bus.publish(TOPIC_RAW_TRACK, raw_track_xml(tr))
            _published += 1


runtime.on_clock(_on_clock)


@app.on_event("startup")
def startup() -> None:
    runtime.start()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "mti-sensor", "feed_active": runtime.feed_active(FEED_ID), "published": _published}
