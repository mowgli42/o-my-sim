# o-my roadmap — phases and milestones

**Status:** Living document (aligned with Grok review, May 2026)  
**Normative interop:** [o-my-uci-service-lifecycle-and-interop-spec.md](o-my-uci-service-lifecycle-and-interop-spec.md)  
**Compliance tiers:** [UCI_COMPLIANCE_TIERS.md](UCI_COMPLIANCE_TIERS.md)  
**Agent guide:** [AGENTS.md](../AGENTS.md)

This repo uses **focused Cursor branches** for rapid iteration. The table below maps branches to roadmap work; merge order is not strict, but **Phase 1** capabilities should stay green on `main` before relying on Phase 2 microservices in production demos.

---

## Phase overview

| Phase | Goal | Exit criteria | Status |
|-------|------|---------------|--------|
| **Phase 1** | Local **F2T2EA** simulation with **mock / UCI-shaped** messages | ADS-B MVP + Gulf War monolith demo; FKCM datagrid + map; kill-chain workflow tests | **Largely done** |
| **Phase 2** | **UCI-compliant service bus & lifecycle** (composable services, documented topics, golden replay) | Microservice Profile C; lifecycle spec; testing matrix; optional service registry | **In progress** ([PR #10](https://github.com/mowgli42/o-my/pull/10)) |
| **Phase 3** | **Interop with real Open Arsenal** services / AMS GRA / A-GRA | OMS ASB binding; XSD validation; mTLS; live catalog alignment | **Planned** |

```mermaid
flowchart LR
  P1[Phase 1: F2T2EA demo] --> P2[Phase 2: Bus + lifecycle]
  P2 --> P3[Phase 3: Open Arsenal interop]
```

---

## Phase 1 — Local F2T2EA simulation (done / maintain)

**Deliverables**

| Item | Location | Notes |
|------|----------|-------|
| ADS-B sensor → sorter → display | `services/ads-b-sensor`, `entity-sorter`, `entity-display` | `uci.entity` / `uci.entity.notification` |
| Gulf War battlespace engine | `gulfwar_engine.py`, `fixtures/scenarios/gulf_war_1991.json` | Desert Storm timeline, HVTs, feeds |
| FKCM datagrid + map sync | `fkcm.py`, `KillChainPanel.svelte` | F2T2EA phases, BDA column, row flags |
| F2T2EA workflow tests | `tests/test_kill_chain_task_workflow.py`, `test_fkcm.py` | Task must not disappear across phases |
| Operator demo scripts | `scripts/demo-presentation.sh`, `run-gulfwar-local.py` | Single-process path |

**Grok alignment:** Builds the FKCM + ADS-B + entity sorting/display demo spec’d earlier.

**Remaining Phase 1 polish (optional)**

- Emergency squawk highlight (7700/7500/7600) on ADS-B map — [DEMO_PLAN.md](DEMO_PLAN.md)
- Convert `open-arsenal-msg.md` samples to validated golden XML — see [fixtures/golden/](fixtures/golden/)

---

## Phase 2 — Service bus & lifecycle (in progress)

**Deliverables**

| Item | Location | Notes |
|------|----------|-------|
| Redis pub/sub ASB stand-in | `bus.py`, `topics.py` | Named channels `uci.*` |
| Gulf War microservices | `services/scenario-director`, sensor sims, processing layer | [GULF_WAR_MICROSERVICES.md](GULF_WAR_MICROSERVICES.md) |
| Lifecycle & topic matrix | [o-my-uci-service-lifecycle-and-interop-spec.md](o-my-uci-service-lifecycle-and-interop-spec.md) | Startup order, task/kill-chain lifecycles |
| UCI-Lite message headers | `gw_messages.py`, `messages.py` | Tier B — see compliance doc |
| External processing mode | `GULFWAR_EXTERNAL_PROCESSING=1` | Engine as display aggregator |
| CI Redis integration | `.github/workflows/ci.yml` `integration-redis` | Bus ingest smoke |
| Automated golden replay | `fixtures/golden/`, `tests/test_golden_bus_replay.py` | Message-driven F2T2EA sequence |
| Testing matrix | [TESTING_MATRIX.md](TESTING_MATRIX.md) | Per-service test coverage map |

**Grok gaps addressed in this phase**

| Risk | Mitigation |
|------|------------|
| No top-level roadmap | This document |
| UCI “Lite” undefined | [UCI_COMPLIANCE_TIERS.md](UCI_COMPLIANCE_TIERS.md) |
| No inter-service test matrix | [TESTING_MATRIX.md](TESTING_MATRIX.md) |
| Manual-only testing | Golden replay tests + existing 69+ unit tests |
| Documentation debt | README, AGENTS.md, lifecycle spec, HANDOFF |

**Phase 2 gaps (explicit backlog)**

| Gap | Priority | Target |
|-----|----------|--------|
| Service **registration & heartbeats** on bus | P2 | `uci.service.announce` / `uci.service.heartbeat` topics + director or registry service |
| **CorrelationID** on all Gulf War messages | P2 | Extend `gw_messages._header`; golden fixtures |
| **SenderID** + security classification tags | P3 | Full UCI 2.5 header profile |
| Kill-chain transitions **only** from bus messages (no `threading.Timer` shortcuts) | P2 | Refactor monolith `gulfwar_engine` task timers → published `uci.task.status` |
| GitHub **project board** / issues for inter-service contracts | P2 | Track topic matrix changes per release |
| Open Arsenal **release alignment** | P3 | Pin OMS/UCI catalog version in CI |

---

## Phase 3 — Open Arsenal / enterprise interop (planned)

**Goals**

- Replace Redis with **OMS Abstract Service Bus** (or certified mock ESB) while keeping topic names stable.
- **XSD validation** against program schema (`schemas/uci-lite/omy-gulfwar.xsd`, namespace OMY-GW-1) — branch `cursor/uci-lite-tier-b-384f` is the schema landing target.
- Interop test harness against **AMS GRA / A-GRA** or published Open Arsenal reference services.
- Production concerns: mTLS, multi-tenant security, durable log (Kafka) — defer unless demo explicitly requires.

**References**

- Open Arsenal: https://gitlab.com/open-arsenal  
- UCI 2.5 standard: https://gitlab.com/open-arsenal/uci/standard  
- OMS ASB: https://gitlab.com/open-arsenal/oms/standard  

---

## Branch map (Cursor iteration)

| Branch | Theme | Roadmap phase |
|--------|-------|---------------|
| `cursor/datagrid-tasking-demo-scale-f86d` | Scaled datagrids, mission tabs | 1 |
| `cursor/demo-plan-uci-bus-384f` | UCI bus demo plan | 1 → 2 |
| `cursor/uci-lite-tier-b-384f` | Program XSD (Tier B schema) | 2 → 3 |
| `cursor/gulf-war-follow-on-384f` | Gulf War design landing | 1 |
| `cursor/gulfwar-sims-orchestrator-f86d` | Sims + processing microservices | 2 — [PR #10](https://github.com/mowgli42/o-my/pull/10) |
| `cursor/p1-p2-advisor-bus-f86d` | Advisor bus, MCP stdio, dismiss/snooze | 2 — [PR #8](https://github.com/mowgli42/o-my/pull/8) |
| `cursor/ixdf-ui-mission-thread-f86d` | Mission thread UI | 1 |

---

## Milestone checklist (operator-visible)

- [x] `./scripts/demo-presentation.sh` — full monolith F2T2EA demo  
- [x] `./scripts/run-gulfwar-full-stack.sh` — microservice stack  
- [x] `./scripts/run-tests.sh` — 69+ tests  
- [x] FKCM: `bda_miss`, `awaiting_tasking`, `recent_update` row flags  
- [ ] Service discovery heartbeats on bus  
- [ ] Monolith task progression via bus-only (no local timers)  
- [ ] Full UCI 2.5 XSD CI gate  
- [ ] Open Arsenal live interop harness  

---

## How to update this roadmap

1. When a phase item ships, move it to **done** and link the PR.  
2. New bus topics → update lifecycle spec §4 and [TESTING_MATRIX.md](TESTING_MATRIX.md).  
3. New compliance fields → update [UCI_COMPLIANCE_TIERS.md](UCI_COMPLIANCE_TIERS.md).  
4. Cloud agents: mention roadmap phase in PR description.
