"""Typer CLI for OMS-UCI-SIM."""

from __future__ import annotations

from pathlib import Path

import typer

from oms_uci_sim.config import SimConfig, load_config

app = typer.Typer(help="OMS-UCI-SIM: Retribution scenarios + UCI output for o-my-sim")


@app.command("config")
def config_validate(path: Path) -> None:
    """Validate a YAML scenario configuration file."""
    cfg = load_config(path)
    typer.echo(f"OK: scenario={cfg.scenario_id} mode={cfg.time_mode} end={cfg.end_time_min}min")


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
