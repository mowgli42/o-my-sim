#!/usr/bin/env bash
# Monday demo — preflight then start live presentation stack.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "Running preflight (with API smoke)..."
./scripts/monday-demo-preflight.sh --smoke

echo ""
echo "Starting presentation demo (keeps running — use Ctrl+C or kill PIDs printed at end)..."
exec ./scripts/demo-presentation.sh
