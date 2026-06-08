"""Smoke tests for oms_uci_sim Phase 0."""

from __future__ import annotations

from pathlib import Path

import yaml

from oms_uci_sim.config import SimConfig, load_config
from oms_uci_sim.models import GroundTruthState, PlatformModel, PlatformKind, Position, SensedTrack


FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "oms_uci_sim" / "example.yaml"


def test_load_example_config() -> None:
    cfg = load_config(FIXTURE)
    assert cfg.scenario_id == "gulf_war_retribution_demo"
    assert cfg.awacs.detection_probability == 0.88
    assert len(cfg.external_assets) == 1
    assert cfg.external_assets[0].platform_id == "AWACS-E3-01"


def test_models_round_trip() -> None:
    platform = PlatformModel(
        platform_id="F15-01",
        callsign="VIPER01",
        kind=PlatformKind.FIGHTER,
        platform_type="F-15C",
        affiliation="COALITION",
    )
    data = platform.model_dump()
    assert PlatformModel.model_validate(data).callsign == "VIPER01"

    truth = GroundTruthState(
        platform_id="F15-01",
        sim_time_min=10.0,
        position=Position(latitude=29.5, longitude=47.5, altitude_feet=25000),
    )
    assert truth.position.altitude_feet == 25000

    track = SensedTrack(
        track_id="BW-F15-01",
        source_feed="AWACS",
        latitude=29.51,
        longitude=47.49,
        sim_time_min=10.0,
    )
    assert track.source_feed == "AWACS"


def test_example_yaml_parseable() -> None:
    raw = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    cfg = SimConfig.model_validate(raw)
    assert cfg.time_compression == 120
