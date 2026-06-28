#!/usr/bin/env python3
"""Check compat/tested-against.json against sibling o-my manifest."""
import subprocess
import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parents[1]
omy_root = Path(__import__("os").environ.get("OMY_ROOT", repo_root.parent / "o-my"))
script = omy_root / "scripts" / "check-omy-compat.py"
if not script.is_file():
    print(f"o-my not found at {omy_root}", file=sys.stderr)
    sys.exit(2)
subprocess.run(
    [
        sys.executable,
        str(script),
        "--omy-root",
        str(omy_root),
        "--tested-against",
        str(repo_root / "compat" / "tested-against.json"),
    ],
    check=True,
)
