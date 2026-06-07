# Weekend presentation — Gulf War NCW demo

**Goal:** Show the boss a **live operational monitor** built on Open Arsenal patterns: UCI XML on the ASB, multi-source fusion, OMS tasking, F2T2EA kill chains.

---

## Monday checklist

Use the **monolith presentation path** (not the full microservice stack) unless you have rehearsed `./scripts/run-gulfwar-full-stack.sh` on this machine.

### Automated (run tonight or Monday AM)

```bash
chmod +x scripts/monday-demo-preflight.sh scripts/monday-demo-go.sh scripts/demo-presentation.sh
./scripts/monday-demo-preflight.sh --smoke    # tests + UI build + ~55s API smoke
```

Or one shot (preflight + live demo + screenshots):

```bash
./scripts/monday-demo-go.sh
```

| Step | Command / action | Done |
|------|------------------|------|
| Dependencies | `pip install -e packages/uci_common fastapi uvicorn` | ☐ |
| Preflight pass | `./scripts/monday-demo-preflight.sh --smoke` | ☐ |
| Live stack | `./scripts/demo-presentation.sh` → http://localhost:8080 | ☐ |
| Deck screenshots | `docs/images/presentation/*.png` refreshed (script runs capture) | ☐ |
| Walkthrough rehearsal | 5 min script below, all tabs once | ☐ |

### Monday morning (demo laptop)

| Step | Action | Done |
|------|--------|------|
| Close old demos | Kill anything on :8004 / :8080 (preflight warns if busy) | ☐ |
| Start demo | `./scripts/demo-presentation.sh` — leave terminal open | ☐ |
| Browser | Open http://localhost:8080 (not file://) | ☐ |
| API check | http://localhost:8004/health → `{"status":"ok",...}` | ☐ |
| Reset at T+0 | `curl -X POST http://127.0.0.1:8004/api/demo/reset` if joining mid-scenario | ☐ |

### Five minutes before the briefing

| Step | Action | Done |
|------|--------|------|
| Fresh act | `curl -X POST http://127.0.0.1:8004/api/demo/reset` then wait **~30s** | ☐ |
| Kill chain tab | Confirm at least one HVT row by **T+15** (presentation pace) | ☐ |
| FKCM click | One row → map highlight + phase/BDA columns visible | ☐ |
| Advisor | Strike suggestion visible on Battlespace (embedded advisor) | ☐ |

### During the demo (~5 min)

| Sim time | Tab | Done |
|----------|-----|------|
| T+0–5 | Battlespace — multi-source picture | ☐ |
| T+8 | Fusion log — MERGE / correlation | ☐ |
| T+12 | Kill chain — SA-6 Find/Fix | ☐ |
| T+20 | Tasking — SEAD assigned | ☐ |
| T+22 | Battlespace — SCUD narrative | ☐ |
| T+28+ | Kill chain — FKCM row + BDA column | ☐ |

Narrative detail: [GULF_WAR_SCENARIO.md](GULF_WAR_SCENARIO.md)

### If something breaks

| Symptom | Fix |
|---------|-----|
| Preflight fails tests | `./scripts/run-tests.sh` and fix; do **not** demo until green |
| Empty kill-chain table | Reset + wait 30–60s; presentation mode needs **T+15+** |
| Blank map | UI must use `VITE_API_URL=http://127.0.0.1:8004` (preview does this in `demo-presentation.sh`) |
| Scenario at T+100 | Restart with `GULFWAR_PRESENTATION=1` or POST reset |
| Port in use | `fuser -k 8004/tcp 8080/tcp` then restart script |

**Defer until after Monday:** full microservice stack, service heartbeats, bus-only monolith refactor ([ROADMAP.md](ROADMAP.md) Phase 2 backlog).

---

## One-command demo + screenshots

```bash
chmod +x scripts/demo-presentation.sh
./scripts/demo-presentation.sh
```

This will:

1. Build the battlespace UI  
2. Start the API in **presentation mode** (T+0 reset, slower scenario pace)  
3. Serve the UI at **http://localhost:8080**  
4. Capture staged shots under `docs/images/presentation/`  

Keep the terminal open — URLs stay live for walkthrough.

---

## Manual run (two terminals)

**Terminal 1 — battlespace engine**

```bash
pip install -e packages/uci_common fastapi uvicorn
export GULFWAR_PRESENTATION=1
python3 scripts/run-gulfwar-local.py
```

**Terminal 2 — display**

```bash
cd services/battlespace-display/web
npm install && npm run build
VITE_API_URL=http://127.0.0.1:8004 npm run preview -- --port 8080
```

Open **http://localhost:8080**

**Reset scenario mid-briefing:**

```bash
curl -X POST http://127.0.0.1:8004/api/demo/reset
```

---

## Walkthrough script (~5 minutes)

| Sim time | Tab | What to say |
|----------|-----|-------------|
| **T+0–5** | Battlespace | “CAOC picture — Link-16 and AWACS feeding the bus as UCI XML. Not one sensor owning truth.” |
| **T+8** | Fusion log | “Correlation service merging TN and AWACS tracks — MERGE events on the ASB.” |
| **T+12** | Kill chain | “SAT SIGINT cue on SA-6 — Find/Fix without a single stovepipe.” |
| **T+20** | Tasking | “OMS platforms report fuel and weapons; allocator assigns SEAD to nearest capable fighter.” |
| **T+22** | Battlespace | “SCUD launch — narrative and cues tighten the ellipse.” |
| **T+28+** | Kill chain | Click a target row — “FKCM datagrid synced to map; F2T2EA phase, task status, BDA column.” |

Full narrative: [GULF_WAR_SCENARIO.md](GULF_WAR_SCENARIO.md)

---

## Screenshot inventory

| File | Use in deck |
|------|-------------|
| `docs/images/presentation/01-battlespace-early.png` | Opening — live monitor |
| `docs/images/presentation/02-fusion-link16-live.png` | Network-centric fusion |
| `docs/images/presentation/03-killchain-sa6-find.png` | F2T2EA / SAT cue |
| `docs/images/presentation/04-tasking-sead-assigned.png` | OMS tasking |
| `docs/images/presentation/05-battlespace-scud-hunt.png` | High-tempo ops |
| `docs/images/presentation/06-killchain-target-selected.png` | FKCM row/map sync |
| `docs/images/gulfwar-*.png` | README / appendix |

Refresh captures:

```bash
python3 scripts/capture-gulfwar-playwright.py http://127.0.0.1:8080
```

---

## Talking points for the boss

1. **Standards, not stubs** — Messages are UCI-shaped XML on pub/sub (OMS ASB concept).  
2. **Modular services** — Sensor, correlator, allocator, kill-chain are separable; prototype runs combined for speed.  
3. **Multi-domain** — Air (Link-16), surface (AIS), space (SAT), ground (MTI) into one threat picture.  
4. **Decision support** — Task status and F2T2EA phases visible for every HVT.  
5. **Weekend path** — Split into Docker services, Redis compose profile, optional UCI-Lite XSD validation.

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Empty kill-chain table | Wait until T+15+ or `curl -X POST :8004/api/demo/reset` and wait 30s |
| UI can’t reach API | `VITE_API_URL=http://127.0.0.1:8004` on preview/dev |
| Scenario already at T+100 | Restart API with `GULFWAR_PRESENTATION=1` or POST `/api/demo/reset` |
