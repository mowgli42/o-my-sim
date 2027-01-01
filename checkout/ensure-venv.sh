#!/usr/bin/env bash
# Repo-local venv for checkout (PEP 668-safe). Must be sourced.
set -euo pipefail
_CHECKOUT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
_CHECKOUT_VENV="${_CHECKOUT_ROOT}/.venv"
if [[ ! -x "${_CHECKOUT_VENV}/bin/python" ]]; then
  python3 -m venv "${_CHECKOUT_VENV}"
fi
export PATH="${_CHECKOUT_VENV}/bin:${PATH}"

_checkout_py() { python -c "$1" 2>/dev/null; }

if ! _checkout_py "import fastapi, uvicorn, redis"; then
  pip install -q -r "${_CHECKOUT_ROOT}/services/scenario-director/requirements.txt"
fi
if ! _checkout_py "import uci_common"; then
  pip install -q -e "${_CHECKOUT_ROOT}/packages/uci_common"
fi
if ! _checkout_py "import oms_uci_sim, httpx; from fastapi.testclient import TestClient"; then
  pip install -q -e "${_CHECKOUT_ROOT}/packages/oms_uci_sim[dev]"
fi

unset _CHECKOUT_ROOT _CHECKOUT_VENV