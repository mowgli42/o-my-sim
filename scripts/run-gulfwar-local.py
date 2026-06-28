#!/usr/bin/env python3
"""Delegate to battlespace-manager embedded Gulf War battlespace API."""
from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BM = os.environ.get("BATTLESPACE_MANAGER_ROOT", os.path.join(ROOT, "..", "battlespace-manager"))
script = os.path.join(BM, "scripts", "run-battlespace-local.py")
if not os.path.isfile(script):
    print(f"battlespace-manager not found at {BM}", file=sys.stderr)
    sys.exit(1)
os.environ.setdefault("OMYSIM_ROOT", ROOT)
subprocess.run([sys.executable, script], check=True)
