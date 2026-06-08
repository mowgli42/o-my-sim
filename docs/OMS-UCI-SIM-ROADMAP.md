# OMS-UCI-SIM roadmap — DCS Retribution + Open Arsenal integration

## Strategic goal

Extend **o-my-sim** with a modular Python simulator (`oms_uci_sim`) that:

- Loads or generates realistic missions via **DCS Retribution** and **pydcs**
- Simulates OMS-compliant platforms (fighters, AWACS, satellite proxies)
- Generates synthetic AWACS radar tracks and satellite ISR/collection data
- Outputs **UCI-compliant messages** for C2/sensor interoperability
- Supports time-synchronized simulation with **ground-truth vs. sensed-data** separation
- Integrates with the existing Gulf War microservice stack rather than replacing it

```text
DCS Retribution / pydcs campaign
        |
        v
oms_uci_sim ground-truth provider
        |
        +--> OMS platform layer (position, capabilities, health)
        |
        +--> AWACS / satellite feed simulators (noisy sensed data)
        |
        v
UCI message serializers (TrackReport, PlatformStatus, SensorObservation)
        |
        v
Output: files | Redis uci.* topics | replay
        |
        v
Existing o-my-sim services (correlator, task-allocator, battlespace-display)
```

## Reuse map — do not reinvent

| New work | Existing o-my-sim asset | Action |
|----------|-------------------------|--------|
| Ground-truth motion | `platform_routes.py`, `gulfwar_sim/motion.py` | Extend with Retribution waypoint interpolation |
| AWACS / SAT feeds | `gulfwar_sim/feeds.py`, `mock_feed.py` | Subclass or wrap; keep UCI-lite `RawTrackUpdate` / `SignalReport` |
| Scenario timeline | `gulfwar_sim/director.py`, `scenario.py` | Retribution adapter feeds director; keep timeline events |
| UCI XML output | `messages.py`, `gw_messages.py` | Map to Open Arsenal schemas; keep Redis topic names in `topics.py` |
| Sim orchestrator | `gulfwar_engine.py` | Wrap or delegate; preserve monolith + microservice modes |
| Bus publish | `bus.py`, `memory_bus.py`, `topics.py` | Primary real-time output path |
| Platform status | `platform-status-sim`, `PlatformStatusReport` | OMS platform layer publishes here |
| Geo / coverage | `geo.py` (`haversine_nm`, `point_in_ellipse_nm`) | AWACS scan volumes, satellite footprints |
| Operator UI | `battlespace-display` | Phase 6 dashboard hook; no parallel UI unless needed |
| Commlink subsystems | `platform_comm_state.py`, commlink fixtures | Keep; orthogonal to Retribution routes |
| Tests / CI | `scripts/run-tests.sh`, `tests/` | Add `oms_uci_sim` test module alongside existing |

**New package location:** `packages/oms_uci_sim/` (depends on `uci_common`, not a fork).

**Reference repos (clone under `vendor/` or document as submodule):**

- https://github.com/dcs-labs/dcs_retribution (mission generation, campaign JSON)
- https://github.com/open-arsenal/uci (schemas, message definitions)
- https://github.com/open-arsenal/oms (platform/service models)
- pydcs: https://github.com/pydcs/dcs

## Phases

### Phase 0 — Setup & exploration

| # | Deliverable | Reuse |
|---|-------------|-------|
| 0.1 | Vendor clone script + pin versions | — |
| 0.2 | `packages/oms_uci_sim` skeleton (pyproject, src layout) | Mirror `uci_common` layout |
| 0.3 | Dependencies: pydcs, pydantic v2, lxml, pyyaml, typer | Add to package extras |
| 0.4 | UCI/OMS message inventory doc | Extend `open-arsenal-msg.md` |
| 0.5 | Pydantic models: Platform, Track, SensorObservation | Align with `gw_messages` dataclasses |
| 0.6 | CLI skeleton + YAML config loader | — |

**Exit:** `oms-uci-sim --help` runs; models import; inventory doc lists target message types.

### Phase 1 — DCS Retribution integration

| # | Deliverable | Reuse |
|---|-------------|-------|
| 1.1 | RetributionLoader / MissionAdapter | New; outputs scenario JSON shape |
| 1.2 | Platform extraction (type, callsign, route, spawn times) | Map to `platform_routes` patterns |
| 1.3 | GroundTruthProvider: `position_at(t)` | Extend `advance_coalition_platform` logic |
| 1.4 | External assets config (AWACS racetrack, sat passes) | YAML alongside Retribution output |
| 1.5 | Gulf War sample campaign fixture | `fixtures/scenarios/` |

**Exit:** Given campaign JSON, ground-truth positions at sim time T match interpolated routes.

### Phase 2 — OMS platform simulation layer

| # | Deliverable | Reuse |
|---|-------------|-------|
| 2.1 | `OMSPlatform` ABC + Fighter / AWACS / SatelliteProxy | — |
| 2.2 | OMS capability/service model from Open Arsenal | Cross-ref OMS repo |
| 2.3 | State update: routes, orbit, orbital schedule | `platform_routes`, GroundTruthProvider |
| 2.4 | PlatformRegistry (query by id/type) | — |

**Exit:** Registry returns correct platform state at any sim time.

### Phase 3 — AWACS & satellite feed simulation

| # | Deliverable | Reuse |
|---|-------------|-------|
| 3.1 | AWACSFeedSimulator (interval scan, detection model) | Extend `feeds.awacs_track` |
| 3.2 | SatelliteFeedSimulator (pass windows, area reports) | Extend `feeds` signal/IMINT patterns |
| 3.3 | Feed config: coverage, noise, PD, classification | YAML + Pydantic |
| 3.4 | Ground-truth vs sensed separation | Explicit types in models |

**Exit:** Feeds emit noisy tracks only for platforms in coverage; ground truth never leaks to output.

### Phase 4 — UCI message generation & output

| # | Deliverable | Reuse |
|---|-------------|-------|
| 4.1 | UCI serializers (TrackReport, PlatformStatus, SensorObservation) | Extend `messages.py` / `gw_messages.py` |
| 4.2 | Mappers: sim track → UCI, platform → PlatformStatus | — |
| 4.3 | File output (timestamped streams) | — |
| 4.4 | Redis pub/sub output via `bus.py` | Existing `topics.py` constants |
| 4.5 | Replay mode from recorded logs | Pattern from golden replay tests |

**Exit:** Generated XML validates against Open Arsenal samples; publishes on `uci.raw.track`, `uci.platform.status`.

### Phase 5 — Simulation orchestrator

| # | Deliverable | Reuse |
|---|-------------|-------|
| 5.1 | `Simulator` class: load scenario, time loop | Wrap `gulfwar_engine` / `ScenarioDirector` |
| 5.2 | Time modes: real-time, accelerated, discrete step | — |
| 5.3 | Config: compression, start/end, seeds, output dir | YAML from Phase 0 |
| 5.4 | Progress reporter, pause/step hooks | — |

**Exit:** `oms-uci-sim run --config gulf_war.yaml` produces UCI output for full scenario duration.

### Phase 6 — Toolset integration & visualization

| # | Deliverable | Reuse |
|---|-------------|-------|
| 6.1 | Importable library API | `oms_uci_sim` public exports |
| 6.2 | KML/GeoJSON export (routes + tracks) | `geo.py` helpers |
| 6.3 | battlespace-display / microservice wiring | `docker-compose.gulfwar.yml` |
| 6.4 | Gulf War end-to-end example (AWACS + strike + SAT ISR) | Full stack demo script |
| 6.5 | Optional FastAPI status endpoint | Lightweight; battlespace-display is primary UI |

**Exit:** `./scripts/demo-oms-uci-sim.sh` runs Retribution scenario through existing stack.

### Phase 7 — Validation, testing, documentation

| # | Deliverable | Reuse |
|---|-------------|-------|
| 7.1 | Schema validation against Open Arsenal XSD/samples | CI gate |
| 7.2 | Unit tests: interpolation, feeds, serialization | `tests/test_oms_uci_sim_*.py` |
| 7.3 | E2E: Retribution load → sim → valid UCI output | Golden fixture |
| 7.4 | README quickstart + extension guide | Update `AGENTS.md` repo map |
| 7.5 | Future notes: DIS bridge, additional sensor types | Code comments only |

**Exit:** `./scripts/run-tests.sh` green; docs complete; all beads Phase 0–7 issues closed.

## Dependency graph

```mermaid
flowchart TD
  P0[Phase 0: Setup] --> P1[Phase 1: Retribution]
  P1 --> P2[Phase 2: OMS platforms]
  P2 --> P3[Phase 3: Feeds]
  P0 --> P4[Phase 4: UCI output]
  P3 --> P4
  P4 --> P5[Phase 5: Orchestrator]
  P1 --> P5
  P2 --> P5
  P3 --> P5
  P5 --> P6[Phase 6: Integration]
  P6 --> P7[Phase 7: Validation]
  P4 --> P7
  P3 --> P7
```

## Beads tracking

All work is tracked in beads under epic **OMS-UCI-SIM**. Run:

```bash
bd ready                    # next unblocked task
bd show o-my-sim-<id>       # phase detail
bd blocked                  # dependency status
```

## Acceptance criteria (program)

- Retribution-derived routes drive ground truth; sensed feeds are separately configurable.
- UCI messages publish on existing `uci.*` topics and validate against Open Arsenal artifacts.
- Existing Gulf War microservices consume output without topic changes.
- Clear extension points for DIS Entity State PDUs later.
- Prototype quality: modular, typed, tested — not production-hardened.
