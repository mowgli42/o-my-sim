# Gulf War microservices — sims & processing layer

Implements [FOLLOW_ON_GULF_WAR.md](FOLLOW_ON_GULF_WAR.md) §3 (new/extended services) as separate Redis bus consumers.

**Normative interop** (topics, startup order, lifecycles): [o-my-uci-service-lifecycle-and-interop-spec.md](o-my-uci-service-lifecycle-and-interop-spec.md). **AI agents:** [AGENTS.md](../AGENTS.md).

## Architecture

```text
scenario-director  →  uci.scenario.clock / uci.scenario.event
        ↓
sensor sims        →  uci.raw.track / uci.signal.report / uci.platform.status
        ↓
entity-correlator  →  uci.correlated.entity / uci.correlation.event
```

| Service | Port | Publishes |
|---------|------|-----------|
| `scenario-director` | 8010 | Clock + timeline events |
| `link16-tactical-sensor` | 8011 | Link-16 `uci.raw.track` |
| `ais-naval-sensor` | 8012 | AIS surface tracks |
| `awacs-tracker` | 8013 | AWACS air tracks |
| `mti-sensor` | 8014 | Ground/surface MTI |
| `sat-feed-sensor` | 8015 | SAT `uci.signal.report` cues |
| `platform-status-sim` | 8016 | `uci.platform.status` |
| `entity-correlator` | 8017 | Fused entities + correlation audit |
| `task-allocator` | 8018 | `uci.task` / `uci.task.status` |
| `kill-chain-service` | 8019 | `uci.killchain.state` |
| `gulfwar-entity-sorter` | 8020 | `uci.threat.picture` |
| `gulfwar-engine` / battlespace API | 8004 | Display aggregator (`GULFWAR_EXTERNAL_PROCESSING=1`) |
| `mission-advisor` | 8005 | ISR auto-task, strike suggestions, MCP |

Shared libraries: `gulfwar_sim/`, `correlation.py`, `task_allocator.py`, `kill_chain_orchestrator.py`, `threat_picture.py`

## Run locally

```bash
docker compose -f docker-compose.gulfwar.yml up redis scenario-director link16-tactical-sensor entity-correlator -d
# or all sims:
./scripts/run-gulfwar-sims.sh
```

## Tests

```bash
./scripts/run-tests.sh
# New: test_gulfwar_sim_messages, test_gulfwar_feeds, test_scenario_director, test_entity_correlator
```

## Monolith vs microservices

| Mode | Command | Behavior |
|------|---------|----------|
| **Monolith** | `run-gulfwar-local.py` | Engine runs sensors, correlate, task, kill chain in one process |
| **Microservices** | `run-gulfwar-full-stack.sh` or `./scripts/demo-microservices-stack.sh` | Sims + processing publish **UCI XML** on Redis; display engine ingests (`GULFWAR_EXTERNAL_PROCESSING=1`) |

**Interop contract:** processing services exchange UCI-lite XML on Redis topics (`uci.task`, `uci.killchain.state`, etc.). Operator tasking in microservices mode uses **ScenarioEvent `TASK_REQUEST` XML** → `task-allocator` (`POST /api/task/request` with `Content-Type: application/xml`). The battlespace API still serves JSON/SSE to the Svelte UI.

| Service | UCI XML role |
|---------|----------------|
| `task-allocator` | Consumes `TASK_REQUEST` events; publishes `Task` / `TaskStatus` XML |
| `kill-chain-service` | Subscribes `uci.task` + `uci.task.status`; publishes `KillChainState` XML |
| `entity-correlator` | Publishes `CorrelatedEntity` + `CorrelationEvent` XML |
| `gulfwar-engine` / battlespace API | Subscribes correlated, kill chain, tasks, threat picture, platform status, **`uci.raw.track`**, **`uci.signal.report`**, correlation/scenario events; JSON picture for UI (Fusion Tracks/Sources) |

Battlespace UI and mission advisor work in both modes.

## Coalition OMS fleet (23 platforms)

The scenario loads **`fixtures/scenarios/gulf_war_1991.json`** plus **`coalition_fleet_addon.json`** (fighters, bombers, ISR, tankers, EW). Each platform defines:

- **`route`**: `orbit`, `racetrack`, `transit`, or `cap_station` (see `platform_routes.py`)
- **`capabilities`**: matched by `task-allocator` roles (e.g. `DEEP_STRIKE`, `STRATEGIC_BOMB`, `ISR`)
- **`subsystems`**: published on `uci.platform.status` and shown in the Tasking tab

`platform-status-sim` subscribes to `uci.task` / `uci.task.status` to set **`ActiveTaskID`** and readiness **BLUE** when tasked. Kill-chain phase is shown on the platform card when a task is active.
