"""Map oms_uci_sim sensed models to uci_common UCI-lite message types."""

from __future__ import annotations

from uci_common.gw_messages import RawTrackUpdate, SignalReport

from oms_uci_sim.models import SensedTrack, SensorObservation


def sensed_track_to_raw(track: SensedTrack) -> RawTrackUpdate:
    """Convert a feed-simulator track to a bus-ready RawTrackUpdate."""
    iff = "UNKNOWN"
    if track.affiliation == "COALITION":
        iff = "FRIEND"
    elif track.affiliation == "OPFOR":
        iff = "HOSTILE"
    return RawTrackUpdate(
        track_id=track.track_id,
        source_feed=track.source_feed,
        domain=track.domain,
        latitude=track.latitude,
        longitude=track.longitude,
        altitude_feet=track.altitude_feet,
        heading_deg=track.heading_deg,
        ground_speed_kts=track.ground_speed_kts,
        platform_type=track.platform_type,
        iff_mode=iff,
        affiliation=track.affiliation,
        callsign=track.callsign,
        track_quality=track.track_quality,
    )


def observation_to_signal(obs: SensorObservation) -> SignalReport:
    """Convert a satellite/SIGINT observation to a SignalReport."""
    report_type = obs.observation_type
    if report_type in ("IMINT", "SIGINT", "SIGNAL_CUE"):
        pass
    elif "SIGINT" in obs.source_feed.upper():
        report_type = "SIGNAL_CUE"
    else:
        report_type = "IMINT"
    return SignalReport(
        report_id=obs.observation_id,
        source_feed=obs.source_feed,
        report_type=report_type,
        latitude=obs.latitude,
        longitude=obs.longitude,
        confidence=obs.confidence,
        target_entity_id=obs.target_entity_id,
        emitter_or_target_type=obs.emitter_or_target_type,
        semi_major_nm=obs.semi_major_nm,
        semi_minor_nm=obs.semi_minor_nm,
        orientation_deg=obs.orientation_deg,
    )
