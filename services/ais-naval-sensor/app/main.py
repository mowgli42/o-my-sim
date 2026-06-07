"""AIS naval sensor sim — surface tracks on uci.raw.track."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from uci_common.gulfwar_sim.feeds import ais_track, raw_track_xml
from uci_common.gulfwar_sim.sensor_runtime import SensorSimRuntime
from uci_common.topics import TOPIC_RAW_TRACK

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ais-naval-sensor")

FEED_ID = "AIS-NAG"
app = FastAPI(title="AIS Naval Sensor", version="0.1.0")
runtime = SensorSimRuntime(feed_ids={FEED_ID})
_published = 0


def _on_clock(_sim: float) -> None:
    global _published
    if not runtime.feed_active(FEED_ID):
        return
    for contact in runtime.scenario.get("navalContacts", []):
        if contact.get("affiliation") != "OPFOR":
            continue
        tr = ais_track(contact, runtime.positions)
        runtime.bus.publish(TOPIC_RAW_TRACK, raw_track_xml(tr))
        _published += 1


runtime.on_clock(_on_clock)


@app.on_event("startup")
def startup() -> None:
    runtime.start()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "ais-naval-sensor",
        "feed_active": runtime.feed_active(FEED_ID),
        "published": _published,
    }
