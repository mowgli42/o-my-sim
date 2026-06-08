import asyncio
import json
import logging
import os
import threading
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from uci_common import (
    CommlinkStatusEngine,
    RedisBus,
    TOPIC_COMMLINK_INVENTORY,
    TOPIC_COMMLINK_RESERVATION,
    TOPIC_COMMLINK_STATUS,
    build_inventory_report_xml,
    build_reservation_report_xml,
    build_status_report_xml,
    parse_directory_xml,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("commlink-status")

app = FastAPI(title="Commlink Status Service", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

bus = RedisBus()
_lock = threading.Lock()
_tick = 0
_published_status = 0

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_XML = _REPO_ROOT / "fixtures" / "commlink-directory-v1.1.xml"
_xml_path = Path(os.getenv("COMMLINK_DIRECTORY_XML", str(_DEFAULT_XML)))
_engine: CommlinkStatusEngine | None = None


def _load_engine() -> CommlinkStatusEngine:
    global _engine
    if _engine is not None:
        return _engine
    if not _xml_path.is_file():
        raise FileNotFoundError(f"Directory XML not found: {_xml_path}")
    xml_text = _xml_path.read_text(encoding="utf-8")
    document = parse_directory_xml(xml_text)
    _engine = CommlinkStatusEngine(document)
    logger.info(
        "Loaded Directory %s: %d contacts, %d links, %d resources, %d reservations",
        document.version,
        len(document.contacts),
        len(document.comm_links),
        len(document.resources),
        len(document.reservations),
    )
    return _engine


def _publish_inventory(engine: CommlinkStatusEngine) -> None:
    xml = build_inventory_report_xml(engine.inventory_report())
    bus.publish(TOPIC_COMMLINK_INVENTORY, xml)
    logger.info("Published inventory to %s", TOPIC_COMMLINK_INVENTORY)


def _publish_reservations(engine: CommlinkStatusEngine) -> None:
    for report in engine.reservation_reports():
        bus.publish(TOPIC_COMMLINK_RESERVATION, build_reservation_report_xml(report))


def _publish_statuses(engine: CommlinkStatusEngine, tick: int) -> int:
    count = 0
    for link in engine.document.comm_links:
        report = engine.status_report(link.id, tick)
        if report is None:
            continue
        bus.publish(TOPIC_COMMLINK_STATUS, build_status_report_xml(report))
        count += 1
    return count


async def _status_loop() -> None:
    global _tick, _published_status
    interval = float(os.getenv("STATUS_INTERVAL_SEC", "5"))
    await asyncio.sleep(0.5)
    engine = _load_engine()
    _publish_inventory(engine)
    _publish_reservations(engine)
    while True:
        with _lock:
            _tick += 1
            tick = _tick
        count = _publish_statuses(engine, tick)
        _published_status += count
        logger.info("Published %d status reports to %s (tick %d)", count, TOPIC_COMMLINK_STATUS, tick)
        await asyncio.sleep(interval)


@app.on_event("startup")
async def startup() -> None:
    asyncio.create_task(_status_loop())


@app.get("/health")
def health() -> dict:
    try:
        engine = _load_engine()
        return {
            "status": "healthy",
            "service": "commlink-status",
            "directory_version": engine.document.version,
            "links": len(engine.document.comm_links),
            "published_status_messages": _published_status,
            "xml_source": str(_xml_path),
        }
    except Exception as exc:
        return {"status": "unhealthy", "service": "commlink-status", "error": str(exc)}


@app.get("/api/commlinks")
def list_commlinks() -> dict:
    engine = _load_engine()
    with _lock:
        tick = _tick
    links = []
    for snap in engine.all_link_statuses(tick):
        links.append(asdict(snap))
    return {
        "directory_version": engine.document.version,
        "exported": engine.document.exported,
        "links": links,
    }


@app.get("/api/commlink/status")
def all_status() -> dict:
    return list_commlinks()


@app.get("/api/commlink/status/{link_id}")
def link_status(link_id: str) -> dict:
    engine = _load_engine()
    with _lock:
        tick = _tick
    snap = engine.link_status(link_id, tick)
    if snap is None:
        return {"error": f"Unknown link: {link_id}"}
    return asdict(snap)


@app.get("/api/stream/commlinks")
async def stream_commlinks() -> StreamingResponse:
    async def gen():
        last = ""
        while True:
            payload = json.dumps(list_commlinks())
            if payload != last:
                last = payload
                yield f"data: {payload}\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(gen(), media_type="text/event-stream")
