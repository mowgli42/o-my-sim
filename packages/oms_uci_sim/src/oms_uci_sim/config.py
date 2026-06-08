"""YAML configuration loader for OMS-UCI-SIM runs."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


class FeedConfig(BaseModel):
    update_interval_sec: float = 5.0
    detection_probability: float = 0.85
    position_error_nm: float = 0.5
    coverage_radius_nm: float = 250.0


class OutputConfig(BaseModel):
    format: Literal["xml", "redis", "both"] = "both"
    directory: str = "output/oms_uci_sim"
    redis_url: str = "redis://localhost:6379/0"


class ExternalAssetConfig(BaseModel):
    platform_id: str
    kind: str
    pattern: Literal["orbit", "racetrack", "transit", "station"] = "orbit"
    center_lat: float
    center_lon: float
    radius_nm: float = 60.0
    altitude_feet: float = 30000.0
    speed_kts: float = 400.0
    waypoints: list[dict[str, float]] = Field(default_factory=list)


class SimConfig(BaseModel):
    scenario_id: str = "gulf_war_demo"
    campaign_path: str = ""
    start_time_min: float = 0.0
    end_time_min: float = 120.0
    time_mode: Literal["realtime", "accelerated", "step"] = "accelerated"
    time_compression: float = 60.0
    random_seed: int = 42
    awacs: FeedConfig = Field(default_factory=FeedConfig)
    satellite: FeedConfig = Field(default_factory=lambda: FeedConfig(update_interval_sec=30.0))
    output: OutputConfig = Field(default_factory=OutputConfig)
    external_assets: list[ExternalAssetConfig] = Field(default_factory=list)


def load_config(path: str | Path) -> SimConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return SimConfig.model_validate(data or {})
