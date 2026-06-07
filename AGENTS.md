# AGENTS.md - guide for AI coding agents

## Project context

o-my-sim contains the Gulf War simulation stack split out from `o-my`.
The ADS-B prototype remains in `o-my`; keep this repo focused on scenario,
sensor, fusion, tasking, kill-chain, advisor, and battlespace display tools.

## Repository map

```text
packages/uci_common/src/uci_common/
  gulfwar_sim/                 Scenario director, feeds, sensor runtime
  gulfwar_engine.py            Monolith demo engine
  correlation.py               Track/signal fusion
  task_allocator.py            Platform tasking logic
  kill_chain_orchestrator.py   F2T2EA state machine
  mission_advisor_rules.py     Advisor suggestions

services/
  scenario-director/           Sim clock and timeline events
  *-sensor/, *-tracker/        Simulated feeds
  entity-correlator/           Fusion service
  task-allocator/              Task allocation service
  kill-chain-service/          Kill-chain service
  battlespace-display/         API + Svelte operator UI
  mission-advisor/             Rule/LLM advisor service
```

## Local setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e packages/uci_common fastapi httpx uvicorn redis
```

## Smoke test

```bash
./scripts/run-tests.sh
```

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
