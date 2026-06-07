#!/usr/bin/env bash
# Start Gulf War scenario director + sensor sims + processing (requires Redis).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export REDIS_URL="${REDIS_URL:-redis://localhost:6379/0}"
export PYTHONPATH="${ROOT}/packages/uci_common/src:${PYTHONPATH:-}"

pip install -q -e "${ROOT}/packages/uci_common" fastapi uvicorn redis 2>/dev/null || true

run_svc() {
  local name="$1" port="$2"
  (cd "${ROOT}/services/${name}" && python3 -m uvicorn app.main:app --host 127.0.0.1 --port "${port}" --log-level warning) &
  echo "  ${name} → :${port}"
}

echo "Gulf War sim + processing stack (REDIS_URL=${REDIS_URL})"
run_svc scenario-director 8010
run_svc link16-tactical-sensor 8011
run_svc ais-naval-sensor 8012
run_svc awacs-tracker 8013
run_svc mti-sensor 8014
run_svc sat-feed-sensor 8015
run_svc platform-status-sim 8016
run_svc entity-correlator 8017
run_svc task-allocator 8018
run_svc kill-chain-service 8019
run_svc gulfwar-entity-sorter 8020
echo "All microservices running — Ctrl+C to stop"
wait
