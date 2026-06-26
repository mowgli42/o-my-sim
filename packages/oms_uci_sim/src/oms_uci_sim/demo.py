"""Load feed-fusion demo fixtures and run the pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from uci_common.gw_messages import PlatformStatusReport

from oms_uci_sim.feed_fusion import FeedFusionPipeline
from oms_uci_sim.models import SensedTrack, SensorObservation
from oms_uci_sim.platform_linker import platform_status_from_fixture
from oms_uci_sim.platform_registry import PlatformRegistry


def load_feed_fusion_fixture(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_feed_fusion_fixture(
    fixture: dict[str, Any],
    *,
    fleet_path: str | Path | None = None,
) -> FeedFusionPipeline:
    """Execute a multi-feed fixture through ingest → correlate → OMS link."""
    registry = PlatformRegistry()
    fleet_file = fleet_path or fixture.get("fleet_fixture", "fixtures/scenarios/coalition_fleet_addon.json")
    root = Path(__file__).resolve().parents[4]
    fleet_full = root / fleet_file if not Path(fleet_file).is_absolute() else Path(fleet_file)
    if fleet_full.is_file():
        registry = PlatformRegistry.from_json_file(fleet_full)

    pipeline = FeedFusionPipeline(
        correlation_defaults=fixture.get("correlation_defaults"),
        platform_registry=registry,
        platform_link_gate_nm=float(fixture.get("platform_link_gate_nm", 4.0)),
    )
    sim_time = float(fixture.get("sim_time_min", 0.0))
    pipeline.set_sim_time(sim_time)

    for plat in fixture.get("platform_status", []):
        if "platform_id" in plat:
            pipeline.ingest_platform_status(PlatformStatusReport(**plat))
        elif "platformId" in plat:
            pipeline.ingest_platform_status(platform_status_from_fixture(plat, sim_time))

    for track_data in fixture.get("tracks", []):
        pipeline.ingest_sensed_track(SensedTrack.model_validate(track_data))

    for obs_data in fixture.get("observations", []):
        pipeline.ingest_observation(SensorObservation.model_validate(obs_data))

    return pipeline
