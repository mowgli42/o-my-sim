# AGENTS.md — guide for AI coding agents

## Commands

```bash
# Install (from repo root; needs python3-venv + git)
python3 -m venv .venv
.venv/bin/pip install -e packages/uci_common -e 'packages/oms_uci_sim[dev]' fastapi httpx uvicorn redis
# optional vendor refs (network + git; clones into ./vendor by default)
./scripts/vendor-clone.sh
# custom dir: ./scripts/vendor-clone.sh /path/to/vendor

# Test all (scenario smoke + unittest; o-my compat when ../o-my present)
./scripts/run-tests.sh

# Test one file (repo root; module path + package PYTHONPATH)
PYTHONPATH="packages/uci_common/src:packages/oms_uci_sim/src" \
  python3 -m unittest tests.test_scenario_director -v

# Secrets scan (run before commit when touching keys/certs)
bash scripts/scan-secrets.sh .

# Publisher-only stack (recommended — clock, sensors, platform status on Redis UCI bus)
./scripts/run-publishers-stack.sh
# equivalent: docker compose -f docker-compose.publishers.yml up --build

# Sim control panel (:8090; needs scenario-director on :8010)
./scripts/run-publishers-stack.sh -d
./scripts/run-sim-control.sh

# Commlink + platform status slice
docker compose -f docker-compose.publishers.yml up redis commlink-status platform-status-sim

# Scenario fixture smoke only
python3 scripts/validate-scenario.py

# OMS-UCI-SIM CLI smoke
.venv/bin/oms-uci-sim config fixtures/oms_uci_sim/example.yaml

# Beads issue workflow
bd prime && bd ready
```

No dedicated lint script in this repo; rely on `./scripts/run-tests.sh`.

## Hard prohibitions

| Do not | Instead |
|--------|---------|
| Add **fusion, classification, tasking, or F2T2EA** processing as the default sim path for new cross-stack work | Publish `uci.*` messages from publishers here; run processors in **[o-my](https://github.com/mowgli42/o-my)** (see o-my `docs/CROSS-STACK-WALKTHROUGH.md`) |
| Hardcode new **`uci.*` topic strings** in services or tests | Add constants in `packages/uci_common/src/uci_common/topics.py` and import them |
| Build **operator COP / battlespace display** in this repo | Change **[battlespace-manager](https://github.com/mowgli42/battlespace-manager)** (`battlespace-display`); keep **sim-control** (`services/sim-control/`, :8090) as the sim engineer panel only |
| Start **entity-correlator, task-allocator, or kill-chain-service** for the recommended publisher demo | Use `docker-compose.publishers.yml` / `./scripts/run-publishers-stack.sh` only |
| Commit private keys, `*-key.pem`, `*.key`, `.env` secrets, or `BEGIN … PRIVATE KEY` material | Generate locally; run `bash scripts/scan-secrets.sh .` |
| Block the event loop with **`bus.subscribe`** in the main thread of a FastAPI app | Run subscribers in daemon threads or dedicated service processes |
| Change UCI **topic contracts** without updating the lifecycle doc | Edit `docs/o-my-uci-service-lifecycle-and-interop-spec.md` (and message inventory when payloads change) |

## Verify by change type

| Change type | Verify |
|-------------|--------|
| **Publisher** service (`services/*-sensor/`, `scenario-director/`, `platform-status-sim/`, `commlink-status/`) | `./scripts/run-tests.sh`; targeted single-file unittest (same `PYTHONPATH` as Commands); optional `./scripts/run-publishers-stack.sh` smoke |
| **UCI topic / message** (`gw_messages.py`, `topics.py`, XML payloads) | `./scripts/run-tests.sh`; grep `packages/uci_common/src/uci_common/topics.py`; update `docs/o-my-uci-service-lifecycle-and-interop-spec.md` |
| **Scenario / fixture** (`fixtures/scenarios/` + `catalog.json`, mission plans, golden, OMS YAML) | `python3 scripts/validate-scenario.py`; `tests/test_scenario_catalog.py`, `tests/test_scenario_director.py`; load via `OMS_SCENARIO` / `POST /api/scenarios/{id}/load` |
| **Redis bus** ingest, replay, golden sequences | `./scripts/run-tests.sh` (`REDIS_URL` defaults to `memory://` in `run-tests.sh`); integration: `REDIS_URL=redis://127.0.0.1:6379/0` + single-file unittest for `tests.test_golden_bus_replay` when Redis is up |
| **Docker / compose** | `docker compose -f docker-compose.publishers.yml up --build` or `./scripts/run-publishers-stack.sh` |
| **OpenSpec / Gherkin / beads** | Read `openspec/` and `features/`; track implementation with `bd` (`.beads/`), not duplicated prose in this file |

## Source of truth

| What | Where |
|------|-------|
| Living architecture & mission-plan spec | `openspec/project.md`, `openspec/specs/o-my-sim/` |
| Executable acceptance (publishers, sensors, sim-control, mission-plan) | `features/*.feature` |
| Issue backlog & OMS-UCI-SIM epic (`o-my-sim-7a6`) | **beads** — `bd ready`, `bd show <id>`; data under `.beads/` |
| UCI topic lifecycle (Tier B) | `docs/o-my-uci-service-lifecycle-and-interop-spec.md` |
| Message ↔ code map | `docs/OMS-UCI-MESSAGE-INVENTORY.md` |
| Test coverage by service | `docs/TESTING_MATRIX.md` |
| Operator narrative & runbooks | `README.md`, `docs/GULF_WAR_MICROSERVICES.md`, `docs/OMS-UCI-SIM-ROADMAP.md`, `docs/SCENARIO-ORCHESTRATOR.md` |

Do not copy OpenSpec or Gherkin into `AGENTS.md`; link and align code with them.

## House vocabulary

**o-my-sim** — Gulf War scenario orchestration, synthetic sensor feeds, platform status publishers, and shared `uci_common` / `oms_uci_sim` libraries over a **Redis `uci.*` bus** (UCI-shaped XML, prototype Tier B).

**Publishers stack (default)** — `scenario-director`, `*-sensor/` / `*-tracker/`, `platform-status-sim`, optional `commlink-status`; compose file `docker-compose.publishers.yml`. No sim-side correlator or task allocator.

**Legacy processing** — sim-side `entity-correlator`, `task-allocator`, `kill-chain-service`, etc. under `services/`; `docker-compose.gulfwar.yml` is **unsupported** here (still references removed `services/battlespace-display/` — repair tracked separately).

**Scenario catalog** — `fixtures/scenarios/catalog.json` lists ready campaigns (Doolittle, D-Day/Neptune, Linebacker II, Gulf War) and planned follow-ons; each ready row has aircraft/timeline fixture + `fixtures/mission_plans/*-routes.json`. Director timeline drives feed activation; see `docs/SCENARIO-ORCHESTRATOR.md`.

**Gulf scenario** — default catalog entry `gulf_war_1991`; director timeline drives feed activation and injected tracks.

**Cross-stack** — shared Redis with **o-my** fusion/tasking; operator display in **battlespace-manager**, not here.

## Repository map (short)

```text
packages/uci_common/src/uci_common/   topics.py, gw_messages, gulfwar_sim/, correlation (legacy), task_allocator (legacy)
packages/oms_uci_sim/                 DCS Retribution + Open Arsenal path (beads epic o-my-sim-7a6)
services/scenario-director/           sim clock + timeline
services/*-sensor/, *-tracker/      uci.raw.track / uci.signal.report publishers
services/platform-status-sim/       uci.platform.status (+ commlink merge)
services/commlink-status/           uci.commlink.*
services/sim-control/web/           engineer panel :8090
scripts/run-*.sh, run-tests.sh      canonical entrypoints — prefer these over ad-hoc python paths
```

## Agent hygiene

- Run `./scripts/run-tests.sh` after changing package logic, service handlers, topics, or fixtures.
- Stage only files you intentionally modify; preserve unrelated local edits.
- For commlink behavior see `docs/COMMLINK-OMS-INTEGRATION-ROADMAP.md` and `fixtures/commlink_platform_mapping.json`.

Patterns borrowed: [ossrules.md — hard-prohibition](https://ossrules.md/patterns/hard-prohibition), [verification-matrix](https://ossrules.md/patterns/verification-matrix), [single-source](https://ossrules.md/patterns/single-source), [house-vocabulary](https://ossrules.md/patterns/house-vocabulary).