# Scenario orchestrator

Load and switch campaign fixtures (aircraft, timeline, mission plans, platform status) without forking the publisher stack.

## Catalog

Source of truth: [`fixtures/scenarios/catalog.json`](../fixtures/scenarios/catalog.json).

| Status | Meaning |
|--------|---------|
| `ready` | Fixture JSON + linked `mission_plans/*-routes.json` exist; selectable in sim-control |
| `planned` | Id reserved for a follow-on war game; load returns HTTP 409 until the fixture lands |

**Ready (initial four):**

| Id | Operation | Aircraft emphasis |
|----|-----------|-------------------|
| `doolittle_raid_1942` | Doolittle Raid (18 Apr 1942) | 16× B-25B + TF-16 carriers; historical pack under `fixtures/scenarios/doolittle_raid_1942/` |
| `dday_neptune_1944` | Neptune / D-Day air-airborne | C-47 serials, B-17, P-51/P-47, NGS |
| `linebacker_1972` | Linebacker II | B-52 cells, F-4, F-105G, F-111, A-6/A-7, KC-135, EB-66 |
| `gulf_war_1991` | Desert Storm slice (default) | Existing Gulf War publishers fixture |

**Planned follow-ons:** `afghanistan_withdrawal_2021`, `venezuela_maduro_extraction`, `midnight_hammer`.

## How to select a scenario

1. **Env (compose / process start)** — set `OMS_SCENARIO` or `SCENARIO_ID` to a catalog id (e.g. `linebacker_1972`). All services that call `load_scenario()` pick it up.
2. **Director API (live switch)** — `POST /api/scenarios/{id}/load` resets the clock and publishes `uci.scenario.event` with `EventType=SCENARIO_LOAD` and `EntityID=<catalog-id>`. Sensor runtimes reload the fixture on that event.
3. **Sim-control** — scenario picker calls the same load endpoint.

```bash
# List
curl -s localhost:8010/api/scenarios | jq .
# Load Linebacker
curl -s -X POST localhost:8010/api/scenarios/linebacker_1972/load | jq .scenario_slug,.scenario_name
```

## Fixture contract (core profile)

Every ready scenario JSON must include:

- `scenarioId`, `name`, `period`, `description`, `bbox`
- `coalitionPlatforms[]` with `platformId`, type/role, `initialPosition` or `orbit`/`route`
- Transit packages use `route.pattern: "transit"` + named `waypoints` (planned route) — `platform_routes` flies them as executed kinematics
- `highValueTargets[]`, `sensorFeeds[]`, `timeline[]`
- `taskAllocationDefaults`, `correlationDefaults`
- Linked mission plan: `o-my.mission-plan.routes/v1` under `fixtures/mission_plans/` (catalog `missionPlan` field)

Gulf War additionally uses `validationProfile: "gulf_war"` (full feed-type set + fleet addon).

Validate:

```bash
python3 scripts/validate-scenario.py
```

## Historical data packs (Doolittle example)

`fixtures/scenarios/doolittle_raid_1942/` is the completed historical scaffold:

| File | Role |
|------|------|
| `aircraft.json` | 16 B-25B identities (NMUSAF crew serials / pilots / city targets) |
| `routes.geojson` | Reconstructed **planned** routes (`is_reconstructed: true`) |
| `tracks.geojson` | Reconstructed **sim tracks** with `sim_offset_minutes` |
| `events.json` / `provenance.json` | Sequenced events + source registry |

Rebuild pack + sync scenario/mission plan:

```bash
python3 scripts/build-doolittle-historical.py
```

Do not describe reconstructed GeoJSON as observed flight-recorder tracks.

## Authoring a follow-on scenario

1. Copy a ready fixture closest in scale (airborne → D-Day; strategic bombing → Linebacker; carrier strike → Doolittle; modern joint → Gulf).
2. Set theater `bbox`, platforms (correct types), transit waypoints for **planned** routes, timeline beats for **executed** injects.
3. Add `fixtures/mission_plans/<id>-routes.json` with the same platform ids and waypoint names.
4. Register the row in `catalog.json` with `status: "ready"` (or leave `planned` until the fixture exists).
5. Run `python3 scripts/validate-scenario.py` and `./scripts/run-tests.sh`.

Do not hardcode new `uci.*` topic strings — use `uci_common.topics`. Do not build operator COP here — sim-control stays the engineer panel.

## Related

- OpenSpec: `openspec/specs/o-my-sim/architecture.md`
- Gherkin: `features/scenario-orchestrator.feature`
- MissionPlan ingest: `docs/MISSION-PLAN-INGEST.md`
