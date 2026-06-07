"""SAT feed sensor sim — IMINT/SIGINT cues on uci.signal.report."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from uci_common.gulfwar_sim.feeds import signal_from_cue, signal_report_xml
from uci_common.gulfwar_sim.messages import ScenarioEventMsg
from uci_common.gulfwar_sim.sensor_runtime import SensorSimRuntime
from uci_common.topics import TOPIC_SIGNAL_REPORT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sat-feed-sensor")

SAT_FEEDS = {"SAT-SIGINT", "SAT-IMINT"}
app = FastAPI(title="SAT Feed Sensor", version="0.1.0")
runtime = SensorSimRuntime(feed_ids=SAT_FEEDS)
_published = 0
_cues_by_id = {c["cueId"]: c for c in runtime.scenario.get("satelliteCues", [])}


def _on_event(ev: ScenarioEventMsg) -> None:
    global _published
    if ev.event_type != "INJECT_SIGNAL_REPORT" or not ev.cue_id:
        return
    if ev.feed_id and ev.feed_id not in SAT_FEEDS:
        return
    cue = _cues_by_id.get(ev.cue_id)
    if not cue:
        logger.warning("Unknown cue %s", ev.cue_id)
        return
    sig = signal_from_cue(cue)
    runtime.bus.publish(TOPIC_SIGNAL_REPORT, signal_report_xml(sig))
    _published += 1
    logger.info("Published SAT cue %s", ev.cue_id)


runtime.on_event(_on_event)


@app.on_event("startup")
def startup() -> None:
    runtime.start()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "sat-feed-sensor", "published": _published}
