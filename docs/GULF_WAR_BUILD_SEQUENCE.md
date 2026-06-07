# Gulf War prototype — build sequence and key decisions

## Build order (respects dependencies)

```mermaid
flowchart LR
  P0[0. uci_common topics + gw_messages]
  P1[1. gulfwar_engine]
  P2[2. run-gulfwar-local]
  P3[3. battlespace-display API]
  P4[4. battlespace-display UI]
  P5[5. tests + screenshots + docs]

  P0 --> P1 --> P2 --> P3 --> P4 --> P5
```

| Step | Component | Depends on | Output |
|------|-----------|------------|--------|
| **0** | `topics.py`, `gw_messages.py`, `geo.py`, `scenario.py` | MVP `messages.py` | Shared UCI XML contracts |
| **1** | `gulfwar_engine.py` | Step 0 + fixture | Correlation, tasking, kill chain in one engine |
| **2** | `run-gulfwar-local.py` | Step 1 | Runnable stack on `memory://` bus |
| **3** | `battlespace-display/api` | Step 1 | SSE `/api/picture` |
| **4** | `battlespace-display/web` | Step 3 | Map + fusion + tasking + **FKCM** kill-chain (datagrid + map) |
| **5** | Tests, screenshots, narrative doc | All | CI smoke + operator brief |

**Deferred to later PRs:** separate Docker services per sensor, Redis in compose profile `gulfwar`, full `omy-gulfwar.xsd` validation.

---

## Key decisions (prototype)

| Decision | Choice | Rationale |
|----------|--------|-----------|
| **Process model** | Single-process engine + memory bus | Fastest path to working morning demo; preserves pub/sub semantics |
| **Service boundaries** | Logical services inside `GulfWarEngine` | Each step still publishes to distinct ASB topics as if separate OMS services |
| **Wire format** | UCI XML on every topic | Aligns with Open Arsenal / UCI early-adoption strategy |
| **Time acceleration** | 1 s real = 2 sim minutes | Full scenario (~50 min) in ~25 s wall clock |
| **Correlation** | Greedy nearest-neighbor with domain gates | Simple, inspectable in fusion log; good enough for prototype |
| **Tasking** | Weighted cost function from fixture | Demonstrates OMS platform status + capability matching |
| **Kill chain** | Rule-driven F2T2EA + task status timers | Shows Task/TaskStatus coupling without ballistics sim |
| **UI** | One battlespace app, four tabs | Avoids four separate dev servers for v1 prototype |
| **Map topic** | Still publish `uci.entity` TrackReports | Reuses MVP map parsing; correlated entities appear as tracks |

---

## Topic dependency graph

```text
scenario-director (clock)
    → sensor sims → uci.raw.track / uci.signal.report
        → entity-correlator → uci.correlated.entity, uci.correlation.event, uci.entity
            → entity-sorter → uci.entity.notification, uci.threat.picture
platform-status-sim → uci.platform.status
    → task-allocator ← uci.task (requests from timeline)
        → uci.task.status
            → kill-chain-service → uci.killchain.state
battlespace-display ← all state via engine snapshot
```

---

## Verification

```bash
./scripts/run-tests.sh
python3 scripts/run-gulfwar-local.py   # API :8004
cd services/battlespace-display/web && npm run dev
```

See [GULF_WAR_SCENARIO.md](GULF_WAR_SCENARIO.md) for the operator walkthrough.
