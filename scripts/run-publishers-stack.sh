#!/usr/bin/env bash
# Start o-my-sim publisher-only stack (no sim-side correlator / task-allocator / kill chain).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
exec docker compose -f docker-compose.publishers.yml up --build "$@"
