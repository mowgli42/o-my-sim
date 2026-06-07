# AI Mission Advisor — Design & Implementation

An **OMS/UCI-aware assistant** that listens to the battlespace bus, detects targets and tasks the operator may have missed, **auto-assigns imagery/ISR collection**, and **suggests** (never auto-publishes) strike-class tasks.

Aligned with Open Arsenal **UCI XML on Redis pub/sub** (ASB stand-in) and the Gulf War prototype in `gulfwar_engine.py`.

---

## 1. Goals

| Goal | Behavior |
|------|----------|
| **Fog of war** | Surface pop-ups, stale custody, uncued HVTs |
| **Missed ISR** | Auto-publish `uci.task` for imagery collection when Find/Fix lacks ISR |
| **Missed strikes** | Publish `uci.agent.suggestion` for SEAD/CAS/maritime — **human approval required** |
| **Model-agnostic** | Phase A is **rules-only**; Phase C adds MCP + LLM for ranking/narrative |
| **Bus-native** | No scraping the UI; subscribe to the same topics as `entity-sorter` |

---

## 2. Architecture

```mermaid
flowchart TB
  subgraph sensors["Publishers"]
    ENG[gulfwar_engine / sensor sims]
  end

  subgraph bus["Redis ASB stand-in"]
    T1[uci.correlated.entity]
    T2[uci.killchain.state]
    T3[uci.task / uci.task.status]
    T4[uci.signal.report]
    T5[uci.agent.suggestion]
  end

  subgraph advisor["mission-advisor Phase A"]
    SUB[Topic subscriber]
    STATE[AdvisorWorldState]
    RULES[mission_advisor_rules]
    ACT[Action executor]
  end

  ENG --> bus
  SUB --> STATE
  STATE --> RULES
  RULES --> ACT
  ACT -->|ISR only| T3
  ACT -->|strike suggest| T5
```

### Phase roadmap

| Phase | Deliverable | Status |
|-------|-------------|--------|
| **A** | `mission-advisor` service, rules, ISR auto-task, strike suggestions, REST snapshot | **Done** |
| **B** | Battlespace UI: `AdvisorPanel`, Accept → `/api/advisor/accept`, attention `AGENT` items | **Done** |
| **C** | MCP tool server + pluggable LLM providers | Planned |
| **D** | External MCP (intel feeds), multi-model config | Planned |
| **E** | Split microservices; advisor as OMS consumer only | Planned |

---

## 3. OMS / UCI topics

### Subscribe (perception)

| Topic | Parser | State update |
|-------|--------|--------------|
| `uci.correlated.entity` | `parse_correlated_entity_xml` | Entities |
| `uci.killchain.state` | `parse_killchain_xml` | Kill chains |
| `uci.task` | `parse_task_xml` | Tasks |
| `uci.task.status` | `parse_task_status_xml` | Task status |
| `uci.platform.status` | `parse_platform_status_xml` | Platforms |
| `uci.signal.report` | `parse_signal_report_xml` | Cues |
| `uci.correlation.event` | `parse_correlation_event_xml` | Fusion log |
| `uci.threat.picture` | `parse_threat_picture_xml` | Narrative |
| `uci.scenario.clock` | XML `simMinutes` | Sim time |

### Publish (actions)

| Topic | When | Payload |
|-------|------|---------|
| `uci.task` | ISR / imagery only (`role=ISR`) | `Task` XML via `build_task_xml` |
| `uci.agent.suggestion` | Strike, SEAD, CAS, maritime | `AgentSuggestion` XML — `RequiresApproval=true` |

Strike roles **never** auto-publish `uci.task` in Phase A.

---

## 4. Rule engine (Phase A)

Rules run after state updates (debounced ~1s). Each action is deduplicated by `(kind, target_entity_id, role)` for a cooldown window (default 15 sim minutes).

| Rule ID | Trigger | Action |
|---------|---------|--------|
| `isr_find_fix` | HVT kill chain in **Find** or **Fix**, no open ISR task | Auto ISR → nearest E-3 / ISR-capable platform |
| `suggest_strike_target` | Phase **Target**, task in ASSIGNMENT/ACCEPTED, sim age ≥ 3 min | Suggest same role as active task |
| `suggest_strike_queued` | Strike task **QUEUED** with `ellipse_too_large` | Suggest ISR to refine fix |
| `suggest_popup` | Entity ID prefix `POPUP-` in **Find** | Suggest ISR + STRIKE (suggestion only for strike) |
| `suggest_no_custody` | OPFOR `HVT-*` in Find, no entity custody | Suggest ISR collection |

ISR assignment picks `COAL-E3-01` or first platform with `ISR` / `TRACK_FEED` capability from live `uci.platform.status`.

---

## 5. MCP & multi-model (Phase C+)

**MCP is not the message bus.** UCI/Redis remains the system of record.

```mermaid
flowchart LR
  STATE[AdvisorWorldState]
  MCP[MCP server tools]
  LLM[LLM adapter]

  STATE --> MCP
  MCP <--> LLM
  MCP -->|assign_isr_task| BUS[(uci.task)]
  MCP -->|suggest_strike_task| BUS2[(uci.agent.suggestion)]
```

Example MCP tools (future):

- `list_opfor_entities`, `get_kill_chain`, `list_tasks`, `assign_isr_task`, `suggest_strike_task`

**Multi-model:** `LLM_PROVIDER=openai|anthropic|ollama` in the advisor host; same tools for every provider.

---

## 6. Running Phase A

### With Redis (recommended)

```bash
docker compose up -d redis
export REDIS_URL=redis://localhost:6379/0

# Terminal 1 — battlespace (use Redis, not memory://)
export REDIS_URL=redis://localhost:6379/0
python3 scripts/run-gulfwar-redis.py   # see script below

# Terminal 2 — advisor
cd services/mission-advisor
pip install -r requirements.txt
pip install -e ../../packages/uci_common
uvicorn app.main:app --host 0.0.0.0 --port 8005
```

### Snapshot API

```bash
curl -s http://127.0.0.1:8005/api/advisor/snapshot | jq
```

Returns `sim_minutes`, `entities`, `tasks`, `kill_chains`, `suggestions`, `isr_assignments`, `last_actions`.

### In-process demo (no Redis)

`run-gulfwar-local.py` uses `memory://`; a **separate** advisor process will not see those messages. Use Redis for end-to-end bus tests.

---

## 7. Policy & safety

- **ROE:** Config env `ADVISOR_AUTO_ISR=1` (default on), `ADVISOR_SUGGEST_STRIKE=1` (default on).
- **Audit:** Each action logged in `last_actions` on the snapshot; UCI XML includes `Sender=mission-advisor`.
- **Dedup:** Prevents suggestion spam on every track update.

---

## 8. Files

| Path | Role |
|------|------|
| `docs/AI_MISSION_ADVISOR.md` | This document |
| `packages/uci_common/.../agent_messages.py` | `AgentSuggestion` XML |
| `packages/uci_common/.../advisor_state.py` | World model |
| `packages/uci_common/.../mission_advisor_rules.py` | Rule engine |
| `services/mission-advisor/app/main.py` | FastAPI + subscriber |
| `tests/test_mission_advisor_rules.py` | Rule unit tests |

---

## 9. References

- [FOLLOW_ON_GULF_WAR.md](FOLLOW_ON_GULF_WAR.md) — target microservice layout
- [UCI_MESSAGE_MAPPING.md](UCI_MESSAGE_MAPPING.md) — UCI 2.5 mapping
- [open-arsenal-msg.md](../open-arsenal-msg.md) — ASB pub/sub pattern
- `task_readiness.py` — ellipse / custody gates (shared semantics with advisor)
