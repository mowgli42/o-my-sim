# o-my UCI service lifecycle and interoperability specification

**Version:** 0.1 (OMY-GW-1)  
**Status:** Normative for this repository  
**Related:** [FOLLOW_ON_GULF_WAR.md](FOLLOW_ON_GULF_WAR.md), [GULF_WAR_MICROSERVICES.md](GULF_WAR_MICROSERVICES.md), [SEQUENCE.md](SEQUENCE.md)

This document defines how **o-my** services start, communicate on the Redis ASB stand-in, and advance **task** and **kill-chain** lifecycles so multiple processes (or a monolith) stay interoperable.

---

## 1. Goals

| Goal | Mechanism |
|------|-----------|
| **Vendor-neutral bus** | UCI-lite XML on named Redis channels (`uci.*`) |
| **Composable services** | Each container subscribes/publishes a documented subset |
| **Deterministic demo** | `scenario-director` drives sim time + timeline events |
| **Operator clarity** | Explicit task lifecycle + F2T2EA phases surfaced in UI |
| **Agent-safe extension** | Idempotent ingest, stable topic names, health endpoints |

Non-goals: full UCI 2.5 XSD validation, production ASB security, live classified feeds.

---

## 2. Deployment profiles

### Profile R — Publisher-only + o-my processors (recommended, o-my-w19.6)

| Service | Role |
|---------|------|
| o-my-sim `scenario-director`, `*-sensor`, `platform-status-sim` | Publish `uci.raw.track`, `uci.signal.report`, `uci.platform.status`, `uci.scenario.*` |
| o-my `entity-fusion`, `entity-sorter`, `target-allocator`, … | Fuse, classify, task on shared Redis |

Compose: o-my-sim `docker-compose.publishers.yml` + o-my cross-stack (`docs/CROSS-STACK-WALKTHROUGH.md` in o-my repo).  
**Legacy sim processing** (`entity-correlator`, `task-allocator`, `kill-chain-service`, `gulfwar-engine`) is **deprecated** for bus-interop demos — use o-my processors instead (`docker-compose.gulfwar.yml --profile legacy` only when needed).

### Profile A — ADS-B MVP

| Service | Port | Lifecycle |
|---------|------|-----------|
| `redis` | 6379 | Infrastructure |
| `ads-b-sensor` | — | `startup` → publish loop |
| `entity-sorter` | — | subscribe `uci.entity` → publish `uci.entity.notification` |
| `entity-display-api` | 8003 | subscribe → SSE/REST |
| `entity-display-web` | 8080 | static + proxy |

**Entry:** `docker compose up` ([docker-compose.yml](../docker-compose.yml))

### Profile B — Gulf War monolith

| Component | Port | Lifecycle |
|-----------|------|-----------|
| `GulfWarEngine` in-process | — | tick loop: sensors → correlate → task → kill chain |
| `battlespace-display-api` | 8004 | `set_engine()` + SSE |
| `mission-advisor` (optional) | 8005 | embedded or HTTP |

**Entry:** `scripts/run-gulfwar-local.py`, `ADVISOR_EMBEDDED=1`

### Profile C — Gulf War microservices

| Layer | Services | Notes |
|-------|----------|-------|
| Orchestration | `scenario-director` (:8010) | Must start before sensor sims |
| Sensor sims | :8011–8016 | Subscribe clock/events; publish when feed active |
| Processing | `entity-correlator`, `task-allocator`, `kill-chain-service`, `gulfwar-entity-sorter` | :8017–8020 |
| Display | `gulfwar-engine` / battlespace API (:8004) | `GULFWAR_EXTERNAL_PROCESSING=1` |
| Advisor | `mission-advisor` (:8005) | Optional |

**Entry:** `scripts/run-gulfwar-full-stack.sh`, [docker-compose.gulfwar.yml](../docker-compose.gulfwar.yml)

---

## 3. Service startup order (Profile C)

```text
1. redis                    (health: PING)
2. scenario-director        (publishes clock + events)
3. platform-status-sim      (needs clock)
4. sensor sims              (link16, ais, awacs, mti, sat)
5. entity-correlator        (raw track + signal in)
6. task-allocator           (platform + correlated + events)
7. kill-chain-service       (events + task status + correlated)
8. gulfwar-entity-sorter    (correlated + clock)
9. gulfwar-engine / API     (bus ingest display mode)
10. mission-advisor         (optional)
11. battlespace-display web
```

Services **must not** assume peers are up at import time; use Redis subscribe threads and tolerate empty state until first message.

---

## 4. Topic interoperability matrix

Rows publish → columns subscribe. `●` = required for Profile C.

| Topic | Director | Sensor sims | Correlator | Task alloc | Kill chain | GW sorter | Engine | Advisor |
|-------|:--------:|:-----------:|:----------:|:----------:|:----------:|:---------:|:------:|:-------:|
| `uci.scenario.clock` | pub | sub | | sub | | sub | sub | sub |
| `uci.scenario.event` | pub | sub | | sub | sub | | | |
| `uci.raw.track` | | pub | sub | | | | sub¹ | |
| `uci.signal.report` | | pub | sub | sub | sub | sub | sub¹ | sub |
| `uci.platform.status` | | pub | | sub | | | sub | sub |
| `uci.commlink.inventory` | commlink-status | | sub | | | | | |
| `uci.commlink.status` | commlink-status | | sub | | | | | |
| `uci.commlink.reservation` | commlink-status | | sub | | | | | |
| `uci.correlated.entity` | | | pub | sub | sub | sub | sub | sub |
| `uci.correlation.event` | | | pub | | | | sub¹ | |
| `uci.task` | | | | pub | sub | | sub | sub |
| `uci.task.status` | | | | pub | sub | | sub | sub |
| `uci.killchain.state` | | | | | pub | | sub | sub |
| `uci.threat.picture` | | | | | | pub | sub | |
| `uci.agent.suggestion` | | | | | | | | pub |

¹ Engine subscribes when `GULFWAR_EXTERNAL_PROCESSING=1` for display ingest (raw tracks, signals, correlation events — no in-engine correlate). Otherwise in-process pipeline applies.

### ADS-B MVP topics

| Topic | Producer | Consumer |
|-------|----------|----------|
| `uci.entity` | ads-b-sensor | entity-sorter |
| `uci.entity.notification` | entity-sorter | entity-display-api |

---

## 5. Message contracts (Gulf War)

All Gulf War bodies use namespace `urn:omy:gulfwar:1.0` with UCI header wrapper. Builders/parsers: `packages/uci_common/src/uci_common/gw_messages.py`, `gulfwar_sim/messages.py`.

| Message | Topic | Producer(s) | Semantics |
|---------|-------|-------------|-----------|
| `ScenarioClock` | `uci.scenario.clock` | scenario-director | Sim time advance |
| `ScenarioEvent` | `uci.scenario.event` | scenario-director | Timeline inject (feeds, HVT phase, task request) and `SCENARIO_LOAD` |
| `RawTrackUpdate` | `uci.raw.track` | sensor sims | Pre-correlation track |
| `SignalReport` | `uci.signal.report` | sat-feed-sensor | SAT cue |
| `PlatformStatusReport` | `uci.platform.status` | platform-status-sim | OMS platform state (includes comm subsystems) |
| `CommLinkInventoryReport` | `uci.commlink.inventory` | commlink-status | Directory inventory snapshot |
| `CommLinkStatusReport` | `uci.commlink.status` | commlink-status | Per-link status + billing |
| `CommLinkReservationReport` | `uci.commlink.reservation` | commlink-status | Reservation windows |
| `CorrelatedEntity` | `uci.correlated.entity` | **o-my entity-fusion** (legacy: correlator, engine¹) | Fused entity |
| `CorrelationEvent` | `uci.correlation.event` | **o-my entity-fusion** (legacy: correlator) | MERGE/SPAWN audit |
| `Task` | `uci.task` | **o-my target-allocator** (legacy: task-allocator, advisor ISR) | Assignment |
| `TaskStatus` | `uci.task.status` | **o-my** / OMS platform (legacy: task-allocator) | Lifecycle transitions |
| `KillChainState` | `uci.killchain.state` | **o-my f2t2ea-orchestrator** (legacy: kill-chain-service, engine¹) | F2T2EA phase |
| `ThreatPictureUpdate` | `uci.threat.picture` | **o-my entity-sorter** (legacy: gulfwar-entity-sorter) | Aggregate counts |
| `AgentSuggestion` | `uci.agent.suggestion` | mission-advisor | Strike proposal |

¹ Monolith may also publish when not in external-processing mode.

**Validation:** `./scripts/run-tests.sh` includes XML round-trip and feed format tests.

---

## 6. Task lifecycle (normative)

Canonical states (UI + `view_models.normalize_lifecycle`):

```text
NEW → ANALYZING → ASSIGNMENT → ACCEPTED → EXECUTED
         ↓
       QUEUED (blocking_reasons)
         ↓
       ABORTED (no platform / operator)
```

| State | `uci.task.status` | Meaning |
|-------|-------------------|---------|
| NEW | — | CAOC request accepted |
| ANALYZING | — | Matching platform capability |
| QUEUED | QUEUED | Readiness gate failed (ellipse, confidence, custody) |
| ASSIGNMENT | ASSIGNED | Platform allocated |
| ACCEPTED | IN_PROGRESS | Wingman ack / package commits |
| EXECUTED | COMPLETE | BDA complete (sim) |
| ABORTED | ABORTED | No suitable platform |

**Readiness rules:** `task_readiness.assess_task_readiness` — ISR exempt from tight ellipse; strike roles gated.

**Interop rules:**

- `task-allocator` is the **sole publisher** of strike/SEAD/CAS assignments in Profile C.
- `mission-advisor` may publish `uci.task` for **ISR only** (`ADV-ISR-*` task ids); engine/task-allocator **ingest** must be idempotent.
- Duplicate `uci.task` with same `task_id` + same platform → no-op.

---

## 7. Kill-chain lifecycle (F2T2EA)

Phases: **Find → Fix → Track → Target → Engage → Assess**

| Trigger | Service | Transition |
|---------|---------|--------------|
| HVT seeded / `HVT_PHASE` event | kill-chain-service | Set phase |
| SAT cue corroborates | kill-chain-service | Find → Fix |
| Entity confidence ≥ 0.7 | kill-chain-service | Find → Track |
| Task assigned | kill-chain-service / task-allocator | → Target |
| Task IN_PROGRESS | kill-chain-service | → Engage |
| Task COMPLETE | kill-chain-service | → Assess |
| `SCUD_LAUNCH` event | kill-chain-service | SCUD → Find |

**Interop:** `kill-chain-service` subscribes `uci.task` to map `task_id` → `target_entity_id`.

---

## 8. Scenario event lifecycle

Timeline events (catalog fixtures under `fixtures/scenarios/`, default `gulf_war_1991.json`) map to `ScenarioEvent` XML. Catalog + load API: `docs/SCENARIO-ORCHESTRATOR.md`.

| `event` | Consumer action |
|---------|-----------------|
| `SCENARIO_LOAD` | Sensor runtime reloads fixture for `EntityID` (catalog id); reset positions/feeds |
| `INJECT_RAW_TRACKS` | Sensor sim activates `feedId` |
| `INJECT_SIGNAL_REPORT` | sat-feed-sensor publishes cue |
| `HVT_PHASE` | kill-chain-service sets phase |
| `TASK_REQUEST` | task-allocator `request_task` |
| `SCUD_LAUNCH` | kill-chain + narrative |
| `BANDIT_SCRAMBLE` | narrative / future CAP inject |
| `POPUP_THREAT` | engine monolith pop-up (bulk demo) |

---

## 9. Idempotency and ordering

| Rule | Rationale |
|------|-----------|
| Clock is authoritative for `sim_minutes` | Director drives time |
| Subscribers use daemon threads for `bus.subscribe` | Avoid blocking FastAPI startup |
| Ingest methods do not re-publish same XML | Prevent feedback loops |
| `ingest_external_task` ignores duplicate assignments | Redis fan-out + local publish |
| Correlation MERGE is commutative on position | Out-of-order tracks |

---

## 10. Health and observability

Every HTTP service exposes:

```http
GET /health → { "status": "ok", "service": "<name>", ... }
```

Recommended checks before demo:

```bash
curl -sf http://127.0.0.1:8010/health  # director
curl -sf http://127.0.0.1:8017/health  # correlator
curl -sf http://127.0.0.1:8004/health  # battlespace API
```

---

## 11. Environment variables

| Variable | Default | Effect |
|----------|---------|--------|
| `REDIS_URL` | `redis://localhost:6379/0` | Bus backend |
| `GULFWAR_EXTERNAL_PROCESSING` | `0` | Engine bus-only display mode |
| `ADVISOR_EMBEDDED` | `1` (local) | Rules in battlespace API |
| `ADVISOR_URL` | — | Remote advisor snapshot |
| `SCENARIO_TICK_SECONDS` | `1.0` | Director tick period |

---

## 12. Extension checklist

When adding a service:

1. Register topics in `packages/uci_common/src/uci_common/topics.py` and `ALL_GULFWAR_TOPICS`.
2. Add XML build/parse in `gw_messages.py` or `gulfwar_sim/messages.py`.
3. Document pub/sub in §4 of this spec.
4. Add Dockerfile + port row in [GULF_WAR_MICROSERVICES.md](GULF_WAR_MICROSERVICES.md).
5. Add format or integration test in `tests/`.
6. Update [AGENTS.md](../AGENTS.md) service map.

---

## 13. Grok review — risks, gaps, and mitigations

External review (May 2026) against FKCM / F2T2EA goals. Status as of this revision:

| # | Risk / gap | Status | Mitigation |
|---|------------|--------|------------|
| 1 | Service lifecycle & discovery | **Gap** | Phase 2 backlog: `uci.service.announce`, `uci.service.heartbeat`; see [ROADMAP.md](ROADMAP.md) |
| 2 | Message fidelity (header, CorrelationID, security) | **Partial** | Tier B headers in `gw_messages.py`; [UCI_COMPLIANCE_TIERS.md](UCI_COMPLIANCE_TIERS.md) checklist |
| 3 | State driven purely by messages | **Partial** | Profile C: processing services are bus-driven; monolith still uses `threading.Timer` for sim task progression — refactor to publish `uci.task.status` only |
| 4 | Off-nominal & FKCM highlighting | **Done** | `fkcm.py` flags: `bda_miss`, `awaiting_tasking`, `recent_update`, `stale_track`; `KillChainPanel.svelte` row CSS |
| 5 | Golden message replay tests | **Started** | `fixtures/golden/mini_f2t2ea_sequence.json`, `test_golden_bus_replay.py`; expand per [TESTING_MATRIX.md](TESTING_MATRIX.md) |
| 6 | Documentation debt | **Addressed** | README, [AGENTS.md](../AGENTS.md), [ROADMAP.md](ROADMAP.md), this spec |

**Roadmap:** [ROADMAP.md](ROADMAP.md) — Phase 1 (local F2T2EA) → Phase 2 (bus + lifecycle) → Phase 3 (Open Arsenal / ASB).

---

## 14. FKCM operator view (off-nominal)

FKCM rows are derived in `packages/uci_common/src/uci_common/fkcm.py` from kill-chain state, entities, and tasks. Normative flag semantics:

| Flag | Condition | UI |
|------|-----------|-----|
| `recent_update` | Age ≤ 0.5 sim min | Highlight recent custody |
| `stale_track` | Age ≥ 10 sim min | Stale styling |
| `awaiting_tasking` | Target phase + ASSIGNED ≥ 3 sim min | Row attention |
| `bda_miss` | `bda_status == "Miss"` | Alert row (BDA miss) |

Transitions to **Assess** must follow `uci.task.status` **COMPLETE** with BDA reason in Profile C (see §7).

---

## 15. Planned: service registration & heartbeats

Not implemented yet. Target contract (Phase 2):

| Message | Topic | Purpose |
|---------|-------|---------|
| `ServiceAnnounce` | `uci.service.announce` | On startup: name, version, pub/sub list |
| `ServiceHeartbeat` | `uci.service.heartbeat` | Periodic liveness + last processed clock |

Consumers: `scenario-director` or a future `service-registry` for demo health dashboards. Until then, use `GET /health` per service (§10).

---

## 16. References

- Open Arsenal / UCI: https://gitlab.com/open-arsenal/uci/standard  
- OMS ASB concepts: https://gitlab.com/open-arsenal/oms/standard  
- Repo operator guide: [HANDOFF.md](HANDOFF.md)
