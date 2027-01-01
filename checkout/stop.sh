#!/usr/bin/env bash
set -euo pipefail
: "${CHECKOUT_ARTIFACTS:?}"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PIDS_FILE="${CHECKOUT_ARTIFACTS}/pids.txt"

stop_pid_list() {
  [[ -f "$PIDS_FILE" ]] || return 0
  local pid
  while IFS= read -r pid; do
    [[ -n "$pid" ]] || continue
    kill -- "-${pid}" 2>/dev/null || kill "$pid" 2>/dev/null || true
  done <"$PIDS_FILE"
  sleep 0.5
  while IFS= read -r pid; do
    [[ -n "$pid" ]] || continue
    kill -9 -- "-${pid}" 2>/dev/null || kill -9 "$pid" 2>/dev/null || true
  done <"$PIDS_FILE" || true
}

compose_down() {
  local envf="${CHECKOUT_ARTIFACTS}/compose.env"
  [[ -f "$envf" ]] || return 0
  # shellcheck disable=SC1090
  source "$envf"
  [[ -n "${COMPOSE_PROJECT_NAME:-}" ]] || return 0
  if command -v docker >/dev/null 2>&1; then
    (
      cd "$ROOT"
      docker compose \
        -f docker-compose.publishers.yml \
        -f checkout/compose.checkout.yml \
        -p "$COMPOSE_PROJECT_NAME" \
        down --remove-orphans \
        2>/dev/null || true
    )
  fi
}

stop_pid_list
compose_down

# ponytail: port sweep → only when checkout env vars are set
for var in PORT API_PORT REDIS_PORT; do
  p="${!var:-}"
  [[ "$p" =~ ^[0-9]+$ ]] || continue
  fuser -k "${p}/tcp" 2>/dev/null || true
done