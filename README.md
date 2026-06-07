# o-my-sim

Simulation tools split out from `o-my`.

This repository contains the Gulf War battlespace stack: scenario orchestration,
sensor simulators, correlation/tasking/kill-chain processing, the mission advisor,
and the Svelte battlespace display.

## What is here

| Area | Paths |
|------|-------|
| Scenario fixtures | `fixtures/scenarios/`, `fixtures/golden/` |
| Shared UCI-lite package | `packages/uci_common/` |
| Sensor simulators | `services/*-sensor/`, `services/*-tracker/`, `services/platform-status-sim/` |
| Processing services | `services/entity-correlator/`, `services/task-allocator/`, `services/kill-chain-service/`, `services/gulfwar-entity-sorter/` |
| Operator UI and advisor | `services/battlespace-display/`, `services/mission-advisor/` |
| Run scripts | `scripts/run-gulfwar-*.sh`, `scripts/demo-*.sh` |

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -e packages/uci_common fastapi httpx uvicorn redis
./scripts/run-tests.sh
```

Run the single-process demo:

```bash
./scripts/demo-presentation.sh
```

Run the microservice stack:

```bash
./scripts/run-gulfwar-full-stack.sh
```

With Docker/Compose available:

```bash
docker compose -f docker-compose.gulfwar.yml up --build
```

## Documentation

- `docs/GULF_WAR_MICROSERVICES.md` - service map, ports, and run commands
- `docs/GULF_WAR_SCENARIO.md` - operator scenario walkthrough
- `docs/FOLLOW_ON_GULF_WAR.md` - architecture and processing design
- `docs/o-my-uci-service-lifecycle-and-interop-spec.md` - topics and lifecycle contracts
- `docs/TESTING_MATRIX.md` - test coverage by service/topic

The ADS-B prototype remains in `o-my`.
