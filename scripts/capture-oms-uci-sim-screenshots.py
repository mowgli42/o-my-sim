#!/usr/bin/env python3
"""Capture OMS-UCI-SIM CLI and architecture screenshots for README."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images" / "oms-uci-sim"
OUT.mkdir(parents=True, exist_ok=True)


def cli_output() -> str:
    cmds = [
        [str(ROOT / ".venv" / "bin" / "oms-uci-sim"), "--help"],
        [
            str(ROOT / ".venv" / "bin" / "oms-uci-sim"),
            "config",
            str(ROOT / "fixtures" / "oms_uci_sim" / "example.yaml"),
        ],
        [str(ROOT / ".venv" / "bin" / "bd"), "ready"],
    ]
    blocks: list[str] = []
    for cmd in cmds:
        try:
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=30)
            label = " ".join(cmd[-2:] if len(cmd) > 2 else cmd)
            blocks.append(f"$ {label}\n{r.stdout}{r.stderr}".strip())
        except Exception as exc:
            blocks.append(f"$ {' '.join(cmd)}\n(error: {exc})")
    return "\n\n".join(blocks)


def architecture_html() -> str:
    return """<!DOCTYPE html>
<html><head>
<meta charset="utf-8"/>
<style>
  body { font-family: system-ui, sans-serif; background: #0f1419; color: #e6edf3; padding: 32px; }
  h1 { font-size: 22px; margin-bottom: 8px; }
  p { color: #8b949e; font-size: 14px; max-width: 900px; }
  .flow { display: flex; flex-direction: column; gap: 12px; margin-top: 24px; max-width: 720px; }
  .box { border: 1px solid #30363d; border-radius: 8px; padding: 14px 18px; background: #161b22; }
  .box strong { color: #58a6ff; }
  .arrow { text-align: center; color: #484f58; font-size: 18px; }
  .reuse { border-color: #238636; }
  .new { border-color: #8957e5; }
  .tag { font-size: 11px; padding: 2px 8px; border-radius: 999px; margin-left: 8px; }
  .tag.reuse { background: #23863633; color: #3fb950; }
  .tag.new { background: #8957e533; color: #a371f7; }
</style></head><body>
  <h1>OMS-UCI-SIM architecture (Phase 0–7)</h1>
  <p>Extends o-my-sim — reuses platform routes, feeds, UCI messages, and Redis bus.</p>
  <div class="flow">
    <div class="box new"><strong>DCS Retribution / pydcs</strong><span class="tag new">new</span><br/>Campaign JSON, aircraft routes, ATO timing</div>
    <div class="arrow">↓</div>
    <div class="box new"><strong>oms_uci_sim GroundTruthProvider</strong><span class="tag new">new</span><br/>Interpolated positions at sim time T</div>
    <div class="arrow">↓</div>
    <div class="box reuse"><strong>OMS platform layer</strong><span class="tag reuse">extends uci_common</span><br/>Fighter, AWACS, SatelliteProxy + registry</div>
    <div class="arrow">↓</div>
    <div class="box reuse"><strong>AWACS / SAT feed simulators</strong><span class="tag reuse">gulfwar_sim/feeds</span><br/>Noisy tracks — ground truth never published</div>
    <div class="arrow">↓</div>
    <div class="box reuse"><strong>UCI XML + Redis uci.* topics</strong><span class="tag reuse">gw_messages, bus.py</span><br/>TrackReport, PlatformStatus, SignalReport</div>
    <div class="arrow">↓</div>
    <div class="box reuse"><strong>Gulf War microservices + battlespace display</strong><span class="tag reuse">existing stack</span><br/>Correlator, task-allocator, kill-chain, Svelte UI</div>
  </div>
</body></html>"""


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("pip install playwright && python -m playwright install chromium", file=sys.stderr)
        return 1

    cli_text = cli_output()
    cli_html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
  body {{ background: #1e1e1e; color: #d4d4d4; font-family: 'JetBrains Mono', 'Fira Code', monospace;
         font-size: 13px; padding: 24px; line-height: 1.5; }}
  pre {{ white-space: pre-wrap; margin: 0; }}
  h2 {{ font-family: system-ui; color: #fff; font-size: 16px; margin: 0 0 16px; }}
</style></head><body>
  <h2>OMS-UCI-SIM — CLI &amp; beads workflow</h2>
  <pre>{cli_text.replace("&", "&amp;").replace("<", "&lt;")}</pre>
</body></html>"""

    html_path = OUT / "_cli.html"
    arch_path = OUT / "_arch.html"
    html_path.write_text(cli_html, encoding="utf-8")
    arch_path.write_text(architecture_html(), encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1200, "height": 700})
        page.goto(arch_path.as_uri(), wait_until="domcontentloaded")
        page.screenshot(path=str(OUT / "architecture-flow.png"))
        page.set_viewport_size({"width": 1100, "height": 820})
        page.goto(html_path.as_uri(), wait_until="domcontentloaded")
        page.screenshot(path=str(OUT / "cli-and-beads.png"), full_page=True)
        browser.close()

    html_path.unlink(missing_ok=True)
    arch_path.unlink(missing_ok=True)
    print(f"Wrote {OUT}/architecture-flow.png and cli-and-beads.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
