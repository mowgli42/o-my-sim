#!/usr/bin/env bash
# Full Gulf War microservice stack: Redis + sims + processing + display + advisor + UI.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# shellcheck source=bm-path.sh
. "$(dirname "$0")/bm-path.sh"

export REDIS_URL="${REDIS_URL:-redis://localhost:6379/0}"
export GULFWAR_EXTERNAL_PROCESSING=1
export ADVISOR_EMBEDDED=0
export ADVISOR_URL="${ADVISOR_URL:-http://127.0.0.1:8005}"
export TASK_ALLOCATOR_URL="${TASK_ALLOCATOR_URL:-http://127.0.0.1:8018}"
export PYTHONPATH="${ROOT}/packages/uci_common/src:${PYTHONPATH:-}"

pip install -q -e packages/uci_common fastapi uvicorn redis 2>/dev/null || true

echo "== Redis =="
if command -v docker >/dev/null 2>&1; then
  docker compose -f docker-compose.gulfwar.yml up -d redis 2>/dev/null || docker compose up -d redis 2>/dev/null || true
fi
if ! redis-cli -u "${REDIS_URL}" ping 2>/dev/null | grep -q PONG; then
  if command -v redis-server >/dev/null 2>&1; then
    redis-server --daemonize yes 2>/dev/null || sudo redis-server --daemonize yes 2>/dev/null || true
    sleep 1
  fi
fi
redis-cli -u "${REDIS_URL}" ping || { echo "Redis not available at ${REDIS_URL}"; exit 1; }

echo "== Sensor + processing microservices =="
./scripts/run-gulfwar-sims.sh &
SIMS_PID=$!
sleep 5

echo "== Battlespace engine (bus ingest / external processing) =="
python3 scripts/run-gulfwar-redis.py &
GW_PID=$!
sleep 3

echo "== Mission advisor =="
(cd services/mission-advisor && python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8005 --log-level warning) &
ADV_PID=$!
sleep 2

echo "== Battlespace UI (preview :8081) =="
(cd "${BM_ROOT}/services/battlespace-display/web" && npm run build --silent)
(cd "${BM_ROOT}/services/battlespace-display/web" && VITE_API_URL=http://127.0.0.1:8004 npm run preview -- --port 8081 --host 0.0.0.0) &
UI_PID=$!
sleep 3

echo ""
echo "Microservices demo ready:"
echo "  UI        http://127.0.0.1:8081  (battlespace-manager)"
echo "  API       http://127.0.0.1:8004/health"
echo "  Advisor   http://127.0.0.1:8005/health"
echo "  Director  http://127.0.0.1:8010/health"
echo "  PIDs sims=${SIMS_PID} engine=${GW_PID} advisor=${ADV_PID} ui=${UI_PID}"
echo "Ctrl+C to stop background jobs"

trap 'kill ${SIMS_PID} ${GW_PID} ${ADV_PID} ${UI_PID} 2>/dev/null; exit' INT TERM
wait
