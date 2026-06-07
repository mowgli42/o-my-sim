#!/usr/bin/env python3
"""Run mission-advisor MCP server over stdio (Cursor / Claude Desktop)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "uci_common" / "src"))
sys.path.insert(0, str(ROOT / "services" / "mission-advisor" / "app"))

os.environ.setdefault("ADVISOR_URL", "http://127.0.0.1:8005")
os.environ.setdefault("MCP_USE_HTTP", "1")

from mcp_stdio import mcp  # noqa: E402

if __name__ == "__main__":
    mcp.run()
