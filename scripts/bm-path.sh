#!/usr/bin/env bash
# Resolve battlespace-manager path for stack scripts.
if [[ -n "${BATTLESPACE_MANAGER_ROOT:-}" ]]; then
  BM_ROOT="${BATTLESPACE_MANAGER_ROOT}"
else
  _sim_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  BM_ROOT="$(cd "${_sim_root}/../battlespace-manager" && pwd)"
fi
export BATTLESPACE_MANAGER_ROOT="${BM_ROOT}"
