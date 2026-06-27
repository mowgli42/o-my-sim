# Inter-service testing matrix

**Related:** [ROADMAP.md](ROADMAP.md), [o-my-uci-service-lifecycle-and-interop-spec.md](o-my-uci-service-lifecycle-and-interop-spec.md), [UCI_COMPLIANCE_TIERS.md](UCI_COMPLIANCE_TIERS.md)

This matrix tracks **what is tested** vs **what each service publishes/subscribes**. Update when adding topics or services.

**Run all unit tests:** `./scripts/run-tests.sh`  
**CI:** `.github/workflows/ci.yml` (unit + `integration-redis`)

---

## Test types

| Type | Description | When to add |
|------|-------------|-------------|
| **XML-RT** | Build → parse round-trip | Every new message type in `gw_messages.py` |
| **Unit** | Pure logic (orchestrator, allocator, FKCM) | Business rules without bus |
| **Workflow** | In-process engine helpers | End-to-end F2T2EA in monolith |
| **Golden** | Fixture-driven message sequence | Normative lifecycle transitions |
| **Bus-Redis** | Real Redis pub/sub | Ingest/subscribe smoke |
| **HTTP** | `/health`, API snapshots | Each FastAPI service |
| **UI** | Manual / future Playwright | Display panels |

---

## Service × test coverage

Legend: ✅ covered · ◐ partial · ⬜ not yet · — n/a

| Service | Port | XML-RT | Unit | Workflow | Golden | Bus-Redis | HTTP |
|---------|------|--------|------|----------|--------|-----------|------|
| `ads-b-sensor` | — | ◐ | ⬜ | — | ⬜ | ⬜ | — |
| `entity-sorter` | — | ◐ | ✅ `test_entity_sorter` | — | ⬜ | ⬜ | — |
| `entity-display-api` | 8003 | ◐ | ✅ `test_entity_display_api` | — | ⬜ | ⬜ | ◐ |
| `scenario-director` | 8010 | ✅ | ✅ `test_scenario_director` | — | ⬜ | ⬜ | ◐ |
| `link16-tactical-sensor` | 8011 | ✅ feeds | ⬜ | — | ⬜ | ⬜ | ◐ |
| `ais-naval-sensor` | 8012 | ✅ feeds | ⬜ | — | ⬜ | ⬜ | ◐ |
| `awacs-tracker` | 8013 | ✅ feeds | ⬜ | — | ⬜ | ⬜ | ◐ |
| `mti-sensor` | 8014 | ✅ feeds | ⬜ | — | ⬜ | ⬜ | ◐ |
| `sat-feed-sensor` | 8015 | ✅ feeds | ⬜ | ⬜ | ⬜ | ⬜ | ◐ |
| `platform-status-sim` | 8016 | ◐ | ⬜ | — | ⬜ | ⬜ | ◐ |
| `entity-correlator` | 8017 | ✅ | ✅ `test_entity_correlator` | — | ⬜ | ⬜ | ◐ |
| `feed-fusion-publisher` | 8021 | ✅ feeds | ✅ `test_retribution_ground_truth` | — | ✅ `feed_fusion_multisource` | ◐ Redis | ◐ |
| `oms_uci_sim` feed fusion | — | ✅ `test_oms_uci_sim_mappers` | ✅ `test_feed_fusion_pipeline` | — | ✅ `feed_fusion_multisource` | ◐ ingest | — |
| `task-allocator` | 8018 | ◐ | ✅ `test_task_allocator`, `test_tst_task_allocation` | — | ✅ chain | ⬜ | ◐ |
| `kill-chain-service` | 8019 | ◐ | ✅ `test_kill_chain_orchestrator` | — | ✅ chain | ⬜ | ◐ |
| `gulfwar-entity-sorter` | 8020 | ◐ | ✅ `test_threat_picture` | — | ⬜ | ⬜ | ◐ |
| `gulfwar-engine` / battlespace API | 8004 | ◐ | ✅ `test_gulfwar_engine` | ✅ `test_kill_chain_task_workflow` | ⬜ | ✅ `test_external_task_ingest` | ◐ |
| `mission-advisor` | 8005 | ◐ | ✅ advisor tests | — | ⬜ | ⬜ | ◐ |
| `GulfWarEngine` (lib) | — | ◐ | ✅ | ✅ | ◐ | ◐ ingest | — |
| FKCM view model | — | — | ✅ `test_fkcm` | ✅ workflow | — | — | — |

---

## Topic × test coverage

| Topic | Contract test | Integration test |
|-------|---------------|------------------|
| `uci.entity` | `test_messages` (MVP) | Docker compose manual |
| `uci.entity.notification` | `test_messages` | Docker compose manual |
| `uci.scenario.clock` | `test_gulfwar_sim_messages` | `test_scenario_director` |
| `uci.scenario.event` | `test_gulfwar_sim_messages` | `test_scenario_director` |
| `uci.raw.track` | `test_gulfwar_feeds`, `test_feed_fusion_pipeline` | sim publish (manual) |
| `uci.signal.report` | `test_gulfwar_sim_messages`, `test_feed_fusion_pipeline` | golden replay |
| `uci.correlated.entity` | `test_entity_correlator`, `test_feed_fusion_pipeline` | engine ingest |
| `uci.task` / `uci.task.status` | `test_task_allocator` | `test_external_task_ingest` |
| `uci.killchain.state` | `test_kill_chain_orchestrator` | golden replay |
| `uci.threat.picture` | `test_threat_picture` | — |
| `uci.agent.suggestion` | advisor unit tests | manual advisor panel |
| `uci.platform.status` | `test_platform_fusion` | `test_engine_platform_context` |

---

## Golden sequences

| Fixture | Test | Asserts |
|---------|------|---------|
| [fixtures/golden/mini_f2t2ea_sequence.json](../fixtures/golden/mini_f2t2ea_sequence.json) | `test_golden_bus_replay.py` | Kill-chain phases after task status chain |
| [fixtures/golden/feed_fusion_multisource_sequence.json](../fixtures/golden/feed_fusion_multisource_sequence.json) | `test_feed_fusion_pipeline.py` | Multi-feed merge, SAT cue assoc, OMS platform link, UCI XML round-trip |

**Adding a golden sequence**

1. Add JSON under `fixtures/golden/` with ordered `steps` and final `expect_phase`.  
2. Extend `test_golden_bus_replay.py` (or new test module).  
3. Register in this matrix and [ROADMAP.md](ROADMAP.md) Phase 2 checklist.

---

## Open Arsenal alignment (Phase 3)

| Activity | Status |
|----------|--------|
| Pin UCI catalog version in repo | ⬜ |
| Automated diff vs Open Arsenal sample messages | ⬜ |
| Interop harness (AMS GRA / A-GRA) | ⬜ |
| GitHub project board for topic contract changes | ⬜ Recommended |

Track contract changes as GitHub issues labeled `interop` / `topic-contract` when the project board is enabled.

---

## CI jobs

| Job | Scope |
|-----|-------|
| `test` | `./scripts/run-tests.sh` on push/PR |
| `integration-redis` | Redis available; external task ingest |

Future: `validate-xsd` job when Tier C schema lands on `main`.
