#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export PYTHONPATH="${ROOT}/packages/uci_common/src:${ROOT}/services/battlespace-display/api:${ROOT}/services/task-allocator:${ROOT}/services/kill-chain-service:${PYTHONPATH:-}"
# Avoid blocking redis.subscribe in service TestClient tests unless integration job sets REDIS_URL
export REDIS_URL="${REDIS_URL:-memory://}"

pip install -q fastapi httpx 2>/dev/null || pip install fastapi httpx

echo "== Scenario fixture =="
python3 scripts/validate-scenario.py

echo "== Gulf War engine unit tests =="
python3 -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | tail -20

echo "OK"
