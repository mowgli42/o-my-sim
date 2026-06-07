"""Gulf War entity-sorter — threat picture aggregation for battlespace display."""

from __future__ import annotations

import logging
import threading

from fastapi import FastAPI

from uci_common.bus import RedisBus
from uci_common.gulfwar_sim.messages import parse_scenario_clock_xml
from uci_common.gw_messages import parse_correlated_entity_xml, parse_signal_report_xml
from uci_common.scenario import load_scenario
from uci_common.threat_picture import threat_picture_xml
from uci_common.topics import TOPIC_CORRELATED, TOPIC_SCENARIO_CLOCK, TOPIC_SIGNAL_REPORT, TOPIC_THREAT_PICTURE

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("gulfwar-entity-sorter")

app = FastAPI(title="Gulf War Entity Sorter", version="0.1.0")
bus = RedisBus()
scenario = load_scenario()
_entities: dict[str, dict] = {}
_cues: list[dict] = []
_narrative = scenario.get("description", "")
_published = 0


def _publish_picture() -> None:
    global _published
    entities = list(_entities.values())
    xml = threat_picture_xml(entities, cues=_cues, narrative=_narrative)
    bus.publish(TOPIC_THREAT_PICTURE, xml)
    _published += 1


def _handle(topic: str, xml_body: str) -> None:
    global _narrative
    try:
        if topic == TOPIC_CORRELATED:
            ent = parse_correlated_entity_xml(xml_body)
            _entities[ent.entity_id] = {
                "entity_id": ent.entity_id,
                "affiliation": ent.affiliation,
                "domain": ent.domain,
                "confidence": ent.confidence,
            }
            _publish_picture()
        elif topic == TOPIC_SIGNAL_REPORT:
            sig = parse_signal_report_xml(xml_body)
            _cues.append(
                {
                    "report_id": sig.report_id,
                    "target_entity_id": sig.target_entity_id,
                    "semi_major_nm": sig.semi_major_nm,
                }
            )
            if len(_cues) > 25:
                _cues.pop(0)
            _publish_picture()
        elif topic == TOPIC_SCENARIO_CLOCK:
            parse_scenario_clock_xml(xml_body)
            _publish_picture()
    except Exception:
        logger.exception("entity-sorter handler error on %s", topic)


@app.on_event("startup")
def startup() -> None:
    topics = [TOPIC_CORRELATED, TOPIC_SIGNAL_REPORT, TOPIC_SCENARIO_CLOCK]
    threading.Thread(target=lambda: bus.subscribe(topics, _handle), daemon=True).start()
    _publish_picture()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "gulfwar-entity-sorter",
        "entities": len(_entities),
        "published": _published,
    }
