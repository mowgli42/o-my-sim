#!/usr/bin/env bash
# Run o-my + o-my-sim demos sequentially and capture walkthrough screenshots.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PY:-python3}"
if [[ -x "${ROOT}/.venv/bin/python" ]]; then
  PY="${ROOT}/.venv/bin/python"
fi
OMY="${OMY_ROOT:-$(cd "$ROOT/../o-my" && pwd)}"
IMG="${ROOT}/docs/images/walkthrough"

stop_o_my() {
  pkill -f "uvicorn app.main:app.*800[1-4]" 2>/dev/null || true
  pkill -f "vite preview.*8080" 2>/dev/null || true
  for port in 8001 8002 8003 8004 8080; do
    fuser -k "${port}/tcp" 2>/dev/null || true
  done
  sleep 1
}

stop_o_my_sim() {
  pkill -f "run-gulfwar-local" 2>/dev/null || true
  pkill -f "vite preview.*8080" 2>/dev/null || true
  for port in 8004 8080 8081; do
    fuser -k "${port}/tcp" 2>/dev/null || true
  done
  sleep 1
}

echo "== Phase 1: o-my ADS-B + commlink stack =="
stop_o_my_sim
chmod +x "${OMY}/scripts/run-stack-local.sh"
"${OMY}/scripts/run-stack-local.sh"

"${PY}" "${ROOT}/scripts/capture-walkthrough-playwright.py"

echo "== Phase 2: o-my-sim Gulf War presentation =="
stop_o_my
export PYTHONPATH="${ROOT}/packages/uci_common/src"
export GULFWAR_PRESENTATION=1
export ADVISOR_EMBEDDED=1

(cd "${ROOT}/services/battlespace-display/web" && npm run build --silent)

"${PY}" "${ROOT}/scripts/run-gulfwar-local.py" &
API_PID=$!
sleep 4

(cd "${ROOT}/services/battlespace-display/web" \
  && VITE_API_URL=http://127.0.0.1:8004 npm run preview -- --port 8080 --host 0.0.0.0) &
UI_PID=$!

for _ in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8004/health >/dev/null && curl -sf http://127.0.0.1:8080/ >/dev/null; then
    break
  fi
  sleep 2
done

curl -sf http://127.0.0.1:8004/health || { echo "o-my-sim API failed"; exit 1; }

"${PY}" "${ROOT}/scripts/capture-walkthrough-playwright.py" --sim http://127.0.0.1:8080 || true

# Tab screenshots via playwright if available
if "${PY}" -c "import playwright" 2>/dev/null; then
  "${PY}" "${ROOT}/scripts/capture-gulfwar-playwright.py" http://127.0.0.1:8080
  cp "${ROOT}/docs/images/gulfwar-"*.png "${IMG}/" 2>/dev/null || true
  cp "${ROOT}/docs/images/presentation/"*.png "${IMG}/" 2>/dev/null || true
fi

echo "== Phase 3: feed fusion CLI =="
export PYTHONPATH="${ROOT}/packages/uci_common/src:${ROOT}/packages/oms_uci_sim/src"
"${PY}" "${ROOT}/scripts/run-feed-fusion-demo.py" > "${IMG}/05-feed-fusion-output.txt" 2>&1 || true

echo ""
echo "Walkthrough screenshots: ${IMG}/"
echo "Live o-my-sim: http://127.0.0.1:8080 (API PID ${API_PID}, UI PID ${UI_PID})"
