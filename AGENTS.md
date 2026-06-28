# AGENTS.md - guide for AI coding agents

## Project context

o-my-sim contains the Gulf War simulation stack split out from `o-my`.
Operator web displays live in **battlespace-manager**; keep this repo focused on scenario,
sensor, fusion, tasking, kill-chain, advisor, and sim-control tools.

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
  *-sensor/, *-tracker/        Simulated feeds
  entity-correlator/           Fusion service
  task-allocator/              Task allocation service
  kill-chain-service/          Kill-chain service
  sim-control/web/             Lightweight sim engineer panel (:8090)
  mission-advisor/             Rule/LLM advisor service
  platform-status-sim/         OMS platform status + commlink subscriber
  commlink-status/             Directory-driven commlink publisher (o-my contract)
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

## Commlink integration (Phases 4–5)

`platform-status-sim` subscribes to `uci.commlink.inventory`, `.status`, and `.reservation` and merges comm subsystem state into `PlatformStatusReport.subsystems` via `fixtures/commlink_platform_mapping.json`. `task_allocator` and `task_readiness` gate strike/CAP roles on comm availability.

```bash
docker compose -f docker-compose.gulfwar.yml up redis commlink-status platform-status-sim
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
