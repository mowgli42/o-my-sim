"""Generate noisy sensed tracks and observations from ground-truth state."""

from __future__ import annotations

import random
from typing import Any

from oms_uci_sim.config import FeedConfig
from oms_uci_sim.models import GroundTruthState, SensedTrack, SensorObservation
from oms_uci_sim.retribution_loader import RetributionLoader


NM_TO_DEG = 1.0 / 60.0


def _jitter(value: float, error_nm: float, rng: random.Random) -> float:
    return value + (rng.random() - 0.5) * 2.0 * error_nm * NM_TO_DEG


class FeedSimulator:
    """Emit SensedTrack / SensorObservation from ground truth with detection model."""

    def __init__(
        self,
        loader: RetributionLoader,
        *,
        awacs: FeedConfig | None = None,
        satellite: FeedConfig | None = None,
        seed: int = 42,
    ) -> None:
        self._loader = loader
        self._awacs = awacs or FeedConfig()
        self._satellite = satellite or FeedConfig(update_interval_sec=30.0)
        self._rng = random.Random(seed)

    def _feed_config(self, source_feed: str) -> FeedConfig:
        if source_feed in ("AWACS", "LINK16"):
            return self._awacs
        return self._satellite

    def track_from_truth(
        self,
        truth: GroundTruthState,
        *,
        source_feed: str,
        track_id: str | None = None,
    ) -> SensedTrack | None:
        unit = self._loader.get_unit(truth.platform_id)
        if unit is None:
            return None
        cfg = self._feed_config(source_feed)
        if self._rng.random() > cfg.detection_probability:
            return None
        pos = truth.position
        lat = _jitter(pos.latitude, cfg.position_error_nm, self._rng)
        lon = _jitter(pos.longitude, cfg.position_error_nm, self._rng)
        iff_aff = unit.get("affiliation", "UNKNOWN")
        domain = unit.get("domain", "AIR")
        ptype = unit.get("aircraft", unit.get("type", ""))
        tid = track_id or self._default_track_id(source_feed, truth.platform_id)
        return SensedTrack(
            track_id=tid,
            source_feed=source_feed,
            domain=domain,
            latitude=lat,
            longitude=lon,
            altitude_feet=pos.altitude_feet,
            heading_deg=pos.heading_deg,
            ground_speed_kts=pos.ground_speed_kts,
            platform_type=ptype,
            affiliation=iff_aff,
            callsign=unit.get("callsign", unit.get("name", truth.platform_id)),
            track_quality=round(0.75 + self._rng.random() * 0.2, 2),
            sim_time_min=truth.sim_time_min,
        )

    def _default_track_id(self, source_feed: str, platform_id: str) -> str:
        if source_feed == "LINK16":
            return f"L16-TN-{platform_id[-2:]}"
        if source_feed == "AWACS":
            return f"BW-{platform_id}"
        if source_feed == "MTI":
            return f"MTI-{platform_id}"
        if source_feed == "AIS":
            unit = self._loader.get_unit(platform_id) or {}
            return f"AIS-{unit.get('mmsiSim', platform_id)}"
        return f"{source_feed}-{platform_id}"

    def observation_for_cue(
        self,
        cue: dict[str, Any],
        sim_time_min: float,
    ) -> SensorObservation | None:
        if sim_time_min < float(cue.get("activeAfterMin", 0)):
            return None
        cfg = self._satellite
        if self._rng.random() > cfg.detection_probability:
            return None
        lat = _jitter(float(cue["latitude"]), cfg.position_error_nm, self._rng)
        lon = _jitter(float(cue["longitude"]), cfg.position_error_nm, self._rng)
        return SensorObservation(
            observation_id=cue["id"],
            source_feed="SAT_SIGINT" if cue.get("type") == "SIGINT" else "SAT-IMINT",
            observation_type="SIGNAL_CUE",
            latitude=lat,
            longitude=lon,
            confidence=float(cue.get("confidence", 0.7)),
            target_entity_id=cue.get("targetEntityId", ""),
            emitter_or_target_type=cue.get("type", "SIGINT"),
            semi_major_nm=float(cue.get("semiMajorNm", 1.5)),
            semi_minor_nm=float(cue.get("semiMinorNm", 0.8)),
            sim_time_min=sim_time_min,
        )

    def generate_tick(
        self,
        truths: dict[str, GroundTruthState],
        active_feeds: set[str],
    ) -> tuple[list[SensedTrack], list[SensorObservation]]:
        tracks: list[SensedTrack] = []
        observations: list[SensorObservation] = []
        sim_time = next(iter(truths.values())).sim_time_min if truths else 0.0

        for feed in self._loader.feed_configs():
            feed_id = feed.get("feedId", "")
            if feed_id and feed_id not in active_feeds and active_feeds:
                continue
            source = feed.get("sourceFeed", "LINK16")
            if source in ("SAT_SIGINT", "SAT-IMINT"):
                continue
            for target in feed.get("targets", []):
                truth = truths.get(target)
                if truth is None:
                    continue
                tr = self.track_from_truth(truth, source_feed=source)
                if tr:
                    tracks.append(tr)

        for cue in self._loader.satellite_cues():
            obs = self.observation_for_cue(cue, sim_time)
            if obs:
                observations.append(obs)
        return tracks, observations
