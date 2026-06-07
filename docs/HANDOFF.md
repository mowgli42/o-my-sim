# Handoff — Gulf War battlespace + AI advisor (landed state)

**Status:** Landed on `main` (PR #9 microservices + follow-on docs/Monday preflight on `main` as of bb90fe8)

**Agent onboarding:** [AGENTS.md](../AGENTS.md) · **Interop spec:** [o-my-uci-service-lifecycle-and-interop-spec.md](o-my-uci-service-lifecycle-and-interop-spec.md) · **Roadmap:** [ROADMAP.md](ROADMAP.md)

This document is the **pick-up point** after Phase A/B/C. PR #7 (initial Gulf War + advisor) is merged to `main`.

---

## What is done

| Area | Status |
|------|--------|
| Scaled demo (AIS/MTI/air, datagrids, mission tabs) | Done |
| ATO at T+0, land/water geo, pop-up threats | Done |
| Kill-chain / task workflow tests (33+) | Done |
| **Phase A** — `mission-advisor` service, rules, ISR auto-task, `uci.agent.suggestion` | Done |
| **Phase B** — Embedded/remote advisor in battlespace API, `AdvisorPanel`, Accept → `request_task` | Done |
| **Phase C** — MCP HTTP tools (`/api/mcp/tools`, `/api/mcp/call`), `llm_adapter` (rules / OpenAI) | Done |
| Design docs | [AI_MISSION_ADVISOR.md](AI_MISSION_ADVISOR.md), this file |

---

## Run the demo

### Quick (single process, embedded advisor)

```bash
pip install -e packages/uci_common fastapi uvicorn
export ADVISOR_EMBEDDED=1
python3 scripts/run-gulfwar-local.py
# other terminal
cd services/battlespace-display/web && npm run dev
# open http://localhost:5173 or preview :8080
```

Decisions tab → **AI Advisor** rail with suggestions; **Accept → Task** calls `/api/advisor/accept`.


### Stdio MCP (Cursor / Claude Desktop)

```json
{
  "mcpServers": {
    "mission-advisor": {
      "command": "python3",
      "args": ["/path/to/o-my/scripts/run-advisor-mcp-stdio.py"],
      "env": { "ADVISOR_URL": "http://127.0.0.1:8005" }
    }
  }
}
```

Start the advisor HTTP service first (`./scripts/run-gulfwar-stack.sh` or mission-advisor on :8005).

### Full stack (Redis + separate advisor)

```bash
./scripts/run-gulfwar-stack.sh
# UI http://127.0.0.1:8080
```

### Screenshots

```bash
./scripts/demo-presentation.sh
# or ADVISOR_EMBEDDED=1 ./scripts/demo-presentation.sh
```

---

## Phase C — MCP for external agents

```bash
curl -s http://127.0.0.1:8005/api/mcp/tools | jq
curl -s -X POST http://127.0.0.1:8005/api/mcp/call \
  -H 'Content-Type: application/json' \
  -d '{"name":"list_opfor_entities","arguments":{}}' | jq
```

Optional LLM narrative (`LLM_PROVIDER=openai`, `OPENAI_API_KEY=...`) on the advisor service eval loop.

---

## What remains (pick up here)

| Priority | Item | Notes |
|----------|------|--------|
| **P0** | Merge PR #7 to `main` | Done |
| **P1** | **Engine ingest external tasks** | Done — `ingest_external_task`, `wire_bus_handlers` + threaded subscribe |
| **P1** | **Stdio MCP server** | Done — `scripts/run-advisor-mcp-stdio.py` + `services/mission-advisor/app/mcp_stdio.py` |
| **P2** | **Suggestion dismiss / snooze** | Done — `/api/advisor/dismiss`, `/api/advisor/snooze`, AdvisorPanel buttons |
| **P2** | **CI: Redis integration test** | Done — `integration-redis` job in `.github/workflows/ci.yml` |
| **P2** | **Split gulfwar_engine microservices** | Done on PR #10 — sims, correlator, task-allocator, kill-chain, entity-sorter; `GULFWAR_EXTERNAL_PROCESSING=1` |
| **P3** | **Full UCI 2.5 XSD validation** | Program schema `omy-gulfwar.xsd` |
| **P3** | **Production ASB** | Swap Redis for OMS ASB binding |

---

## Key paths

```text
AGENTS.md                           AI agent guide (repo map, ports, rules)
docs/o-my-uci-service-lifecycle-and-interop-spec.md   Topics, lifecycles, startup order
docs/AI_MISSION_ADVISOR.md          Design + phases
docs/GULF_WAR_MICROSERVICES.md      Sim + processing stack
docs/HANDOFF.md                     This file
services/mission-advisor/             Phase A/C service
services/battlespace-display/         Phase B UI + API proxy
packages/uci_common/.../advisor_*.py  Shared logic
scripts/run-gulfwar-stack.sh          Redis + advisor + UI
scripts/run-gulfwar-local.py          memory:// + ADVISOR_EMBEDDED
```

---

## Tests

```bash
./scripts/run-tests.sh   # 69+ unit tests
```

New tests to add when continuing: `test_advisor_accept.py`, `test_mcp_invoke.py` (optional).
