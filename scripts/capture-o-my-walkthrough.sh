#!/usr/bin/env bash
# Delegate to battlespace-manager walkthrough capture.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BM="${BATTLESPACE_MANAGER_ROOT:-$(cd "$ROOT/../battlespace-manager" && pwd)}"
export OMY_ROOT="${OMY_ROOT:-$(cd "$ROOT/../o-my" && pwd)}"
export OMYSIM_ROOT="$ROOT"
exec "${BM}/scripts/capture-o-my-walkthrough.sh" "$@"
