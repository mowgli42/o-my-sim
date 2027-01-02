"""PYTHONPATH for functional Gherkin steps (mirrors run-tests.sh packages)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for sub in (
    ROOT / "packages" / "uci_common" / "src",
    ROOT / "packages" / "oms_uci_sim" / "src",
):
    sub_s = str(sub)
    if sub_s not in sys.path:
        sys.path.insert(0, sub_s)