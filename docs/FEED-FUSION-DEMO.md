# Feed fusion demo — external feeds + OMS platform correlation

**Phase:** OMS-UCI-SIM feed ingest / fusion (review build for tonight)

## What this demonstrates

Multi-source **external sensor feeds** are ingested, mapped to UCI-lite XML message types, fused by the shared `CorrelationEngine`, and **linked to OMS platform telemetry** from the coalition fleet catalog.

```text
LINK16 / AWACS / MTI / AIS / SAT_SIGINT  (SensedTrack / SensorObservation)
        │
        ▼
oms_uci_sim.mappers  →  RawTrackUpdate / SignalReport
        │
        ▼
FeedFusionPipeline  →  CorrelationEngine (merge, spawn, cue assoc)
        │
        ├── uci.raw.track / uci.signal.report / uci.correlated.entity (published XML)
        │
        └── PlatformRegistry + platform_linker  →  entity ↔ OMS platform_id
```

## Run the demo

```bash
# Full narrative output
python3 scripts/run-feed-fusion-demo.py

# CLI (same pipeline)
PYTHONPATH=packages/uci_common/src:packages/oms_uci_sim/src \
  python3 -m oms_uci_sim.cli fuse-demo

# Unit + interface tests
./scripts/run-tests.sh
python3 -m unittest tests.test_feed_fusion_pipeline tests.test_oms_uci_sim_mappers -v
```

## Fixture

[`fixtures/oms_uci_sim/feed_fusion_demo.json`](../fixtures/oms_uci_sim/feed_fusion_demo.json)

| Feed | Role in demo |
|------|----------------|
| LINK16 | OPFOR MiG-29 track (spawns entity) |
| AWACS | Nearby OPFOR track (merges with LINK16) |
| MTI | SCUD launcher ground track |
| SAT_SIGINT | Ellipse cue associating with MTI entity |
| AIS | OPFOR surface tanker (separate entity) |
| LINK16 (coalition) | Friendly F-15 near OMS `COAL-F15C-03` (platform link) |

OMS platform status for `EAGLE03` is loaded from the coalition fleet fixture and correlated with the friendly track.

## Key modules

| Module | Path |
|--------|------|
| Mappers | `packages/oms_uci_sim/src/oms_uci_sim/mappers.py` |
| Fusion pipeline | `packages/oms_uci_sim/src/oms_uci_sim/feed_fusion.py` |
| Platform registry | `packages/oms_uci_sim/src/oms_uci_sim/platform_registry.py` |
| OMS linker | `packages/oms_uci_sim/src/oms_uci_sim/platform_linker.py` |
| Correlation engine (reuse) | `packages/uci_common/src/uci_common/correlation.py` |

## Tests

| Test module | Covers |
|-------------|--------|
| `test_oms_uci_sim_mappers.py` | SensedTrack → RawTrackUpdate XML round-trip |
| `test_feed_fusion_pipeline.py` | Merge, cue assoc, OMS link, golden sequence, bus interface checks |
| `test_entity_correlator.py` | (existing) correlator unit logic |
| `test_external_fusion_display.py` | (existing) display ingest in microservices mode |

Golden fixture: [`fixtures/golden/feed_fusion_multisource_sequence.json`](../fixtures/golden/feed_fusion_multisource_sequence.json)

## Redis microservices path

Publish feeds to the live Redis bus (entity-correlator fuses; battlespace display ingests):

```bash
# One-shot fixture batch (offline pipeline → Redis)
REDIS_URL=redis://localhost:6379/0 python3 scripts/run-feed-fusion-redis.py --mode fixture

# Retribution ground-truth sensed feeds at T+15
REDIS_URL=redis://localhost:6379/0 python3 scripts/run-feed-fusion-redis.py --mode retribution --sim-minutes 15
```

**Docker compose** includes `feed-fusion-publisher` on port **8021**:

```bash
docker compose -f docker-compose.gulfwar.yml up feed-fusion-publisher entity-correlator gulfwar-engine redis scenario-director
```

The publisher subscribes to `uci.scenario.clock`, advances Retribution ground truth, and publishes `uci.raw.track`, `uci.signal.report`, and `uci.platform.status`.

## Battlespace display — OMS platform fusion panel

The **Sources** tab now includes an **OMS platform fusion** grid (`PlatformContextPanel.svelte`) showing entity ↔ platform links with readiness, fuel, and subsystems. Exposed via `platform_context` on `/api/picture` and `/api/stream`.

## Review checklist

1. Run `python3 scripts/run-feed-fusion-demo.py` — confirm 5 feeds, ≥4 entities, MERGE + CUE_ASSOC events.
2. Confirm OMS platform link: coalition entity → `COAL-F15C-03` / `EAGLE03`.
3. `./scripts/run-tests.sh` passes including new feed-fusion tests.
4. Optional: start Redis stack and verify correlator microservice path (`GULF_WAR_MICROSERVICES.md`).
