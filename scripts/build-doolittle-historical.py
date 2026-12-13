#!/usr/bin/env python3
"""Build Doolittle Raid historical data pack + sync into o-my-sim fixtures.

Routes/tracks are *reconstructed for simulation* (not observed flight-recorder
tracks). Aircraft identities and city-level targets come from NMUSAF crew fact
sheets. Launch point from Doolittle / Hornet action-report coordinates.

Usage (repo root):
  python3 scripts/build-doolittle-historical.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "fixtures" / "scenarios" / "doolittle_raid_1942"
SCENARIO_OUT = ROOT / "fixtures" / "scenarios" / "doolittle_raid_1942.json"
MISSION_OUT = ROOT / "fixtures" / "mission_plans" / "doolittle_raid_1942-routes.json"

# Launch ~35°43′N 153°25′E (Doolittle report / Hornet action report).
LAUNCH = (153.4167, 35.7167)  # lon, lat
IP_PACIFIC = (145.0, 35.5)
EGRESS_KYUSHU = (130.0, 32.0)
CHINA_COAST = (121.5, 29.5)  # illustrative China-coast egress corridor

# City-level target centers (WGS84). Reconstructed sim aimpoints, not aimpoint dossiers.
TARGETS = {
    "Tokyo": (139.76, 35.68),
    "Tokyo-N": (139.77, 35.75),
    "Tokyo-C": (139.76, 35.68),
    "Tokyo-S": (139.78, 35.62),
    "Yokohama": (139.64, 35.44),
    "Yokosuka": (139.67, 35.29),
    "Nagoya": (136.90, 35.18),
}

# NMUSAF Doolittle Raid Crews fact sheet (retrieved 2026-12-13).
# https://www.nationalmuseum.af.mil/.../doolittle-raid-crews/
CREWS = [
    # crew, serial, pilot, target_label, target_key
    (1, "40-2344", "Lt. Col. James H. Doolittle", "Tokyo", "Tokyo-N"),
    (2, "40-2292", "Lt. Travis Hoover", "Tokyo", "Tokyo-N"),
    (3, "40-2270", "Lt. Robert M. Gray", "Tokyo", "Tokyo-C"),
    (4, "40-2282", "Lt. Everett W. Holstrom", "Tokyo", "Tokyo-C"),
    (5, "40-2283", "Capt. David M. Jones", "Tokyo", "Tokyo-C"),
    (6, "40-2298", "Lt. Dean E. Hallmark", "Tokyo", "Tokyo-S"),
    (7, "40-2261", "Lt. Ted W. Lawson", "Tokyo", "Tokyo-S"),
    (8, "40-2242", "Capt. Edward J. York", "Tokyo", "Tokyo-S"),
    (9, "40-2203", "Lt. Harold F. Watson", "Tokyo", "Tokyo"),
    (10, "40-2250", "Lt. Richard O. Joyce", "Tokyo", "Tokyo"),
    (11, "40-2249", "Capt. C. Ross Greening", "Yokohama", "Yokohama"),
    (12, "40-2278", "Lt. William M. Bower", "Yokohama", "Yokohama"),
    (13, "40-2247", "Lt. Edgar E. McElroy", "Yokosuka", "Yokosuka"),
    (14, "40-2297", "Maj. John A. Hilger", "Nagoya", "Nagoya"),
    (15, "40-2267", "Lt. Donald G. Smith", "Nagoya", "Nagoya"),
    (16, "40-2268", "Lt. William G. Farrow", "Nagoya", "Nagoya"),
]

SOURCE_NMUSAF_CREWS = "SRC-NMUSAF-CREWS"
SOURCE_NMUSAF = "SRC-NMUSAF"
SOURCE_NHHC = "SRC-NHHC"
SOURCE_LAUNCH = "SRC-LAUNCH-POINT"


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _line_samples(coords: list[tuple[float, float]], samples_per_leg: int = 8) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for i in range(len(coords) - 1):
        lon0, lat0 = coords[i]
        lon1, lat1 = coords[i + 1]
        for s in range(samples_per_leg):
            t = s / samples_per_leg
            out.append((_lerp(lon0, lon1, t), _lerp(lat0, lat1, t)))
    out.append(coords[-1])
    return out


def _platform_id(crew: int) -> str:
    return f"DOOL-B25-{crew:02d}"


def _aircraft_id(crew: int) -> str:
    return f"B25-{crew:02d}"


def _route_coords(target_key: str) -> list[tuple[float, float]]:
    tgt = TARGETS[target_key]
    # Slight lateral offset so parallel Tokyo packages do not stack exactly.
    return [LAUNCH, IP_PACIFIC, tgt, EGRESS_KYUSHU, CHINA_COAST]


def build_aircraft() -> dict:
    records = []
    for crew, serial, pilot, target_label, target_key in CREWS:
        records.append(
            {
                "aircraft_id": _aircraft_id(crew),
                "platform_id": _platform_id(crew),
                "crew_number": crew,
                "historical_identity_status": "documented",
                "aircraft_type": "B-25B",
                "serial_number": serial,
                "aircraft_name": None,
                "pilot": pilot,
                "crew": {"pilot": pilot},
                "mission_assignment": "historical_participation",
                "target_city": target_label,
                "target_key": target_key,
                "source_ids": [SOURCE_NMUSAF_CREWS],
                "confidence": "high",
                "notes": "Identity and city-level target from NMUSAF Doolittle Raid Crews fact sheet.",
            }
        )
    return {
        "schema_version": "1.1.0",
        "scenario_id": "doolittle_raid_1942",
        "operation": "Doolittle Raid",
        "date": "1942-04-18",
        "aircraft_type": "North American B-25B Mitchell",
        "aircraft_count": 16,
        "aircraft_records": records,
        "carrier_context": {
            "task_force_designation": "TF-16",
            "carrier_association": "USS Hornet (CV-8)",
            "launch_point": {
                "lat": LAUNCH[1],
                "lon": LAUNCH[0],
                "description": "Approximate Hornet launch position ~35°43′N 153°25′E",
                "source_ids": [SOURCE_LAUNCH, SOURCE_NHHC],
                "confidence": "high",
            },
            "data_scope": "Carrier launch context; no continuous TF-16 surface track supplied",
        },
        "coordinate_reference_system": "WGS84",
        "limitations": [
            "City-level targets only; no precise industrial aimpoints.",
            "Aircraft nicknames omitted unless separately verified.",
        ],
    }


def build_routes() -> dict:
    features = []
    for crew, serial, pilot, target_label, target_key in CREWS:
        coords = _route_coords(target_key)
        names = ["HORNET-LAUNCH", "IP-PACIFIC", f"TGT-{target_key.upper()}", "EGRESS-KYUSHU", "CHINA-COAST"]
        features.append(
            {
                "type": "Feature",
                "id": f"route-{_aircraft_id(crew)}",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[lon, lat] for lon, lat in coords],
                },
                "properties": {
                    "record_id": f"RTE-{crew:02d}",
                    "aircraft_id": _aircraft_id(crew),
                    "platform_id": _platform_id(crew),
                    "serial_number": serial,
                    "pilot": pilot,
                    "route_kind": "planned_reconstructed",
                    "is_reconstructed": True,
                    "is_observed_historical_track": False,
                    "target_city": target_label,
                    "waypoint_names": names,
                    "altitude_feet_plan": [200, 1000, 1500, 3000, 2000],
                    "leg_minutes": 45,
                    "launch_sim_offset_minutes": (crew - 1) * 4,
                    "source_ids": [SOURCE_NMUSAF_CREWS, SOURCE_LAUNCH],
                    "confidence": "medium",
                    "notes": (
                        "Reconstructed planned route for simulation: launch → Pacific IP → "
                        "city-level target → Kyushu egress → China-coast corridor. "
                        "Not an observed flight path."
                    ),
                },
            }
        )
    return {
        "type": "FeatureCollection",
        "name": "doolittle_raid_1942_routes",
        "metadata": {
            "schema_version": "1.1.0",
            "scenario_id": "doolittle_raid_1942",
            "standard": "RFC 7946",
            "coordinate_reference_system": "OGC:CRS84 / WGS84",
            "content_status": "reconstructed_planned_routes",
            "data_policy": "Do not label these geometries as observed historical tracks.",
            "feature_count": len(features),
        },
        "features": features,
    }


def build_tracks() -> dict:
    features = []
    for crew, serial, pilot, target_label, target_key in CREWS:
        coords = _route_coords(target_key)
        samples = _line_samples(coords, samples_per_leg=6)
        start = (crew - 1) * 4
        # ~180 sim-minutes launch→China corridor for the package.
        total_min = 180.0
        times = [round(start + i * (total_min / max(len(samples) - 1, 1)), 2) for i in range(len(samples))]
        # Altitude profile: low launch, climb to IP, low over target, climb egress.
        alts = []
        for i, _ in enumerate(samples):
            frac = i / max(len(samples) - 1, 1)
            if frac < 0.25:
                alts.append(200 + frac * 3200)
            elif frac < 0.45:
                alts.append(1500)
            elif frac < 0.55:
                alts.append(1200)
            else:
                alts.append(2000 + (frac - 0.55) * 2000)
        features.append(
            {
                "type": "Feature",
                "id": f"track-{_aircraft_id(crew)}",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[lon, lat] for lon, lat in samples],
                },
                "properties": {
                    "record_id": f"TRK-{crew:02d}",
                    "aircraft_id": _aircraft_id(crew),
                    "platform_id": _platform_id(crew),
                    "serial_number": serial,
                    "pilot": pilot,
                    "observation_type": "reconstructed_sim_track",
                    "is_reconstructed": True,
                    "is_observed_historical_track": False,
                    "target_city": target_label,
                    "sim_offset_minutes": times,
                    "altitude_feet": [round(a) for a in alts],
                    "source_ids": [SOURCE_NMUSAF_CREWS, SOURCE_LAUNCH],
                    "confidence": "medium",
                    "notes": (
                        "Time-sampled reconstructed kinematics for o-my-sim playback. "
                        "Derived from planned route waypoints; not a recorded track."
                    ),
                },
            }
        )
    return {
        "type": "FeatureCollection",
        "name": "doolittle_raid_1942_historical_tracks",
        "metadata": {
            "schema_version": "1.1.0",
            "scenario_id": "doolittle_raid_1942",
            "standard": "RFC 7946",
            "coordinate_reference_system": "OGC:CRS84 / WGS84",
            "content_status": "reconstructed_sim_tracks",
            "data_policy": "Do not label inferred or illustrative geometry as an actual historical track.",
            "feature_count": len(features),
        },
        "features": features,
    }


def build_events() -> dict:
    return {
        "schema_version": "1.1.0",
        "scenario_id": "doolittle_raid_1942",
        "date": "1942-04-18",
        "events": [
            {
                "event_id": "DRA-001",
                "event_type": "operation_context",
                "label": "Carrier-launched Army Air Forces raid",
                "description": "TF-16 / USS Hornet launches sixteen B-25B Mitchells against Japan.",
                "time": "1942-04-18",
                "location": {"lat": LAUNCH[1], "lon": LAUNCH[0], "name": "Hornet launch box"},
                "sequence_index": 0,
                "sim_offset_minutes": 0,
                "source_ids": [SOURCE_NMUSAF, SOURCE_NHHC],
                "confidence": "high",
            },
            {
                "event_id": "DRA-002",
                "event_type": "launch_start",
                "label": "First B-25 launches from Hornet",
                "description": "Crew 1 (Doolittle) launches; subsequent aircraft follow at short intervals.",
                "time": "approx 08:20 ship time",
                "location": {"lat": LAUNCH[1], "lon": LAUNCH[0]},
                "sequence_index": 1,
                "sim_offset_minutes": 0,
                "source_ids": [SOURCE_NHHC, SOURCE_LAUNCH],
                "confidence": "high",
            },
            {
                "event_id": "DRA-003",
                "event_type": "package_airborne",
                "label": "Sixteen B-25B aircraft airborne",
                "description": "Full strike package launched from Hornet.",
                "time": "approx 09:20 ship time",
                "location": {"lat": LAUNCH[1], "lon": LAUNCH[0]},
                "sequence_index": 2,
                "sim_offset_minutes": 60,
                "source_ids": [SOURCE_NMUSAF, SOURCE_NHHC],
                "confidence": "high",
            },
            {
                "event_id": "DRA-004",
                "event_type": "target_phase",
                "label": "Tokyo / Yokohama / Yokosuka / Nagoya target phase",
                "description": "City-level target phase for reconstructed sim routes (NMUSAF crew target cities).",
                "time": "unknown",
                "location": {"lat": 35.68, "lon": 139.76, "name": "Tokyo area"},
                "sequence_index": 3,
                "sim_offset_minutes": 90,
                "source_ids": [SOURCE_NMUSAF_CREWS],
                "confidence": "medium",
            },
            {
                "event_id": "DRA-005",
                "event_type": "egress_phase",
                "label": "China-coast egress corridor",
                "description": "Reconstructed egress toward China coast after target phase.",
                "time": "unknown",
                "location": {"lat": CHINA_COAST[1], "lon": CHINA_COAST[0]},
                "sequence_index": 4,
                "sim_offset_minutes": 150,
                "source_ids": [SOURCE_NMUSAF],
                "confidence": "medium",
            },
            {
                "event_id": "DRA-006",
                "event_type": "historical_outcome",
                "label": "Aircraft and crews faced varied outcomes",
                "description": "Broad historical summary only; individual fates require separate verification.",
                "time": "unknown",
                "location": None,
                "sequence_index": 5,
                "sim_offset_minutes": None,
                "source_ids": [SOURCE_NMUSAF, SOURCE_NHHC],
                "confidence": "high",
            },
        ],
        "notes": [
            "Events include sim_offset_minutes for director timeline alignment.",
            "Route/track geometry remains reconstructed; do not treat as observed tracks.",
        ],
    }


def build_provenance() -> dict:
    return {
        "schema_version": "1.1.0",
        "scenario_id": "doolittle_raid_1942",
        "policy": "Every factual field should be traceable to a source; reconstructed geometry is labeled.",
        "retrieved_at": "2026-12-13",
        "sources": [
            {
                "source_id": SOURCE_NMUSAF,
                "publisher": "National Museum of the United States Air Force",
                "title": "Doolittle Raid",
                "url": "https://www.nationalmuseum.af.mil/Visit/Museum-Exhibits/Fact-Sheets/Display/Article/196211/doolittle-raid/",
                "source_type": "official_museum_reference",
                "use": "Confirms sixteen B-25s, target cities, and broad historical context.",
            },
            {
                "source_id": SOURCE_NMUSAF_CREWS,
                "publisher": "National Museum of the United States Air Force",
                "title": "Doolittle Raid Crews",
                "url": "https://www.nationalmuseum.af.mil/Visit/Museum-Exhibits/Fact-Sheets/Display/Article/196768/doolittle-raid-crews/",
                "source_type": "official_museum_reference",
                "use": "Crew number, aircraft serial, pilot, and city-level target.",
            },
            {
                "source_id": SOURCE_NHHC,
                "publisher": "Naval History and Heritage Command",
                "title": "Doolittle Raid / Halsey-Doolittle Raid",
                "url": "https://www.history.navy.mil/browse-by-topic/wars-conflicts-and-operations/world-war-ii/1942/halsey-doolittle-raid.html",
                "source_type": "official_naval_history_reference",
                "use": "TF-16 / USS Hornet carrier context.",
            },
            {
                "source_id": SOURCE_LAUNCH,
                "publisher": "Doolittle after-action / Hornet action report (secondary citation)",
                "title": "Launch position ~35°43′N 153°25′E",
                "url": "https://www.ibiblio.org/hyperwar/USN/ships/logs/CV/cv8-Tokyo.html",
                "source_type": "action_report_secondary",
                "use": "Approximate launch coordinates for reconstructed routes.",
            },
        ],
        "field_provenance_rules": [
            "Store source_id on each factual record.",
            "Distinguish documented facts from reconstructed geometry (is_reconstructed=true).",
            "Use confidence values: high, medium, low, unverified.",
            "Never present reconstructed geometry as an observed historical track.",
        ],
        "known_gaps": [
            "Precise industrial aimpoints not included (city-level only).",
            "Aircraft nicknames not populated from NMUSAF crew sheet.",
            "Full five-person crew rosters beyond pilot not duplicated here.",
            "Route/track paths are reconstructed for simulation playback.",
            "NMUSAF lists Crew 9 serial as 40-2203; some secondary sources list 40-2303.",
        ],
    }


def build_readme() -> str:
    return """# Doolittle Raid scenario data (`doolittle_raid_1942`)

Machine-readable pack for the o-my-sim Doolittle campaign.

## Files
- `aircraft.json` — 16 B-25B aircraft with NMUSAF crew serials, pilots, and city-level targets.
- `routes.geojson` — reconstructed **planned** routes (RFC 7946 LineStrings).
- `tracks.geojson` — reconstructed **sim tracks** sampled along those routes with `sim_offset_minutes`.
- `events.json` — sequenced historical / sim events with optional `sim_offset_minutes`.
- `provenance.json` — sources and data-quality rules.

## Coordinate and serialization conventions
- GeoJSON: RFC 7946 (longitude, latitude).
- CRS: WGS84 / OGC:CRS84.
- JSON: UTF-8, two-space indentation.
- Reconstructed geometry is always marked `is_reconstructed: true` and
  `is_observed_historical_track: false`.

## Rebuild
From repo root:

```bash
python3 scripts/build-doolittle-historical.py
```

This regenerates the pack **and** syncs `fixtures/scenarios/doolittle_raid_1942.json`
plus `fixtures/mission_plans/doolittle_raid_1942-routes.json`.

## Scope
Routes and tracks are for historical **simulation** (scale, planned corridors, executed
kinematics in the publishers stack). They are not claimed flight-recorder tracks.
"""


def sync_scenario_and_mission(aircraft: dict, routes: dict, events: dict) -> None:
    """Patch coalition B-25 routes + mission plan from the GeoJSON pack."""
    scenario = json.loads(SCENARIO_OUT.read_text(encoding="utf-8"))
    by_platform = {r["properties"]["platform_id"]: r for r in routes["features"]}
    for plat in scenario.get("coalitionPlatforms", []):
        pid = plat.get("platformId")
        feat = by_platform.get(pid)
        if not feat:
            continue
        props = feat["properties"]
        coords = feat["geometry"]["coordinates"]  # [lon, lat]
        names = props["waypoint_names"]
        alts = props["altitude_feet_plan"]
        plat["callsign"] = f"RAID{props['aircraft_id'].split('-')[1]}"
        plat["type"] = "B-25B"
        plat["role"] = "STRIKE"
        plat["serialNumber"] = props.get("serial_number")
        plat["historical"] = {
            "aircraft_id": props["aircraft_id"],
            "pilot": props.get("pilot"),
            "target_city": props.get("target_city"),
            "source_ids": props.get("source_ids"),
        }
        plat["initialPosition"] = {
            "lat": coords[0][1],
            "lon": coords[0][0],
            "altitudeFeet": alts[0],
        }
        plat["route"] = {
            "pattern": "transit",
            "name": f"{plat['callsign']}-{props['target_city'].upper()}",
            "altitudeFeet": alts[2],
            "speedKts": 170,
            "legMinutes": props["leg_minutes"],
            "loop": False,
            "startSimMinutes": props["launch_sim_offset_minutes"],
            "is_reconstructed": True,
            "waypoints": [
                {
                    "name": names[i],
                    "lat": coords[i][1],
                    "lon": coords[i][0],
                    "altitudeFeet": alts[i],
                }
                for i in range(len(coords))
            ],
        }

    # Align timeline injects with pack events that have sim offsets.
    timeline = [
        {
            "simOffsetMinutes": 0,
            "event": "SCENARIO_START",
            "narrative": "Early launch ordered after picket contact — B-25s spotted for takeoff",
        },
        {
            "simOffsetMinutes": 0,
            "event": "INJECT_RAW_TRACKS",
            "feedId": "AIS-PAC",
            "narrative": "Surface picture: Hornet launch box + picket",
        },
        {
            "simOffsetMinutes": 1,
            "event": "INJECT_RAW_TRACKS",
            "feedId": "LINK16-RAID",
            "narrative": "Strike package airborne tracks",
        },
        {
            "simOffsetMinutes": 5,
            "event": "INJECT_RAW_TRACKS",
            "feedId": "AWACS-TF16",
            "narrative": "Enterprise air picture",
        },
        {
            "simOffsetMinutes": 40,
            "event": "INJECT_SIGNAL_REPORT",
            "feedId": "SAT-IMINT",
            "cueId": "RECON-TOKYO-01",
            "narrative": "Tokyo target folder active",
        },
        {
            "simOffsetMinutes": 90,
            "event": "TASK_REQUEST",
            "entityId": "HVT-TOKYO-C",
            "role": "STRIKE",
            "priority": 1,
            "narrative": "Lead element commits on Tokyo (city-level)",
        },
        {
            "simOffsetMinutes": 100,
            "event": "HVT_PHASE",
            "entityId": "HVT-TOKYO-C",
            "phase": "Engage",
            "narrative": "Target phase (sim)",
        },
        {
            "simOffsetMinutes": 110,
            "event": "TASK_REQUEST",
            "entityId": "HVT-YOKOSUKA",
            "role": "STRIKE",
            "priority": 1,
            "narrative": "Yokosuka navy yard package",
        },
        {
            "simOffsetMinutes": 130,
            "event": "HVT_PHASE",
            "entityId": "HVT-TOKYO-C",
            "phase": "Assess",
            "narrative": "Egress toward China coast",
        },
    ]
    scenario["timeline"] = timeline
    scenario["historicalDataPack"] = "fixtures/scenarios/doolittle_raid_1942"
    scenario["description"] = (
        "Task Force 16 launches 16 B-25B Mitchells from USS Hornet (~35°43′N 153°25′E). "
        "Aircraft identities and city-level targets from NMUSAF crew sheets. "
        "Routes/tracks are reconstructed for simulation (see historical data pack)."
    )
    SCENARIO_OUT.write_text(json.dumps(scenario, indent=2) + "\n", encoding="utf-8")

    # Mission plan: one route per B-25 from GeoJSON.
    tasks = []
    route_rows = []
    for feat in routes["features"]:
        props = feat["properties"]
        pid = props["platform_id"]
        crew = int(props["aircraft_id"].split("-")[1])
        city = props["target_city"]
        # Prefer exact HVT when available.
        if city == "Tokyo":
            hvt_id, hlat, hlon = "HVT-TOKYO-C", 35.68, 139.76
        elif city == "Yokohama":
            hvt_id, hlat, hlon = "HVT-TOKYO-S", 35.44, 139.64
        elif city == "Yokosuka":
            hvt_id, hlat, hlon = "HVT-YOKOSUKA", 35.29, 139.67
        else:
            hvt_id, hlat, hlon = "HVT-NAGOYA", 35.18, 136.90
        task_id = f"STK-{props['aircraft_id']}"
        if crew in (1, 11, 13, 14):
            tasks.append(
                {
                    "task_id": task_id,
                    "target_entity_id": hvt_id,
                    "assigned_platform_id": pid,
                    "role": "STRIKE",
                    "priority": 1 if city in ("Tokyo", "Yokosuka") else 2,
                    "lat": hlat,
                    "lon": hlon,
                }
            )
        coords = feat["geometry"]["coordinates"]
        names = props["waypoint_names"]
        alts = props["altitude_feet_plan"]
        assigned = [task_id] if crew in (1, 11, 13, 14) else []
        route_rows.append(
            {
                "aircraft_id": pid,
                "callsign": f"RAID{crew:02d}",
                "aircraft_type": "B-25B",
                "home_base_id": "CV-8",
                "uci_topic": "uci.route",
                "route_plan_id": f"RP-{pid}",
                "route_name": f"RAID{crew:02d}-{city.upper()}",
                "pattern": "transit",
                "leg_minutes": props["leg_minutes"],
                "launch": {
                    "when": "on_aircraft_launch",
                    "publish": True,
                    "launch_base_id": "CV-8",
                    "sim_offset_minutes": props["launch_sim_offset_minutes"],
                },
                "status": "GO",
                "assigned_task_ids": assigned,
                "unsatisfied_task_ids": [],
                "is_reconstructed": True,
                "waypoints": [
                    {
                        "seq": i,
                        "id": names[i],
                        "name": names[i],
                        "kind": "waypoint",
                        "lat": coords[i][1],
                        "lon": coords[i][0],
                        "altitudeFeet": alts[i],
                        "associated_task_id": task_id if i == 2 and assigned else None,
                    }
                    for i in range(len(coords))
                ],
            }
        )

    mission = {
        "schema": "o-my.mission-plan.routes/v1",
        "mission_plan_id": "MP-DOOLITTLE-1942",
        "scenario_id": "OMY-DOOLITTLE-1942-01",
        "scenario_name": "Doolittle Raid — reconstructed planned routes (16× B-25B)",
        "generated_at": "2026-12-13T00:00:00+00:00",
        "historical_data_pack": "fixtures/scenarios/doolittle_raid_1942",
        "uci": {
            "route_topic": "uci.route",
            "notes": "Routes reconstructed for simulation from NMUSAF city targets + launch point; not observed tracks.",
        },
        "summary": {"route_count": len(route_rows), "go": len(route_rows), "nogo": 0},
        "tasks": tasks,
        "routes": route_rows,
    }
    MISSION_OUT.write_text(json.dumps(mission, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    PACK.mkdir(parents=True, exist_ok=True)
    aircraft = build_aircraft()
    routes = build_routes()
    tracks = build_tracks()
    events = build_events()
    provenance = build_provenance()

    (PACK / "aircraft.json").write_text(json.dumps(aircraft, indent=2) + "\n", encoding="utf-8")
    (PACK / "routes.geojson").write_text(json.dumps(routes, indent=2) + "\n", encoding="utf-8")
    (PACK / "tracks.geojson").write_text(json.dumps(tracks, indent=2) + "\n", encoding="utf-8")
    (PACK / "events.json").write_text(json.dumps(events, indent=2) + "\n", encoding="utf-8")
    (PACK / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    (PACK / "README.md").write_text(build_readme(), encoding="utf-8")

    sync_scenario_and_mission(aircraft, routes, events)

    # Sanity
    assert len(routes["features"]) == 16
    assert len(tracks["features"]) == 16
    assert all(f["properties"]["is_reconstructed"] for f in routes["features"])
    assert all(not f["properties"]["is_observed_historical_track"] for f in tracks["features"])
    print(f"Wrote pack → {PACK}")
    print(f"Synced scenario → {SCENARIO_OUT}")
    print(f"Synced mission plan → {MISSION_OUT}")
    print(f"Routes: {len(routes['features'])}  Tracks: {len(tracks['features'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
