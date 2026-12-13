"""Scenario fixture loading and multi-scenario catalog.

Catalog (``fixtures/scenarios/catalog.json``) is the orchestrator source of truth.
Resolve by catalog ``id`` / ``slug``, ``scenarioId``, or path. Default remains
Gulf War 1991 unless ``OMS_SCENARIO`` / ``SCENARIO_ID`` is set.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

SCENARIOS_DIR = Path(__file__).resolve().parents[4] / "fixtures" / "scenarios"
CATALOG_PATH = SCENARIOS_DIR / "catalog.json"
DEFAULT_SCENARIO = SCENARIOS_DIR / "gulf_war_1991.json"
FLEET_ADDON = SCENARIOS_DIR / "coalition_fleet_addon.json"

# Env accepted by publisher compose / local runs (first wins).
_SCENARIO_ENV_KEYS = ("OMS_SCENARIO", "SCENARIO_ID", "SCENARIO_SLUG")


def scenarios_dir() -> Path:
    return SCENARIOS_DIR


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_catalog(path: Path | str | None = None) -> dict[str, Any]:
    p = Path(path) if path else CATALOG_PATH
    if not p.exists():
        return {"version": 1, "default": "gulf_war_1991", "scenarios": []}
    return _read_json(p)


def list_scenarios(*, include_planned: bool = True) -> list[dict[str, Any]]:
    """Return catalog rows (shallow copies) for the orchestrator UI / API."""
    cat = load_catalog()
    rows: list[dict[str, Any]] = []
    for row in cat.get("scenarios", []):
        status = str(row.get("status", "ready"))
        if not include_planned and status == "planned":
            continue
        rows.append(dict(row))
    return rows


def _env_scenario_key() -> str | None:
    for key in _SCENARIO_ENV_KEYS:
        val = (os.getenv(key) or "").strip()
        if val:
            return val
    return None


def catalog_entry(key: str) -> dict[str, Any] | None:
    """Match catalog row by id, slug, or scenarioId."""
    needle = key.strip()
    if not needle:
        return None
    for row in list_scenarios(include_planned=True):
        if needle in (
            str(row.get("id", "")),
            str(row.get("slug", "")),
            str(row.get("scenarioId", "")),
        ):
            return row
    return None


def resolve_scenario_path(key: Path | str | None = None) -> Path:
    """Resolve a scenario JSON path from env, catalog id/slug, or filesystem path."""
    if key is None:
        key = _env_scenario_key()
    if key is None:
        cat = load_catalog()
        key = str(cat.get("default") or "gulf_war_1991")

    raw = Path(str(key))
    if raw.is_file():
        return raw.resolve()

    entry = catalog_entry(str(key))
    if entry and entry.get("fixture"):
        p = SCENARIOS_DIR / str(entry["fixture"])
        if p.is_file():
            return p.resolve()
        if entry.get("status") == "planned":
            raise FileNotFoundError(
                f"Scenario '{key}' is catalogued as planned; fixture not present yet "
                f"(expected {p})"
            )

    # Bare filename or slug-shaped path under fixtures/scenarios
    candidate = SCENARIOS_DIR / str(key)
    if candidate.is_file():
        return candidate.resolve()
    if not str(key).endswith(".json"):
        candidate = SCENARIOS_DIR / f"{key}.json"
        if candidate.is_file():
            return candidate.resolve()

    raise FileNotFoundError(f"Unknown scenario '{key}' (not in catalog and no fixture file)")


def _should_merge_fleet_addon(data: dict[str, Any], path: Path) -> bool:
    """Fleet addon is Gulf War–specific; do not attach it to other campaigns."""
    sid = str(data.get("scenarioId", ""))
    name = path.name.lower()
    if "gulf_war" in name or sid.startswith("OMY-GW-"):
        return True
    entry = catalog_entry(sid) or catalog_entry(path.stem)
    if entry and entry.get("fleetAddon"):
        return True
    return False


def load_scenario(path: Path | str | None = None) -> dict[str, Any]:
    """Load a scenario dict. ``path`` may be a filesystem path, catalog id/slug, or None (env/default)."""
    p = resolve_scenario_path(path)
    data = _read_json(p)
    data.setdefault("_fixturePath", str(p))
    data.setdefault("_catalogId", p.stem)
    entry = catalog_entry(p.stem) or catalog_entry(str(data.get("scenarioId", "")))
    if entry:
        data.setdefault("_catalogId", entry.get("id") or p.stem)
        if entry.get("missionPlan"):
            data.setdefault("missionPlanPath", str(entry["missionPlan"]))
    if _should_merge_fleet_addon(data, p) and FLEET_ADDON.exists():
        addon = json.loads(FLEET_ADDON.read_text(encoding="utf-8"))
        if isinstance(addon, list):
            data.setdefault("coalitionPlatforms", []).extend(addon)
        elif isinstance(addon, dict):
            data.setdefault("coalitionPlatforms", []).extend(addon.get("coalitionPlatforms", []))
    return data


def mission_plan_path_for(scenario: dict[str, Any] | str | None = None) -> Path | None:
    """Return the linked routes/v1 mission-plan path for a scenario, if any."""
    if isinstance(scenario, dict):
        mp = scenario.get("missionPlanPath") or scenario.get("missionPlan")
        if mp:
            p = Path(str(mp))
            if not p.is_absolute():
                p = SCENARIOS_DIR.parent / p
            return p if p.is_file() else None
        key = str(scenario.get("_catalogId") or scenario.get("scenarioId") or "")
    else:
        key = str(scenario) if scenario else (_env_scenario_key() or "")
    entry = catalog_entry(key) if key else None
    if not entry and not key:
        entry = catalog_entry(str(load_catalog().get("default") or "gulf_war_1991"))
    if not entry or not entry.get("missionPlan"):
        return None
    p = SCENARIOS_DIR.parent / str(entry["missionPlan"])
    return p if p.is_file() else None
