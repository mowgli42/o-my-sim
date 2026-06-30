#!/usr/bin/env bash
# o-my-sim sim control panel — lightweight scenario/feed/component toggles.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export PYTHONPATH="${ROOT}/packages/uci_common/src"
export ADVISOR_EMBEDDED=1

PY="${PY:-python3}"
if [[ -x "${ROOT}/.venv/bin/python" ]]; then
  PY="${ROOT}/.venv/bin/python"
fi

echo "== Stopping prior sim on :8004 / :8090 =="
pkill -f "run-gulfwar-local" 2>/dev/null || true
pkill -f "vite.*8090" 2>/dev/null || true
for port in 8004 8090; do
  fuser -k "${port}/tcp" 2>/dev/null || true
done
sleep 1

echo "== Starting sim engine API :8004 =="
"$PY" scripts/run-gulfwar-local.py &
API_PID=$!
sleep 3

echo "== Building sim-control UI =="
(cd services/sim-control/web && npm install --silent && npm run build --silent)

echo "== Starting sim-control UI :8090 =="
(cd services/sim-control/web && VITE_API_URL=http://127.0.0.1:8004 npm run preview -- --port 8090 --host 0.0.0.0) &
UI_PID=$!

for _ in $(seq 1 20); do
  if curl -sf http://127.0.0.1:8004/health >/dev/null && curl -sf http://127.0.0.1:8090/ >/dev/null; then
    echo ""
    echo "Sim control: http://127.0.0.1:8090"
    echo "Sim API:     http://127.0.0.1:8004"
    echo "Stop: kill $API_PID $UI_PID"
    exit 0
  fi
  sleep 2
done

echo "Failed to start sim control stack" >&2
exit 1
