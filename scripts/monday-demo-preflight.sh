#!/usr/bin/env bash
# Monday demo preflight — run on the presentation laptop before the briefing.
# Usage: ./scripts/monday-demo-preflight.sh [--smoke] [--skip-tests]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

SMOKE=0
SKIP_TESTS=0
for arg in "$@"; do
  case "$arg" in
    --smoke) SMOKE=1 ;;
    --skip-tests) SKIP_TESTS=1 ;;
    -h|--help)
      echo "Usage: $0 [--smoke] [--skip-tests]"
      echo "  --smoke       Start API ~55s, verify health/reset/kill-chain data"
      echo "  --skip-tests  Skip ./scripts/run-tests.sh"
      exit 0
      ;;
  esac
done

export PYTHONPATH="${ROOT}/packages/uci_common/src"
FAIL=0
warn() { echo "WARN: $*"; }
ok() { echo "OK: $*"; }
die() { echo "FAIL: $*"; FAIL=1; }

echo "=== Monday demo preflight ==="
echo "Repo: $ROOT"
echo ""

echo "--- Dependencies ---"
command -v python3 >/dev/null && ok "python3 $(python3 --version 2>&1)" || die "python3 missing"
command -v node >/dev/null && ok "node $(node --version 2>&1)" || die "node missing"
command -v npm >/dev/null && ok "npm $(npm --version 2>&1)" || die "npm missing"
command -v curl >/dev/null && ok "curl" || die "curl missing"

echo ""
echo "--- Python packages ---"
pip install -q -e packages/uci_common fastapi uvicorn httpx 2>/dev/null || pip install -e packages/uci_common fastapi uvicorn httpx
python3 -c "import uci_common, fastapi, uvicorn" && ok "uci_common + fastapi import" || die "Python imports failed"

echo ""
echo "--- Ports (8004 API, 8080 UI) ---"
for port in 8004 8080; do
  if command -v fuser >/dev/null 2>&1 && fuser "${port}/tcp" >/dev/null 2>&1; then
    warn "port $port in use (stop old demo or: fuser -k ${port}/tcp)"
  else
    ok "port $port available"
  fi
done

echo ""
echo "--- Unit tests ---"
if [[ "$SKIP_TESTS" -eq 1 ]]; then
  warn "skipped run-tests.sh (--skip-tests)"
else
  if ./scripts/run-tests.sh; then
    ok "run-tests.sh"
  else
    die "run-tests.sh failed"
  fi
fi

echo ""
echo "--- Battlespace UI build ---"
if (cd services/battlespace-display/web && npm ci --silent 2>/dev/null || npm install --silent) && \
   (cd services/battlespace-display/web && npm run build --silent); then
  ok "battlespace web build"
else
  die "battlespace web build failed"
fi

echo ""
echo "--- Playwright (optional, for screenshots) ---"
if python3 -c "import playwright" 2>/dev/null; then
  ok "playwright installed"
else
  warn "playwright not installed — run: pip install playwright && python3 -m playwright install chromium"
fi

if [[ "$SMOKE" -eq 1 ]]; then
  echo ""
  echo "--- API smoke (presentation mode, ~55s) ---"
  pkill -f "run-gulfwar-local" 2>/dev/null || true
  fuser -k 8004/tcp 2>/dev/null || true
  sleep 1
  export GULFWAR_PRESENTATION=1
  export ADVISOR_EMBEDDED=1
  python3 scripts/run-gulfwar-local.py &
  API_PID=$!
  cleanup() { kill "$API_PID" 2>/dev/null || true; }
  trap cleanup EXIT

  for i in $(seq 1 25); do
    if curl -sf http://127.0.0.1:8004/health >/dev/null; then
      ok "GET /health"
      break
    fi
    sleep 1
  done
  curl -sf http://127.0.0.1:8004/health >/dev/null || die "API health never came up"

  if curl -sf -X POST http://127.0.0.1:8004/api/demo/reset >/dev/null; then
    ok "POST /api/demo/reset"
  else
    die "demo reset failed"
  fi

  echo "    waiting for scenario (kill chains by ~T+15 presentation pace)..."
  sleep 55
  if python3 << 'PY'
import json, sys, urllib.request
with urllib.request.urlopen("http://127.0.0.1:8004/api/picture", timeout=10) as r:
    d = json.load(r)
sim = d.get("sim_minutes", 0)
kc = len(d.get("kill_chains") or [])
fk = len(d.get("fkcm_targets") or [])
ent = len(d.get("entities") or [])
print(f"    sim_minutes={sim:.1f} entities={ent} kill_chains={kc} fkcm_targets={fk}")
if kc < 1 and fk < 1:
    sys.exit(1)
PY
  then
    ok "picture has kill-chain / FKCM data"
  else
    die "smoke: empty kill-chain table — wait longer or check engine"
  fi
  cleanup
  trap - EXIT
fi

echo ""
if [[ "$FAIL" -eq 0 ]]; then
  echo "=== Preflight PASSED ==="
  echo "Next: ./scripts/monday-demo-go.sh   (or ./scripts/demo-presentation.sh)"
  exit 0
else
  echo "=== Preflight FAILED — fix items above ==="
  exit 1
fi
