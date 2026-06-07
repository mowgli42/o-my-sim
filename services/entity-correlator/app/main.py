"""Entity correlator — fuse uci.raw.track and uci.signal.report into correlated entities."""

from __future__ import annotations

import logging
import threading

from fastapi import FastAPI

from uci_common.bus import RedisBus
from uci_common.correlation import CorrelationEngine
from uci_common.gw_messages import parse_raw_track_xml, parse_signal_report_xml
from uci_common.scenario import load_scenario
from uci_common.topics import TOPIC_CORRELATED, TOPIC_CORRELATION_EVENT, TOPIC_RAW_TRACK, TOPIC_SIGNAL_REPORT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("entity-correlator")

app = FastAPI(title="Entity Correlator", version="0.1.0")
bus = RedisBus()
scenario = load_scenario()
engine = CorrelationEngine(scenario.get("correlationDefaults", {}))
_processed = 0


def _handle(topic: str, xml_body: str) -> None:
    global _processed
    try:
        if topic == TOPIC_RAW_TRACK:
            tr = parse_raw_track_xml(xml_body)
            ent, ev = engine.ingest_raw_track(tr)
            bus.publish(TOPIC_CORRELATED, engine.correlated_xml(ent))
            if ev:
                bus.publish(TOPIC_CORRELATION_EVENT, engine.event_xml(ev))
            _processed += 1
        elif topic == TOPIC_SIGNAL_REPORT:
            sig = parse_signal_report_xml(xml_body)
            ent = engine.ingest_signal(sig)
            if ent:
                bus.publish(TOPIC_CORRELATED, engine.correlated_xml(ent))
            _processed += 1
    except Exception:
        logger.exception("Correlator failed on %s", topic)


@app.on_event("startup")
def startup() -> None:
    topics = [TOPIC_RAW_TRACK, TOPIC_SIGNAL_REPORT]
    threading.Thread(target=lambda: bus.subscribe(topics, _handle), daemon=True).start()
    logger.info("Entity correlator subscribed to %s", topics)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "entity-correlator",
        "processed": _processed,
        "entities": len(engine.state.entities),
        "events": len(engine.state.events),
    }
