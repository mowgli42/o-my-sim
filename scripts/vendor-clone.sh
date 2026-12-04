#!/usr/bin/env bash
# Clone reference repos for OMS-UCI-SIM development.
# Usage: ./scripts/vendor-clone.sh [target_dir]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENDOR="${1:-$ROOT/vendor}"

mkdir -p "$VENDOR"

clone_if_missing() {
  local name="$1"
  local url="$2"
  local dest="$VENDOR/$name"
  if [[ -d "$dest/.git" ]]; then
    echo "skip $name (exists)"
  else
    echo "clone $name"
    git clone --depth 1 "$url" "$dest"
  fi
}

clone_if_missing dcs_retribution https://github.com/dcs-retribution/dcs-retribution.git
clone_if_missing pydcs https://github.com/pydcs/dcs.git
clone_if_missing open-arsenal-uci https://github.com/open-arsenal/uci.git
clone_if_missing open-arsenal-oms https://github.com/open-arsenal/oms.git

cat <<EOF

Vendor repos under: $VENDOR

  dcs_retribution   — mission/campaign generation
  pydcs             — DCS mission file parsing
  open-arsenal-uci  — UCI schemas and message definitions
  open-arsenal-oms  — OMS platform/service models

Install sim package:
  .venv/bin/pip install -e packages/uci_common -e packages/oms_uci_sim

Optional DCS extras:
  .venv/bin/pip install -e 'packages/oms_uci_sim[dcs]'

EOF
