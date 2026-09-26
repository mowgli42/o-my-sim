# AGENTS.md - guide for AI coding agents

## Project context

o-my-sim contains the Gulf War simulation stack split out from `o-my`.
Operator web displays live in **battlespace-manager**; keep this repo focused on scenario,
sensor feeds, and platform publishers. **Fusion, classification, tasking, and F2T2EA belong in o-my**
(see [o-my UCI-BUS-ARCHITECTURE](https://github.com/mowgli42/o-my/blob/main/docs/UCI-BUS-ARCHITECTURE.md)).

## Publisher vs legacy processing

| Role | Services | Compose |
|------|----------|---------|
| **Publishers (default)** | scenario-director, `*-sensor/`, platform-status-sim | `docker-compose.publishers.yml` |
| **Legacy processing** | entity-correlator, task-allocator, kill-chain-service, gulfwar-entity-sorter, gulfwar-engine, mission-advisor | `docker-compose.gulfwar.yml --profile legacy` |

Cross-stack with o-my processors: o-my `docs/CROSS-STACK-WALKTHROUGH.md` (shared Redis; no sim-side correlator).

## Repository map

```text
packages/uci_common/src/uci_common/
  gulfwar_sim/                 Scenario director, feeds, sensor runtime
  gulfwar_engine.py            Monolith demo engine
  correlation.py               Track/signal fusion
  task_allocator.py            Platform tasking logic
  commlink_messages.py         Commlink inventory/status/reservation XML (from o-my)
  commlink_mapping.py          Directory contact → platform, resource → subsystem
  platform_comm_state.py       Ingest uci.commlink.* into per-platform state
  kill_chain_orchestrator.py   F2T2EA state machine
  mission_advisor_rules.py     Advisor suggestions

services/
  scenario-director/           Sim clock and timeline events
  *-sensor/, *-tracker/        Simulated feeds (publish uci.raw.track / uci.signal.report)
  platform-status-sim/         OMS platform status publisher (uci.platform.status)
  commlink-status/             Directory-driven commlink publisher (standalone publishers stack)
  sim-control/web/             Lightweight sim engineer panel (:8090)

  # Legacy — sim-side processing (use o-my processors instead; profile `legacy` only)
  entity-correlator/           Fusion service → migrate to o-my entity-fusion
  task-allocator/              Task allocation → migrate to o-my target-allocator
  kill-chain-service/          Kill-chain → migrate to o-my f2t2ea-orchestrator
  gulfwar-entity-sorter/       Threat picture → migrate to o-my entity-sorter
  gulfwar-engine/              Monolith battlespace API (battlespace-manager owns display)
  mission-advisor/             Advisor (optional; bus topic uci.agent.suggestion)
```

## Local setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e packages/uci_common -e 'packages/oms_uci_sim[dev]' fastapi httpx uvicorn redis
./scripts/vendor-clone.sh   # optional: DCS Retribution + Open Arsenal refs
```

## Smoke test

```bash
./scripts/run-tests.sh
```

## Publisher-only stack (recommended)

Sensor feeds and platform status on the UCI bus — **no sim-side correlator or task allocator**:

```bash
./scripts/run-publishers-stack.sh
# or: docker compose -f docker-compose.publishers.yml up --build
```

Pair with **o-my** processors on shared Redis: see o-my `docs/CROSS-STACK-WALKTHROUGH.md`.

## Legacy full sim stack

Sim-side fusion, tasking, kill chain, and embedded battlespace engine (deprecated for bus-interop):

```bash
docker compose -f docker-compose.gulfwar.yml --profile publishers --profile legacy up --build
```

## Commlink integration (Phases 4–5)

`platform-status-sim` subscribes to `uci.commlink.inventory`, `.status`, and `.reservation` and merges comm subsystem state into `PlatformStatusReport.subsystems` via `fixtures/commlink_platform_mapping.json`. `task_allocator` and `task_readiness` gate strike/CAP roles on comm availability.

```bash
docker compose -f docker-compose.publishers.yml up redis commlink-status platform-status-sim
```

See `docs/COMMLINK-OMS-INTEGRATION-ROADMAP.md`.

## OMS-UCI-SIM (DCS Retribution + Open Arsenal)

New simulator package `packages/oms_uci_sim/` extends (not replaces) `uci_common`.
Reuse `platform_routes`, `gulfwar_sim/feeds`, `gw_messages`, `bus`, and existing microservices.

```bash
bd ready                    # next unblocked OMS-UCI-SIM task
bd show o-my-sim-7a6        # program epic
```

See `docs/OMS-UCI-SIM-ROADMAP.md` and beads epic `o-my-sim-7a6`.

## Agent notes

- Run tests after changing package logic, service handlers, topics, or fixtures.
- Topic constants live in `uci_common/topics.py`; do not hardcode new topic strings.
- `bus.subscribe` blocks; run subscribers in daemon threads or managed service processes.
- Update `docs/o-my-uci-service-lifecycle-and-interop-spec.md` when topic contracts change.
- Preserve existing local user changes; stage only files you intentionally modify.

## Issue Tracking

This project uses **bd (beads)** for issue tracking. Run `bd prime` for workflow context, or install hooks with `bd hooks install` for automatic context injection.

Quick reference:

- `bd ready` - find unblocked work
- `bd create "Title" --type task --priority 2` - create an issue
- `bd close <id>` - close completed work
- `bd dolt push` - push Beads data when using a shared Beads remote

For full workflow details, run `bd prime`.

## Secrets

Do not commit private keys, *-key.pem, *.key, .env secrets, or BEGIN … PRIVATE KEY. Generate locally; gitignore keys.
