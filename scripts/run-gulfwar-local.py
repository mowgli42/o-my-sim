#!/usr/bin/env python3
"""Run Gulf War network-centric warfare prototype (memory bus, single process)."""

from __future__ import annotations

import os
import sys
import threading
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "packages", "uci_common", "src"))
sys.path.insert(0, os.path.join(ROOT, "services", "battlespace-display", "api"))

os.environ.setdefault("REDIS_URL", "memory://")
os.environ.setdefault("ADVISOR_EMBEDDED", "1")

import uvicorn  # noqa: E402

from uci_common.bus import RedisBus  # noqa: E402
from uci_common.gulfwar_engine import GulfWarEngine  # noqa: E402

from app.main import app, set_engine  # noqa: E402

bus = RedisBus()
engine = GulfWarEngine(publish=bus.publish)
set_engine(engine)

# Presentation mode: slower, readable ops floor pace
_PRESENTATION = os.getenv("GULFWAR_PRESENTATION", "").lower() in ("1", "true", "yes")
_SIM_DELTA = float(os.getenv("GULFWAR_SIM_DELTA_MIN", "1.0" if _PRESENTATION else "2.0"))
_TICK_SLEEP = float(os.getenv("GULFWAR_TICK_SECONDS", "1.5" if _PRESENTATION else "1.0"))


def _sim_loop() -> None:
    while True:
        engine.tick(sim_delta_minutes=_SIM_DELTA)
        time.sleep(_TICK_SLEEP)


def main() -> None:
    if _PRESENTATION:
        engine.reset()
        engine._active_feeds.add("LINK16-TACTICAL")
        engine._active_feeds.add("AWACS-MAGIC")
        engine._active_feeds.add("AIS-NAG")
        engine._active_feeds.add("MTI-KUWAIT")
        engine._seed_air_tasking_order()
        engine._active_feeds.add("AIS-NAG")
        engine._active_feeds.add("MTI-KUWAIT")
        engine._seed_air_tasking_order()
        print("Presentation mode: T+0 reset, paced scenario (~75s to T+50)")
    else:
        engine._active_feeds.add("LINK16-TACTICAL")
        engine._active_feeds.add("AWACS-MAGIC")
        engine._active_feeds.add("AIS-NAG")
        engine._active_feeds.add("MTI-KUWAIT")
        engine._seed_air_tasking_order()
        engine._active_feeds.add("AIS-NAG")
        engine._active_feeds.add("MTI-KUWAIT")

    threading.Thread(target=_sim_loop, daemon=True).start()
    print("Gulf War prototype")
    print("  API:  http://localhost:8004  (JSON/SSE — not the operator UI)")
    print("  UI:   http://localhost:5173  (run npm run dev in battlespace-display/web)")
    print(f"  Sim pace: {_SIM_DELTA} min/tick every {_TICK_SLEEP}s")
    print("  Alt UI: cd services/battlespace-display/web && npm run build && npm run preview  → :8080")
    uvicorn.run(app, host="0.0.0.0", port=8004, log_level="info")


if __name__ == "__main__":
    main()
