# o-my-sim — architecture (living)

This file closes the **publishers / Gulf War stack** slice of GitHub **#20**. MissionPlan ingest remains in [`spec.md`](spec.md). Gherkin: `features/publishers-stack.feature`, `features/sensors-correlator.feature`, `features/sim-control.feature`.

Code is the source of truth. Planned work is labeled **Planned** and must not be read as shipped.

## Purpose

o-my-sim SHALL publish sensed kinematics, platform status, and scenario clock onto a Redis stand-in for OMS ASB (`uci.*` topics). It SHALL NOT own fusion, COP, or deliberate planning in the **publisher-only** compose. Fusion and tasking live either in **o-my** (cross-stack) or in the **legacy Gulf War processing** compose.

## Topology (implemented)

```text
scenario-director  →  uci.scenario.clock / uci.scenario.event
        ↓
sensor sims        →  uci.raw.track / uci.signal.report
platform-status    →  uci.platform.status (+ mission-plan C2 topics)
        ↓
entity-correlator  →  uci.correlated.entity / uci.correlation.event
                      (Gulf War compose / o-my processors — not publishers.yml)
```

### Publisher-only stack (`docker-compose.publishers.yml`)

Implemented. Clock + sensors + commlink + platform status. No sim-side fusion, tasking, or kill chain.

| Service | Port | Publishes / role |
|---------|------|------------------|
| `redis` | 6379 | Bus |
| `scenario-director` | 8010 | `uci.scenario.clock`, `uci.scenario.event`; `/api/sim/*` |
| `link16-tactical-sensor` | — | `uci.raw.track` (`sourceFeed=LINK16`) |
| `ais-naval-sensor` | — | `uci.raw.track` (AIS surface) |
| `awacs-tracker` | — | `uci.raw.track` (`sourceFeed=AWACS`) |
| `mti-sensor` | — | `uci.raw.track` (ground/surface MTI) |
| `sat-feed-sensor` | — | `uci.signal.report` (IMINT/SIGINT cues) |
| `commlink-status` | — | `uci.commlink.*` from directory XML |
| `platform-status-sim` | — | `uci.platform.status`; MissionPlan activation / TaskCommand ACKs |

Bring-up: `docker compose -f docker-compose.publishers.yml up --build` or `./scripts/run-publishers-stack.sh`.

### Gulf War processing stack (`docker-compose.gulfwar.yml`)

Implemented as a **legacy** full sim-side processing path (prefer publishers + o-my for bus-interop demos). Adds:

| Service | Port | Publishes / role |
|---------|------|------------------|
| `entity-correlator` | 8017 | Fuse `uci.raw.track` + `uci.signal.report` → `uci.correlated.entity` |
| `task-allocator` | 8018 | `uci.task` / `uci.task.status` |
| `kill-chain-service` | 8019 | `uci.killchain.state` |
| `gulfwar-entity-sorter` | 8020 | `uci.threat.picture` |
| `mission-advisor` | 8005 | Suggestions on the attention queue |

Shared libraries: `packages/uci_common` (`gulfwar_sim/`, `correlation.py`, topics).

### Sim control (implemented)

`services/sim-control/web/` is a Svelte panel (`./scripts/run-sim-control.sh`, default `:8090`) that proxies to scenario-director:

- `GET /api/sim/status` — clock, feeds, components, bookmarks
- `POST /api/sim/pause|resume|step|seek` — clock control
- `POST /api/sim/feeds/{feed_id}` — enable/disable a feed
- `POST /api/demo/reset` — rewind scenario

Covered by `tests/test_sim_control.py` and `tests/test_scenario_director.py`.

## UCI topics (implemented names)

Canonical list: `packages/uci_common/src/uci_common/topics.py`.

**Publishers (happy path):** `uci.scenario.clock`, `uci.scenario.event`, `uci.raw.track`, `uci.signal.report`, `uci.platform.status`, `uci.commlink.inventory|status|reservation`.

**Processing / cross-stack:** `uci.correlated.entity`, `uci.correlation.event`, `uci.task`, `uci.task.status`, `uci.killchain.state`, `uci.threat.picture`.

**MissionPlan ingest:** see [`spec.md`](spec.md) and `MISSION_PLAN_INGEST_TOPICS` in `topics.py`.

## OMS-UCI-SIM Phase 0 (implemented)

Package `packages/oms_uci_sim`: YAML config load (`fixtures/oms_uci_sim/example.yaml`), platform/track models, optional DCS Retribution path. Smoke: `tests/test_oms_uci_sim_phase0.py`. This is a **publisher-oriented** program surface, not a second bus.

## Requirements

### Requirement: Scenario director drives the clock

The director SHALL tick simulated time and publish `uci.scenario.clock`. Timeline events SHALL publish `uci.scenario.event` and MAY activate named sensor feeds (e.g. `LINK16-TACTICAL` at T+3 in `gulf_war_1991.json`).

#### Scenario: Clock and feed activation

- **GIVEN** the Gulf War 1991 scenario fixture
- **WHEN** the director ticks through the first minutes
- **THEN** `uci.scenario.clock` advances
- **AND** Link-16 is among active feeds after its inject event

### Requirement: Multi-scenario orchestrator catalog

`fixtures/scenarios/catalog.json` SHALL list selectable campaigns. Ready rows SHALL point at a scenario fixture and an `o-my.mission-plan.routes/v1` mission plan. `scenario-director` SHALL expose `GET /api/scenarios` and `POST /api/scenarios/{id}/load`. Load SHALL reset the clock and publish `uci.scenario.event` with `EventType=SCENARIO_LOAD` so sensor runtimes reload platforms and routes. Default remains `gulf_war_1991` unless `OMS_SCENARIO` / `SCENARIO_ID` is set.

#### Scenario: Operator selects Linebacker

- **GIVEN** the catalog includes `linebacker_1972` as ready
- **WHEN** the operator loads that id
- **THEN** status reports the Linebacker scenario
- **AND** coalition platforms include B-52 and F-105G
- **AND** a linked mission plan file resolves

Authoring guide: `docs/SCENARIO-ORCHESTRATOR.md`. Gherkin: `features/scenario-orchestrator.feature`.

### Requirement: One sensor topic per feed kind

Link-16, AWACS, AIS, and MTI SHALL publish `uci.raw.track`. SAT SHALL publish `uci.signal.report`. Sensors SHALL honor director feed enablement (no publish while the feed is off).

#### Scenario: Link-16 publishes raw tracks when active

- **GIVEN** `LINK16-TACTICAL` is active
- **WHEN** a clock tick arrives
- **THEN** at least one `uci.raw.track` message is published with `sourceFeed=LINK16`

### Requirement: Publishers compose does not fuse

`docker-compose.publishers.yml` SHALL NOT start `entity-correlator`, `task-allocator`, or `kill-chain-service`. Correlation is o-my or the Gulf War compose.

### Requirement: Correlator fuses tracks when present

When `entity-correlator` runs, it SHALL subscribe to `uci.raw.track` and `uci.signal.report` and publish `uci.correlated.entity` (and `uci.correlation.event` on spawn/merge).

### Requirement: Sim control reflects director state

Sim-control SHALL expose pause, resume, step, seek, and feed toggles against scenario-director `/api/sim/*` without owning simulation state itself.

## Planned

- Authoritative MissionPlan **XML** ingest (JSON `uci.route` companion until then) — [`spec.md`](spec.md), GH mission-plan issues.
- Feed-fusion pipeline beyond Phase 0 — `docs/FEED-FUSION-DEMO.md`, beads epic `o-my-sim-7a6`.
- Certified OMS ASB (Redis remains a stand-in).
