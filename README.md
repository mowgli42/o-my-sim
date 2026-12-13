# o-my-sim

Simulation tools split out from [`o-my`](https://github.com/mowgli42/o-my). **Tested against o-my `0.2.0`** (`omy-c2-core-1`) — see [`compat/tested-against.json`](compat/tested-against.json) and run `./scripts/check-omy-compat.py`. This repository is a **prototype battlespace stack** for Gulf War–era scenarios: scenario orchestration, synthetic sensor feeds, track fusion, OMS-style platform tasking, F2T2EA kill chains, commlink-driven subsystem state, and a Svelte operator display — all over a **UCI-shaped message bus** (Redis pub/sub stand-in for OMS ASB).

---

## Capabilities at a glance

| Capability | What it does | Key paths |
|------------|--------------|-----------|
| **Scenario director** | Multi-scenario catalog, timeline, feed activation | `gulfwar_sim/director.py`, `fixtures/scenarios/catalog.json`, [SCENARIO-ORCHESTRATOR.md](docs/SCENARIO-ORCHESTRATOR.md) |
| **Synthetic sensors** | Link-16, AWACS, AIS, MTI, SAT SIGINT/IMINT | `gulfwar_sim/feeds.py`, `services/*-sensor/` |
| **Ground truth vs sensed** | Exact platform routes internally; noisy tracks on the bus | `platform_routes.py`, feed simulators |
| **Entity correlation** | Fuse raw tracks + signals → stable entities | `correlation.py`, `entity-correlator/` |
| **OMS tasking** | Strike / CAP / SEAD assignment with readiness gates | `task_allocator.py`, `task-allocator/` |
| **Commlink integration** | Directory XML → platform comm subsystems (SATCOM, HF, XMPP) | `commlink-status/`, `platform_comm_state.py` |
| **F2T2EA kill chain** | Find–Fix–Track–Target–Engage–Assess state machine | `kill_chain_orchestrator.py`, FKCM UI |
| **Mission advisor** | Rule/LLM suggestions on the attention queue | `mission_advisor_rules.py`, `mission-advisor/` |
| **Battlespace display** | Map, tracks, sources, decisions, assess, kill-chain tabs | **[battlespace-manager](https://github.com/mowgli42/battlespace-manager)** `services/battlespace-display/` |
| **Sim control** | Toggle feeds/components, jump to scenario beats | `services/sim-control/web/`, `./scripts/run-sim-control.sh` |
| **OMS-UCI-SIM** *(in progress)* | DCS Retribution routes + Open Arsenal UCI output + **feed fusion pipeline** | `packages/oms_uci_sim/`, [FEED-FUSION-DEMO.md](docs/FEED-FUSION-DEMO.md), beads epic `o-my-sim-7a6` |

### Design principles

- **UCI-first messaging** — XML payloads on named `uci.*` topics; see [lifecycle spec](docs/o-my-uci-service-lifecycle-and-interop-spec.md).
- **Modular microservices** — Monolith demo (`run-gulfwar-local.py`) or full Docker stack; same contracts.
- **Prototype, not production** — Tier B UCI-Lite headers; Redis not certified ASB; realistic *behavior* over certification.
- **Extend, don't fork** — New sim work (`oms_uci_sim`) wraps existing `uci_common` feeds, routes, and bus code.

---

## Screenshots

### Gulf War operator display

Desert Storm scenario (~90 simulated minutes). Capture with `./scripts/demo-presentation.sh`.

| Battlespace map | Track registry | Sensor sources |
|-----------------|----------------|----------------|
| ![Battlespace map](docs/images/gulfwar-map.png) | ![Tracks](docs/images/gulfwar-tracks.png) | ![Sources](docs/images/gulfwar-sources.png) |

| CAOC decisions / tasking | Kill chain (F2T2EA) | BDA / Assess |
|--------------------------|---------------------|--------------|
| ![Decisions](docs/images/gulfwar-decisions.png) | ![Kill chain](docs/images/gulfwar-killchain.png) | ![Assess](docs/images/gulfwar-assess.png) |

| Mission advisor |
|-----------------|
| ![Advisor](docs/images/gulfwar-advisor.png) |

Staged presentation sequence: [`docs/images/presentation/`](docs/images/presentation/) (ATO → advisor → feeds live → SCUD hunt → SEAD queue → BDA).

### OMS-UCI-SIM program (Phase 0 landed)

Publisher-only reference stack + optional DCS Retribution integration path.

![o-my-sim publisher stack and cross-stack integration](docs/images/oms-uci-sim/architecture-flow.png)

![CLI and beads workflow](docs/images/oms-uci-sim/cli-and-beads.png)

Regenerate: `python scripts/capture-oms-uci-sim-screenshots.py`

## Architecture

Publishers in this repo emit UCI-shaped messages onto Redis. **o-my** fuses and tasks; **battlespace-manager** renders the COP. The architecture-flow image above is the same split.

```mermaid
flowchart LR
  Dir[scenario-director]
  Feeds[sensor feeds]
  Plat[platform-status-sim]
  Bus[(Redis uci.*)]
  Omy[o-my fusion / tasking]
  UI[battlespace-manager displays]
  Ctrl[sim-control :8090]
  Ctrl --> Dir
  Dir --> Bus
  Feeds --> Bus
  Plat --> Bus
  Bus --> Omy
  Omy --> Bus
  Bus --> UI
```

## Sequence — director, sensors, bus, status

```mermaid
sequenceDiagram
  actor Operator
  participant Ctrl as Sim control
  participant Dir as scenario-director
  participant Feed as Sensor publishers
  participant Bus as Redis uci.*
  participant Omy as o-my processors
  participant UI as battlespace-display

  Operator->>Ctrl: Jump to scenario beat / toggle feed
  Ctrl->>Dir: /api/sim/*
  Dir->>Feed: activate timeline event
  Feed->>Bus: uci.sensor / track XML
  Bus->>Omy: subscribe
  Omy->>Bus: correlated entity + tasks
  UI->>Bus: SSE /api/stream picture
  Bus-->>UI: snapshot + deltas
  UI->>Operator: map, rail, kill chain
```

## Remaining / planned

OMS-UCI-SIM Phases 1–7 (Retribution load → UCI output) and remaining Gherkin for sensors/correlator/sim-control. See beads epic `o-my-sim-7a6` and [OMS-UCI-SIM-ROADMAP.md](docs/OMS-UCI-SIM-ROADMAP.md).

---

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -e packages/uci_common -e 'packages/oms_uci_sim[dev]' fastapi httpx uvicorn redis
./scripts/run-tests.sh
```

### Sim control panel (default UI)

```bash
# Requires scenario-director on :8010 (cross-stack or publishers stack)
./scripts/run-publishers-stack.sh -d   # or: cd ../o-my && ./scripts/run-cross-stack-compose.sh -d
./scripts/run-sim-control.sh
# http://127.0.0.1:8090 — proxies to scenario-director /api/sim/* (not battlespace :8004)
```

**Legacy:** `SIM_CONTROL_LEGACY=1 ./scripts/run-sim-control.sh` starts embedded GulfWarEngine on `:8004` (deprecated).

Gulf War **operator display** is in **[battlespace-manager](https://github.com/mowgli42/battlespace-manager)** (`battlespace-display` on :8081). C2 entity map is there too (`entity-display` on :8080).

### Publisher-only stack (recommended — o-my-w19.6)

Sensor feeds and platform status on the UCI bus; fusion and tasking run in **o-my**:

```bash
./scripts/run-publishers-stack.sh
# or: docker compose -f docker-compose.publishers.yml up --build
```

Cross-stack with o-my processors: [o-my CROSS-STACK-WALKTHROUGH](https://github.com/mowgli42/o-my/blob/main/docs/CROSS-STACK-WALKTHROUGH.md).

### Legacy microservice stack (sim-side processing)

```bash
docker compose -f docker-compose.gulfwar.yml --profile publishers --profile legacy up --build
```

Includes **commlink-status** + **platform-status-sim** for comm subsystem enrichment:

```bash
docker compose -f docker-compose.publishers.yml up redis commlink-status platform-status-sim
```

### OMS-UCI-SIM walkthrough (screenshots)

```bash
./scripts/capture-o-my-walkthrough.sh   # o-my base + Gulf War sim + feed fusion
```

See [O-MY-WALKTHROUGH.md](docs/O-MY-WALKTHROUGH.md) for the full tour.

### OMS-UCI-SIM (Phase 0)

```bash
.venv/bin/oms-uci-sim config fixtures/oms_uci_sim/example.yaml
./scripts/vendor-clone.sh          # DCS Retribution + Open Arsenal refs
bd ready                           # next beads task (Phase 1+)
```

---

## Repository map

| Area | Paths |
|------|-------|
| Scenario fixtures | `fixtures/scenarios/` (+ catalog), `fixtures/mission_plans/`, `fixtures/golden/`, `fixtures/oms_uci_sim/` |
| Shared UCI package | `packages/uci_common/` |
| Retribution / UCI sim *(WIP)* | `packages/oms_uci_sim/` |
| Sensor simulators | `services/*-sensor/`, `services/*-tracker/`, `platform-status-sim/` |
| Commlink publisher | `services/commlink-status/` |
| Processing | `entity-correlator/`, `task-allocator/`, `kill-chain-service/` |
| Operator UI | **[battlespace-manager](https://github.com/mowgli42/battlespace-manager)**; sim control `services/sim-control/`; `services/mission-advisor/` |
| Run scripts | `scripts/demo-*.sh`, `scripts/run-gulfwar-*.sh`, `scripts/capture-*.py` |

---

## Documentation

| Doc | Purpose |
|-----|---------|
| [O-MY-WALKTHROUGH.md](docs/O-MY-WALKTHROUGH.md) | **o-my + o-my-sim** demo walkthrough with screenshots |
| [GULF_WAR_SCENARIO.md](docs/GULF_WAR_SCENARIO.md) | Operator narrative — *Hour Before the Storm* |
| [GULF_WAR_MICROSERVICES.md](docs/GULF_WAR_MICROSERVICES.md) | Service map, ports, run commands |
| [FOLLOW_ON_GULF_WAR.md](docs/FOLLOW_ON_GULF_WAR.md) | Architecture and processing design |
| [COMMLINK-OMS-INTEGRATION-ROADMAP.md](docs/COMMLINK-OMS-INTEGRATION-ROADMAP.md) | Commlink Phases 1–5 (Phases 4–5 complete) |
| [OMS-UCI-SIM-ROADMAP.md](docs/OMS-UCI-SIM-ROADMAP.md) | Retribution + Open Arsenal program (Phases 0–7) |
| [OMS-UCI-MESSAGE-INVENTORY.md](docs/OMS-UCI-MESSAGE-INVENTORY.md) | UCI message ↔ o-my-sim mapping |
| [o-my-uci-service-lifecycle-and-interop-spec.md](docs/o-my-uci-service-lifecycle-and-interop-spec.md) | Topics and lifecycle contracts |
| [TESTING_MATRIX.md](docs/TESTING_MATRIX.md) | Test coverage by service/topic |
| [ROADMAP.md](docs/ROADMAP.md) | Phase 1–3 program milestones |
| [AGENTS.md](AGENTS.md) | Guide for AI coding agents |

---

## Issue tracking (beads)

```bash
bd ready              # unblocked work
bd show o-my-sim-7a6  # OMS-UCI-SIM program epic
bd blocked            # dependency status
```

---

The ADS-B prototype remains in [`o-my`](https://github.com/mowgli42/o-my).
