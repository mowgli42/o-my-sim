#!/usr/bin/env bash
# Delegate to battlespace-manager presentation demo + screenshots.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BM="${BATTLESPACE_MANAGER_ROOT:-$(cd "$ROOT/../battlespace-manager" && pwd)}"
export OMYSIM_ROOT="$ROOT"
export GULFWAR_PRESENTATION=1
export ADVISOR_EMBEDDED=1
exec "${BM}/scripts/demo-presentation.sh" "$@"
