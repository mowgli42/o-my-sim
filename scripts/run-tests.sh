#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

BM="${BATTLESPACE_MANAGER_ROOT:-$(cd "$(dirname "$0")/../battlespace-manager" && pwd)}"
export PYTHONPATH="${ROOT}/packages/uci_common/src:${ROOT}/packages/oms_uci_sim/src:${BM}/services/battlespace-display/api:${ROOT}/services/task-allocator:${ROOT}/services/kill-chain-service:${PYTHONPATH:-}"
# Avoid blocking redis.subscribe in service TestClient tests unless integration job sets REDIS_URL
export REDIS_URL="${REDIS_URL:-memory://}"

python3 -c "import fastapi" 2>/dev/null || pip install --break-system-packages -q fastapi httpx
python3 -c "import pydantic" 2>/dev/null || pip install --break-system-packages -q pydantic pyyaml typer lxml

echo "== Scenario fixture =="
python3 scripts/validate-scenario.py

echo "== Gulf War engine unit tests =="
python3 -m unittest discover -s tests -p 'test_*.py' -v

echo "== o-my compatibility =="
if [[ -f "${ROOT}/../o-my/scripts/check-omy-compat.py" ]]; then
  python3 "${ROOT}/../o-my/scripts/check-omy-compat.py" --omy-root "${ROOT}/../o-my" || true
else
  echo "skip: o-my sibling not present"
fi 2>&1 | tail -20

echo "OK"
