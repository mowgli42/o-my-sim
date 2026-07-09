#!/usr/bin/env bash
# o-my-sim sim control panel — routes to scenario-director (:8010) by default.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export PYTHONPATH="${ROOT}/packages/uci_common/src"
export SCENARIO_DIRECTOR_URL="${SCENARIO_DIRECTOR_URL:-http://127.0.0.1:8010}"
export VITE_API_URL="${VITE_API_URL:-${SCENARIO_DIRECTOR_URL}}"

PY="${PY:-python3}"
if [[ -x "${ROOT}/.venv/bin/python" ]]; then
  PY="${ROOT}/.venv/bin/python"
fi

LEGACY="${SIM_CONTROL_LEGACY:-0}"
if [[ "${LEGACY}" == "1" ]]; then
  echo "== LEGACY mode: embedded GulfWarEngine on :8004 (deprecated) =="
  export ADVISOR_EMBEDDED=1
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
  export VITE_API_URL=http://127.0.0.1:8004
  sleep 3
else
  echo "== Cross-stack sim control → scenario-director ${SCENARIO_DIRECTOR_URL} =="
  echo "   (set SIM_CONTROL_LEGACY=1 for deprecated battlespace :8004 backend)"
  if ! curl -sf "${SCENARIO_DIRECTOR_URL}/health" >/dev/null; then
    echo "scenario-director not reachable at ${SCENARIO_DIRECTOR_URL}" >&2
    echo "Start cross-stack or publishers stack first:" >&2
    echo "  cd ../o-my && ./scripts/run-cross-stack-compose.sh -d" >&2
    echo "  # or: cd o-my-sim && ./scripts/run-publishers-stack.sh -d" >&2
    exit 1
  fi
  API_PID=""
  pkill -f "vite.*8090" 2>/dev/null || true
  fuser -k 8090/tcp 2>/dev/null || true
  sleep 1
fi

echo "== Building sim-control UI =="
(cd services/sim-control/web && npm install --silent && npm run build --silent)

echo "== Starting sim-control UI :8090 =="
(cd services/sim-control/web && VITE_API_URL="${VITE_API_URL}" npm run preview -- --port 8090 --host 0.0.0.0) &
UI_PID=$!

for _ in $(seq 1 20); do
  api_ok=0
  if [[ -n "${API_PID}" ]]; then
    curl -sf http://127.0.0.1:8004/health >/dev/null && api_ok=1
  else
    curl -sf "${SCENARIO_DIRECTOR_URL}/health" >/dev/null && api_ok=1
  fi
  if [[ "${api_ok}" -eq 1 ]] && curl -sf http://127.0.0.1:8090/ >/dev/null; then
    echo ""
    echo "Sim control: http://127.0.0.1:8090"
    if [[ -n "${API_PID}" ]]; then
      echo "Sim API:     http://127.0.0.1:8004 (legacy)"
      echo "Stop: kill ${API_PID} ${UI_PID}"
    else
      echo "Sim API:     ${SCENARIO_DIRECTOR_URL}"
      echo "Stop: kill ${UI_PID}"
    fi
    exit 0
  fi
  sleep 2
done

echo "Failed to start sim control stack" >&2
exit 1
