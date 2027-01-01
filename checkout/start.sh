#!/usr/bin/env bash
# Start sim-control UI (PORT) + scenario-director (API_PORT); Redis on REDIS_PORT when available.
set -euo pipefail
: "${CHECKOUT_ARTIFACTS:?}"
: "${PORT:?}"
: "${API_PORT:?}"
: "${REDIS_PORT:?}"
: "${LOOP_ROOT:?}"

# shellcheck source=/dev/null
source "${LOOP_ROOT}/scripts/checkout/_lib.sh"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PIDS_FILE="${CHECKOUT_ARTIFACTS}/pids.txt"
LOG="${CHECKOUT_ARTIFACTS}/checkout.log"
: >"$PIDS_FILE"
: >"$LOG"

export PYTHONPATH="${ROOT}/packages/uci_common/src"

start_setsid() {
  # shellcheck disable=SC2068
  setsid "$@" >>"$LOG" 2>&1 &
  echo $! >>"$PIDS_FILE"
}

ensure_scenario_director_deps() {
  python3 -c "import fastapi, uvicorn, redis" 2>/dev/null && return 0
  python3 -m pip install --user -q -r "${ROOT}/services/scenario-director/requirements.txt"
  python3 -m pip install --user -q -e "${ROOT}/packages/uci_common"
}

start_redis_native() {
  if [[ "${CHECKOUT_REDIS_MODE:-auto}" == "memory" ]]; then
    export REDIS_URL="memory://"
    return 0
  fi
  if command -v redis-server >/dev/null 2>&1; then
    start_setsid redis-server --port "$REDIS_PORT" --bind 127.0.0.1 --save "" --appendonly no
    wait_for_port "$REDIS_PORT" 15
    export REDIS_URL="redis://127.0.0.1:${REDIS_PORT}/0"
    return 0
  fi
  export REDIS_URL="memory://"
  echo "checkout: no redis-server; scenario-director using REDIS_URL=memory://" >>"$LOG"
}

start_scenario_director_native() {
  ensure_scenario_director_deps
  export REDIS_URL="${REDIS_URL:-memory://}"
  start_setsid env REDIS_URL="$REDIS_URL" PYTHONPATH="$PYTHONPATH" \
    python3 -m uvicorn app.main:app --host 127.0.0.1 --port "$API_PORT" \
    --app-dir "${ROOT}/services/scenario-director"
  wait_for_port "$API_PORT" 30
}

start_publishers_docker() {
  local project="omsim${CHECKOUT_PORT_BASE:-$$}"
  export COMPOSE_PROJECT_NAME="$project"
  printf 'COMPOSE_PROJECT_NAME=%s\n' "$project" >"${CHECKOUT_ARTIFACTS}/compose.env"
  docker compose \
    -f docker-compose.publishers.yml \
    -f checkout/compose.checkout.yml \
    up -d --build redis scenario-director >>"$LOG" 2>&1
  wait_for_port "$REDIS_PORT" 120
  wait_for_port "$API_PORT" 120
}

start_sim_control_ui() {
  local web="${ROOT}/services/sim-control/web"
  export SCENARIO_DIRECTOR_URL="http://127.0.0.1:${API_PORT}"
  export VITE_API_URL="$SCENARIO_DIRECTOR_URL"

  if [[ ! -d "${web}/node_modules" ]]; then
    (cd "$web" && npm install --silent) >>"$LOG" 2>&1
  fi
  (cd "$web" && npm run build --silent) >>"$LOG" 2>&1

  start_setsid bash -c "cd '${web}' && exec env VITE_API_URL='${VITE_API_URL}' npm run preview -- --port '${PORT}' --host 127.0.0.1"
  # preview spawns under setsid session; give vite a moment after listen
  wait_for_port "$PORT" 60
}

use_docker=0
if [[ "${CHECKOUT_USE_DOCKER:-auto}" == "1" ]]; then
  use_docker=1
elif [[ "${CHECKOUT_USE_DOCKER:-auto}" == "auto" ]] && command -v docker >/dev/null 2>&1; then
  if docker compose version >/dev/null 2>&1; then
    use_docker=1
  fi
fi

if [[ "$use_docker" -eq 1 ]]; then
  start_publishers_docker
else
  start_redis_native
  start_scenario_director_native
fi

start_sim_control_ui