"""Typer CLI for OMS-UCI-SIM."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from oms_uci_sim.config import SimConfig, load_config
from oms_uci_sim.demo import load_feed_fusion_fixture, run_feed_fusion_fixture

app = typer.Typer(help="OMS-UCI-SIM: Retribution scenarios + UCI output for o-my-sim")


@app.command("config")
def config_validate(path: Path) -> None:
    """Validate a YAML scenario configuration file."""
    cfg = load_config(path)
    typer.echo(f"OK: scenario={cfg.scenario_id} mode={cfg.time_mode} end={cfg.end_time_min}min")


@app.command("fuse-demo")
def fuse_demo(
    fixture: Path = typer.Option(
        Path("fixtures/oms_uci_sim/feed_fusion_demo.json"),
        "--fixture",
        "-f",
        help="Feed fusion demo JSON fixture",
    ),
    json_out: bool = typer.Option(False, "--json", help="Emit full snapshot as JSON"),
) -> None:
    """Run multi-feed ingest → correlate → OMS platform fusion demo."""
    data = load_feed_fusion_fixture(fixture)
    pipeline = run_feed_fusion_fixture(data)
    snap = pipeline.snapshot()
    interfaces = pipeline.verify_message_interfaces()

    typer.echo(f"Scenario: {data.get('scenario_id', 'feed_fusion')}")
    typer.echo(f"Sim time: {snap.sim_time_min} min")
    typer.echo(f"Feeds ingested: {', '.join(snap.feeds_seen)}")
    typer.echo(f"Correlated entities: {snap.entity_count}")
    typer.echo(f"Correlation events: {len(snap.correlation_events)}")
    typer.echo(f"OMS platform links: {len(snap.platform_links)}")
    for row in snap.platform_context:
        typer.echo(f"  · {row['entity_id']} → {row['platform_id']} ({row['callsign']}) readiness={row['readiness']}")
    typer.echo("Bus interface round-trips:")
    for topic, count in sorted(interfaces.items()):
        typer.echo(f"  {topic}: {count} messages OK")

    if json_out:
        payload = {
            "entities": [e.entity_id for e in snap.entities.values()],
            "platform_links": snap.platform_links,
            "feeds": snap.feeds_seen,
            "fusion_row_kinds": sorted({r["kind"] for r in snap.fusion_rows}),
        }
        typer.echo(json.dumps(payload, indent=2))


@app.command("run")
def run_sim(
    config: Path = typer.Option(..., "--config", "-c", help="YAML config path"),
    dry_run: bool = typer.Option(False, help="Load config only; orchestrator wired in Phase 5"),
) -> None:
    """Run a simulation (orchestrator implementation follows in Phase 5)."""
    cfg = load_config(config)
    if dry_run:
        typer.echo(f"Dry run: {cfg.scenario_id} ({cfg.start_time_min}-{cfg.end_time_min} min)")
        return
    typer.echo(
        "Simulator orchestrator not yet wired (Phase 5). "
        f"Config '{cfg.scenario_id}' validated — use --dry-run until o-my-sim-8o8 lands."
    )
    raise typer.Exit(code=2)


@app.callback()
def main() -> None:
    """OMS-UCI-SIM CLI."""
