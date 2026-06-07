from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_SCENARIO = (
    Path(__file__).resolve().parents[4] / "fixtures" / "scenarios" / "gulf_war_1991.json"
)


FLEET_ADDON = DEFAULT_SCENARIO.parent / "coalition_fleet_addon.json"


def load_scenario(path: Path | str | None = None) -> dict[str, Any]:
    p = Path(path) if path else DEFAULT_SCENARIO
    data = json.loads(p.read_text(encoding="utf-8"))
    if FLEET_ADDON.exists():
        addon = json.loads(FLEET_ADDON.read_text(encoding="utf-8"))
        data.setdefault("coalitionPlatforms", []).extend(addon)
    return data
