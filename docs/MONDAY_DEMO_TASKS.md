# Monday demo — task checklist

Dense battlespace demo for Desert Storm ASB monitor: **searchable/sortable datagrids** for fusion and tasking, **task lifecycle** (NEW → ANALYZING → ASSIGNMENT → ACCEPTED → EXECUTED), and **scaled synthetic tracks** (~220 air, ~120 AIS, ~100 MTI, ~100 priority targets).

## Run the demo

```bash
# Terminal 1 — engine + API (all feeds on by default)
python3 scripts/run-gulfwar-local.py

# Terminal 2 — UI
cd services/battlespace-display/web && npm install && npm run dev
```

Open `http://localhost:5173` (or preview on `:8080`). Use tabs:

| Tab | What to show |
|-----|----------------|
| **Battlespace** | Map with hundreds of correlated entities (header shows full counts; map caps at 350 markers) |
| **Fusion log** | Sortable/searchable grid — MERGE/SPAWN/CUE, raw tracks, SAT signal reports; click row for JSON detail |
| **Tasking** | Full task queue with lifecycle pills and phase history; platform sidebar |
| **Kill chain** | FKCM grid + synced map; F2T2EA phase bar on selection |

Reset: `POST /api/demo/reset` or presentation mode via `GULFWAR_PRESENTATION=1`.

## Completed in this branch

- [x] Reusable `DataGrid.svelte` (search, sort, row detail)
- [x] `FusionPanel` — correlation + raw track + signal report details
- [x] `TaskingPanel` — lifecycle states and history timeline
- [x] `demoScale` in `gulf_war_1991.json` — procedural bulk catalog
- [x] Engine bulk emit (batched Link-16/AWACS air, all AIS/MTI per tick)
- [x] Task lifecycle in `gulfwar_engine.py`

## Recommended follow-ups before Monday (priority order)

### P0 — Demo reliability

1. **Soak test 10 min** — Run `run-gulfwar-local.py` + UI; confirm SSE stays stable and memory flat with bulk feeds.
2. **Presentation script** — Walk `docs/PRESENTATION_WEEKEND.md` with new tab names; hit T+20/25/32 for tasking lifecycle transitions.
3. **Screenshot capture** — `scripts/capture-gulfwar-screenshots.sh` after UI build for backup slides.

### P1 — Visual impact

4. **Map clustering** — Leaflet marker cluster plugin when entity count > 500 (keeps pan/zoom smooth).
5. **Feed activity strip** — Small HUD: Link-16 / AWACS / AIS / MTI tracks per second from `threat_picture`.
6. **Auto-select latest task** — Tasking tab highlights newest NEW/ANALYZING row when CAOC requests fire.

### P2 — Narrative depth

7. **Bulk timeline tasks** — Add `TASK_REQUEST` events for 3–5 `HVT-BULK-*` targets so kill-chain tab fills beyond scripted HVTs.
8. **Correlation filter chips** — Fusion grid quick filters: MERGE | SPAWN | SIGNAL | RAW only.
9. **Export row** — Copy selected fusion/task row as UCI-shaped JSON for stakeholder “XML on the bus” story.

### P3 — Architecture (post-demo)

10. Split `gulfwar_engine` into Docker services per `docs/FOLLOW_ON_GULF_WAR.md`.
11. Compose profile `gulfwar` in root `docker-compose.yml`.
12. Persist correlation log to Redis stream for replay.

## Scale configuration

In `fixtures/scenarios/gulf_war_1991.json`:

```json
"demoScale": {
  "enabled": true,
  "airTracks": 220,
  "aisContacts": 120,
  "mtiContacts": 100,
  "priorityTargets": 100
}
```

Set `"enabled": false` to restore the original small scenario for CI speed.

## Success criteria for Monday

- Header shows **100+** OPFOR entities and **200+** track buffer within ~2 minutes of sim time.
- Fusion grid searchable by track ID / entity ID without lag.
- Tasking shows tasks moving **NEW → ANALYZING → ASSIGNMENT → ACCEPTED → EXECUTED** during scripted timeline.
- Kill chain tab shows **40+** driver targets (bulk HVT drivers) plus scripted SCUD/SA-6/NAV arcs.
