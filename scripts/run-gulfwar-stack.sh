#!/usr/bin/env bash
# Full stack: Redis + Gulf War engine + mission-advisor + UI (Phase B/C demo).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# shellcheck source=bm-path.sh
. "$(dirname "$0")/bm-path.sh"

export PYTHONPATH="${ROOT}/packages/uci_common/src"
export REDIS_URL="${REDIS_URL:-redis://localhost:6379/0}"
export ADVISOR_EMBEDDED="${ADVISOR_EMBEDDED:-0}"
export ADVISOR_URL="${ADVISOR_URL:-http://127.0.0.1:8070}"

echo "== Redis =="
docker compose up -d redis
sleep 2

echo "== Build UI =="
(cd "${BM_ROOT}/services/battlespace-display/web" && npm run build --silent)

echo "== Stop prior ports =="
for port in 8004 8070 8081; do fuser -k "${port}/tcp" 2>/dev/null || true; done
sleep 1

echo "== Gulf War API (Redis bus) =="
python3 scripts/run-gulfwar-redis.py &
GW_PID=$!
sleep 3

echo "== Mission advisor =="
(cd services/mission-advisor && pip install -q -r requirements.txt && pip install -q -e ../../packages/uci_common)
(cd services/mission-advisor && uvicorn app.main:app --host 0.0.0.0 --port 8070) &
ADV_PID=$!
sleep 2

echo "== UI preview :8081 =="
(cd "${BM_ROOT}/services/battlespace-display/web" && VITE_API_URL=http://127.0.0.1:8004 npm run preview -- --port 8081 --host 0.0.0.0) &
UI_PID=$!

for i in $(seq 1 20); do
  curl -sf http://127.0.0.1:8004/health >/dev/null && curl -sf http://127.0.0.1:8070/health >/dev/null && break
  sleep 1
done

echo ""
echo "Stack running:"
echo "  Battlespace API  http://127.0.0.1:8004  (ADVISOR_URL=$ADVISOR_URL)"
echo "  Mission advisor  http://127.0.0.1:8070"
echo "  UI               http://127.0.0.1:8081  (battlespace-manager)"
echo "  MCP tools        http://127.0.0.1:8070/api/mcp/tools"
echo "Stop: kill $GW_PID $ADV_PID $UI_PID"
