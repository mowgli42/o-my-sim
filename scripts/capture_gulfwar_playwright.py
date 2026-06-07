#!/usr/bin/env python3
"""Capture Gulf War UI screenshots via Playwright."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "images"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("pip install playwright && playwright install chromium", file=sys.stderr)
        return 1

    tabs = [
        ("gulfwar-map.png", "Battlespace"),
        ("gulfwar-fusion.png", "Fusion log"),
        ("gulfwar-tasking.png", "Tasking"),
        ("gulfwar-killchain.png", "Kill chain"),
    ]
    IMG.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        page.goto(BASE, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(5000)
        for name, label in tabs:
            print(f"Capturing {name} ({label}) ...")
            page.get_by_role("button", name=label).click()
            page.wait_for_timeout(2000)
            page.screenshot(path=str(IMG / name), full_page=False)
        browser.close()
    print(f"Wrote {len(shots)} screenshots to {IMG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
