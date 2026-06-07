#!/usr/bin/env bash
# Microservices Gulf War demo: Redis bus + UCI XML processing + UI + screenshots.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export REDIS_URL="${REDIS_URL:-redis://localhost:6379/0}"
export GULFWAR_EXTERNAL_PROCESSING=1
export ADVISOR_EMBEDDED=0
export ADVISOR_URL="${ADVISOR_URL:-http://127.0.0.1:8005}"
export TASK_ALLOCATOR_URL="${TASK_ALLOCATOR_URL:-http://127.0.0.1:8018}"
export PYTHONPATH="${ROOT}/packages/uci_common/src:${PYTHONPATH:-}"

pip install -q -e packages/uci_common fastapi uvicorn redis httpx 2>/dev/null || true

echo "== Stop prior demo ports =="
for port in 8003 8004 8005 8080 8081 8010 8011 8017 8018 8019 8020; do
  fuser -k "${port}/tcp" 2>/dev/null || true
done
pkill -f "run-gulfwar-redis" 2>/dev/null || true
pkill -f "run-gulfwar-sims" 2>/dev/null || true
sleep 2

echo "== Redis =="
if command -v docker >/dev/null 2>&1; then
  docker compose -f docker-compose.gulfwar.yml up -d redis 2>/dev/null || true
fi
if ! redis-cli -u "${REDIS_URL}" ping 2>/dev/null | grep -q PONG; then
  redis-server --daemonize yes 2>/dev/null || sudo redis-server --daemonize yes 2>/dev/null || true
  sleep 1
fi
redis-cli -u "${REDIS_URL}" ping

echo "== Microservices =="
./scripts/run-gulfwar-sims.sh &
SIMS_PID=$!
sleep 6

echo "== Display engine (external processing) =="
python3 scripts/run-gulfwar-redis.py &
GW_PID=$!
sleep 3

echo "== Mission advisor =="
(cd services/mission-advisor && python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8005 --log-level warning) &
sleep 2

echo "== UI =="
(cd services/battlespace-display/web && npm run build --silent)
(cd services/battlespace-display/web && VITE_API_URL=http://127.0.0.1:8004 npm run preview -- --port 8080 --host 0.0.0.0) &
sleep 4

for i in $(seq 1 40); do
  if curl -sf http://127.0.0.1:8004/health >/dev/null && curl -sf http://127.0.0.1:8080/ >/dev/null; then
    break
  fi
  sleep 2
done
curl -sf http://127.0.0.1:8004/health || { echo "API failed"; exit 1; }

echo "== Screenshots =="
pip install playwright -q 2>/dev/null || true
python3 -m playwright install chromium 2>/dev/null || true
python3 scripts/capture-gulfwar-playwright.py http://127.0.0.1:8080

if [[ -f docs/images/presentation/01-battlespace-early.png ]]; then
  cp docs/images/presentation/01-battlespace-early.png docs/images/gulfwar-map.png
fi

echo ""
echo "Microservices demo running (UCI XML on Redis bus)."
echo "  UI http://127.0.0.1:8080  API http://127.0.0.1:8004"
echo "  PIDs sims=${SIMS_PID} engine=${GW_PID}"
echo "  Images: docs/images/presentation/ and docs/images/gulfwar-map.png"
