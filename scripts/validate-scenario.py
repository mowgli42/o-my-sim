#!/usr/bin/env python3
"""Validate catalog scenario fixtures (smoke check for CI)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "uci_common" / "src"))

from uci_common.gulfwar_sim.validate import validate_scenario_dict  # noqa: E402
from uci_common.scenario import list_scenarios, load_scenario, mission_plan_path_for  # noqa: E402


def _validate_one(catalog_id: str, profile: str) -> list[str]:
    data = load_scenario(catalog_id)
    errors = validate_scenario_dict(data, profile=profile)
    if catalog_id == "gulf_war_1991":
        if len(data["coalitionPlatforms"]) < 12:
            errors.append("Expected at least 12 coalition OMS platforms (with fleet addon)")
        if len(data["highValueTargets"]) < 5:
            errors.append("Expected at least 5 HVTs")
        naval = data.get("navalContacts", [])
        if len(naval) < 2:
            errors.append("Expected at least 2 naval contacts")
        if not any(n.get("affiliation") == "OPFOR" for n in naval):
            errors.append("Expected at least one OPFOR naval contact")
        if len(data.get("satelliteCues", [])) < 2:
            errors.append("Expected at least 2 satellite cues")
    mp = mission_plan_path_for(data)
    if mp is None:
        errors.append(f"Missing linked mission plan for {catalog_id}")
    return errors


def main() -> int:
    ready = [r for r in list_scenarios(include_planned=False) if r.get("status") == "ready"]
    if len(ready) < 4:
        print(f"Expected >=4 ready catalog scenarios, got {len(ready)}", file=sys.stderr)
        return 1

    failed = 0
    for row in ready:
        cid = str(row["id"])
        profile = str(row.get("validationProfile") or "core")
        try:
            errors = _validate_one(cid, profile)
        except FileNotFoundError as exc:
            print(f"FAIL {cid}: {exc}", file=sys.stderr)
            failed += 1
            continue
        if errors:
            print(f"FAIL {cid}:", file=sys.stderr)
            for e in errors:
                print(f"  - {e}", file=sys.stderr)
            failed += 1
        else:
            data = load_scenario(cid)
            print(
                f"OK: {cid} ({data['scenarioId']}) — "
                f"{len(data['coalitionPlatforms'])} platforms, "
                f"{len(data['highValueTargets'])} HVTs, "
                f"{len(data.get('timeline', []))} timeline events, "
                f"profile={profile}"
            )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
