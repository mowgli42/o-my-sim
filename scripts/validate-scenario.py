#!/usr/bin/env python3
"""Validate Gulf War scenario fixture structure (smoke check for CI)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "uci_common" / "src"))

from uci_common.scenario import load_scenario  # noqa: E402

REQUIRED_TOP = {
    "scenarioId",
    "coalitionPlatforms",
    "highValueTargets",
    "timeline",
    "taskAllocationDefaults",
    "correlationDefaults",
}

REQUIRED_FEED_TYPES = {"ADS_B", "LINK16", "AIS", "SAT_SIGINT", "SAT_IMINT", "GROUND_MTI", "AIR_SURVEILLANCE"}


def main() -> int:
    data = load_scenario()
    missing = REQUIRED_TOP - set(data)
    if missing:
        print(f"Missing keys: {sorted(missing)}", file=sys.stderr)
        return 1
    if len(data["coalitionPlatforms"]) < 12:
        print("Expected at least 12 coalition OMS platforms", file=sys.stderr)
        return 1
    if len(data["highValueTargets"]) < 5:
        print("Expected at least 5 HVTs (incl. naval)", file=sys.stderr)
        return 1

    feeds = data.get("sensorFeeds", [])
    feed_types = {f["type"] for f in feeds}
    if not REQUIRED_FEED_TYPES <= feed_types:
        print(f"Missing sensor feed types: {sorted(REQUIRED_FEED_TYPES - feed_types)}", file=sys.stderr)
        return 1

    naval = data.get("navalContacts", [])
    if len(naval) < 2:
        print("Expected at least 2 naval contacts", file=sys.stderr)
        return 1
    opfor_ais = [n for n in naval if n.get("affiliation") == "OPFOR"]
    if not opfor_ais:
        print("Expected at least one OPFOR naval contact", file=sys.stderr)
        return 1

    cues = data.get("satelliteCues", [])
    if len(cues) < 2:
        print("Expected at least 2 satellite cues", file=sys.stderr)
        return 1

    hvt_ids = {h["entityId"] for h in data["highValueTargets"]}
    cue_ids = {c["cueId"] for c in cues}
    for ev in data["timeline"]:
        eid = ev.get("entityId")
        if eid and eid not in hvt_ids and ev.get("event", "").startswith("HVT"):
            print(f"Unknown HVT entityId in timeline: {eid}", file=sys.stderr)
            return 1
        cid = ev.get("cueId")
        if cid and cid not in cue_ids:
            print(f"Unknown cueId in timeline: {cid}", file=sys.stderr)
            return 1

    supplemental = [f for f in feeds if f.get("supplemental")]
    print(
        f"OK: {data['scenarioId']} — {len(data['coalitionPlatforms'])} platforms, "
        f"{len(data['highValueTargets'])} HVTs, {len(naval)} naval, {len(cues)} SAT cues, "
        f"{len(supplemental)} supplemental feeds"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
