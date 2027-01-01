#!/usr/bin/env bash
# Repo-local venv for checkout (PEP 668-safe). Must be sourced.
set -euo pipefail
_CHECKOUT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
_CHECKOUT_VENV="${_CHECKOUT_ROOT}/.venv"
if [[ ! -x "${_CHECKOUT_VENV}/bin/python" ]]; then
  python3 -m venv "${_CHECKOUT_VENV}"
fi
export PATH="${_CHECKOUT_VENV}/bin:${PATH}"
pip install -q -r "${_CHECKOUT_ROOT}/services/scenario-director/requirements.txt"
pip install -q -e "${_CHECKOUT_ROOT}/packages/uci_common"
pip install -q -e "${_CHECKOUT_ROOT}/packages/oms_uci_sim[dev]"
unset _CHECKOUT_ROOT _CHECKOUT_VENV