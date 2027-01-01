#!/usr/bin/env bash
set -euo pipefail
: "${PORT:?}"
: "${API_PORT:?}"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# shellcheck source=ensure-venv.sh
source "${ROOT}/checkout/ensure-venv.sh"

echo "== scenario-director health =="
health="$(curl -fsS "http://127.0.0.1:${API_PORT}/health")"
echo "$health" | grep -q '"service"[[:space:]]*:[[:space:]]*"scenario-director"'
echo "$health" | grep -q '"status"[[:space:]]*:[[:space:]]*"ok"'

echo "== sim-control UI =="
page="$(curl -fsS "http://127.0.0.1:${PORT}/")"
echo "$page" | grep -qi 'o-my-sim'

echo "== sim status via UI proxy =="
status="$(curl -fsS "http://127.0.0.1:${PORT}/api/sim/status")"
echo "$status" | grep -q '"sim_minutes"'
echo "$status" | grep -q '"scenario_id"'

echo "== unit / fixture tests (memory bus) =="
export REDIS_URL="${REDIS_URL:-memory://}"
export PYTHONPATH="${ROOT}/packages/uci_common/src:${ROOT}/packages/oms_uci_sim/src"
./scripts/run-tests.sh

if [[ -f "${ROOT}/../o-my/scripts/check-omy-compat.py" ]]; then
  echo "== o-my cross-stack compat (sibling) =="
  python "${ROOT}/../o-my/scripts/check-omy-compat.py" --omy-root "${ROOT}/../o-my"
else
  echo "skip: ../o-my sibling not present; cross-stack compat not checked (private o-my is laptop-only)"
fi

echo "smoke OK"