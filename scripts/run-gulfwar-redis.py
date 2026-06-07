#!/usr/bin/env python3
"""Run Gulf War engine + API with Redis bus (for mission-advisor and multi-process UCI)."""

from __future__ import annotations

import os
import sys
import threading
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "packages", "uci_common", "src"))
sys.path.insert(0, os.path.join(ROOT, "services", "battlespace-display", "api"))

os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("GULFWAR_EXTERNAL_PROCESSING", "1")

import uvicorn  # noqa: E402

from uci_common.bus import RedisBus  # noqa: E402
from uci_common.gulfwar_engine import GulfWarEngine  # noqa: E402

from app.main import app, set_engine  # noqa: E402

bus = RedisBus()
engine = GulfWarEngine(publish=bus.publish)
engine.wire_bus_handlers(bus)
set_engine(engine)

_SIM_DELTA = float(os.getenv("GULFWAR_SIM_DELTA_MIN", "1.0"))
_TICK_SLEEP = float(os.getenv("GULFWAR_TICK_SECONDS", "1.0"))


def _sim_loop() -> None:
    while True:
        engine.tick(sim_delta_minutes=_SIM_DELTA)
        time.sleep(_TICK_SLEEP)


def main() -> None:
    engine.reset()
    for fid in ("LINK16-TACTICAL", "AWACS-MAGIC", "AIS-NAG", "MTI-KUWAIT"):
        engine._active_feeds.add(fid)
    engine._seed_air_tasking_order()
    if not engine._external_processing:
        threading.Thread(target=_sim_loop, daemon=True).start()
    print(f"Gulf War + Redis bus: {os.environ['REDIS_URL']}")
    print("  API http://0.0.0.0:8004")
    print("  Start mission-advisor: uvicorn on :8005 (see docs/AI_MISSION_ADVISOR.md)")
    uvicorn.run(app, host="0.0.0.0", port=8004, log_level="info")


if __name__ == "__main__":
    main()
