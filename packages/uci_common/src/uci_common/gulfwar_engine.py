from __future__ import annotations

import math
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable
from uuid import uuid4

from uci_common.geo import haversine_nm, point_in_ellipse_nm
from uci_common.gw_messages import (
    CorrelatedEntity,
    CorrelationEvent,
    KillChainState,
    PlatformStatusReport,
    RawTrackUpdate,
    SignalReport,
    TaskAllocation,
    TaskStatusMsg,
    ThreatPictureUpdate,
    build_correlated_entity_xml,
    build_correlation_event_xml,
    build_killchain_xml,
    build_platform_status_xml,
    build_raw_track_xml,
    build_signal_report_xml,
    build_task_status_xml,
    build_task_xml,
    build_threat_picture_xml,
    parse_correlated_entity_xml,
    parse_correlation_event_xml,
    parse_killchain_xml,
    parse_platform_status_xml,
    parse_raw_track_xml,
    parse_signal_report_xml,
    parse_task_status_xml,
    parse_task_xml,
    parse_threat_picture_xml,
)
from uci_common.messages import CategorizedEntity, TrackReport, build_categorized_entity_xml, build_track_report_xml
from uci_common.demo_scale import apply_bulk_to_scenario, build_bulk_catalog
from uci_common.fkcm import build_fkcm_targets
from uci_common.scenario import load_scenario
from uci_common.mission_ui import (
    build_attention_queue,
    build_bda_items,
    build_entity_registry,
    build_feed_status,
    build_mission_thread,
)
from uci_common.task_readiness import assess_task_readiness
from uci_common.task_allocation_core import select_best_platform
from uci_common.commlink_mapping import CommlinkPlatformMapping
from uci_common.tst_policy import (
    enrich_task_tst_fields,
    promote_tst,
    resolve_role_for_target,
    seed_entity_meta_from_hvts,
)
from uci_common.view_models import build_fusion_rows, build_task_rows, normalize_lifecycle
from uci_common.platform_fusion import build_platform_context, link_entities_to_platforms
from uci_common.topics import (
    TOPIC_CORRELATED,
    TOPIC_CORRELATION_EVENT,
    TOPIC_ENTITY,
    TOPIC_ENTITY_NOTIFICATION,
    TOPIC_KILLCHAIN,
    TOPIC_PLATFORM_STATUS,
    TOPIC_RAW_TRACK,
    TOPIC_SCENARIO_CLOCK,
    TOPIC_SCENARIO_EVENT,
    TOPIC_SIGNAL_REPORT,
    TOPIC_TASK,
    TOPIC_TASK_STATUS,
    TOPIC_THREAT_PICTURE,
)

PublishFn = Callable[[str, str], None]

F2T2EA = ["Find", "Fix", "Track", "Target", "Engage", "Assess"]

ROLE_CAPABILITIES: dict[str, set[str]] = {
    "CAP": {"CAP", "AIR_SUPERIORITY"},
    "SEAD": {"SEAD", "STRIKE"},
    "STRIKE": {"STRIKE", "MARITIME_STRIKE", "DEEP_STRIKE"},
    "DEEP_STRIKE": {"STRIKE", "DEEP_STRIKE"},
    "STRATEGIC_BOMB": {"STRIKE", "DEEP_STRIKE"},
    "STEALTH_STRIKE": {"STRIKE", "DEEP_STRIKE"},
    "CAS": {"CAS", "ARMOR_KILL"},
    "MARITIME_STRIKE": {"STRIKE", "MARITIME_STRIKE"},
    "ISR": {"ISR", "TRACK_FEED", "RECON"},
    "ISR_COLLECTION": {"ISR", "TRACK_FEED", "RECON"},
    "RECON": {"ISR", "TRACK_FEED"},
    "EW_SUPPORT": {"EW_SUPPORT"},
    "TANKER": {"TRACK_FEED"},
}


@dataclass
class EngineSnapshot:
    sim_minutes: float = 0.0
    narrative: str = ""
    entities: list[dict[str, Any]] = field(default_factory=list)
    cues: list[dict[str, Any]] = field(default_factory=list)
    correlation_events: list[dict[str, Any]] = field(default_factory=list)
    platforms: list[dict[str, Any]] = field(default_factory=list)
    tasks: list[dict[str, Any]] = field(default_factory=list)
    kill_chains: list[dict[str, Any]] = field(default_factory=list)
    fkcm_targets: list[dict[str, Any]] = field(default_factory=list)
    track_history: dict[str, list[list[float]]] = field(default_factory=dict)
    threat_picture: dict[str, Any] = field(default_factory=dict)
    fusion_rows: list[dict[str, Any]] = field(default_factory=list)
    task_rows: list[dict[str, Any]] = field(default_factory=list)
    raw_tracks: list[dict[str, Any]] = field(default_factory=list)
    mission_thread: dict[str, Any] = field(default_factory=dict)
    entity_registry: list[dict[str, Any]] = field(default_factory=list)
    feed_status: list[dict[str, Any]] = field(default_factory=list)
    attention_queue: list[dict[str, Any]] = field(default_factory=list)
    bda_items: list[dict[str, Any]] = field(default_factory=list)
    platform_context: list[dict[str, Any]] = field(default_factory=list)


class GulfWarEngine:
    """In-process network-centric warfare pipeline: sensors → correlate → sort → task → kill chain."""

    def __init__(self, publish: PublishFn, scenario: dict[str, Any] | None = None) -> None:
        self._publish = publish
        self._scenario = scenario or load_scenario()
        self._lock = threading.Lock()
        self._sim_minutes = 0.0
        self._narrative = self._scenario.get("description", "")
        self._fired_events: set[int] = set()
        self._active_feeds: set[str] = set()
        self._corr = self._scenario.get("correlationDefaults", {})
        self._task_defaults = self._scenario.get("taskAllocationDefaults", {})
        self._entities: dict[str, CorrelatedEntity] = {}
        self._track_to_entity: dict[str, str] = {}
        self._platforms: dict[str, PlatformStatusReport] = {}
        self._tasks: dict[str, dict[str, Any]] = {}
        self._kill_chains: dict[str, KillChainState] = {}
        self._cues: list[dict[str, Any]] = []
        self._correlation_log: list[dict[str, Any]] = []
        self._bulk = build_bulk_catalog(self._scenario)
        apply_bulk_to_scenario(self._scenario, self._bulk)
        self._hvt_by_id = {h["entityId"]: h for h in self._scenario.get("highValueTargets", [])}
        self._tick_positions: dict[str, dict[str, float]] = {}
        self._entity_meta: dict[str, dict[str, Any]] = seed_entity_meta_from_hvts(
            self._scenario.get("highValueTargets", [])
        )
        self._comm_mapping = CommlinkPlatformMapping.load()
        self._track_history: dict[str, list[list[float]]] = {}
        self._raw_track_log: list[dict[str, Any]] = []
        self._raw_tracks_by_id: dict[str, RawTrackUpdate] = {}
        self._air_tick_cursor = 0
        self._feed_tick_counts: dict[str, int] = {}
        self._threat_picture_cache: dict[str, Any] = {}
        self._external_processing = os.getenv("GULFWAR_EXTERNAL_PROCESSING", "0").lower() in ("1", "true", "yes")
        self._paused = False
        self._disabled_feeds: set[str] = set()
        self._disabled_components: set[str] = set()
        self._init_positions()
        self._init_bulk_positions()
        for hvt in self._scenario.get("highValueTargets", []):
            if hvt.get("killChain", {}).get("driver"):
                eid = hvt["entityId"]
                self._kill_chains[eid] = KillChainState(
                    target_entity_id=eid,
                    target_name=hvt.get("name", eid),
                    phase="Find",
                    notes="Awaiting sensor custody",
                )
                self._entity_meta.setdefault(eid, {})["last_updated_sim"] = 0.0
        for eid in self._entity_meta:
            self._entity_meta[eid].setdefault("last_updated_sim", 0.0)
        self._seed_air_tasking_order()
        self._refresh_picture_state()

    _PRESENTATION_FEEDS = ("LINK16-TACTICAL", "AWACS-MAGIC", "AIS-NAG", "MTI-KUWAIT")

    def set_paused(self, paused: bool) -> None:
        self._paused = bool(paused)

    def set_feed_enabled(self, feed_id: str, enabled: bool) -> None:
        if enabled:
            self._disabled_feeds.discard(feed_id)
            self._active_feeds.add(feed_id)
        else:
            self._disabled_feeds.add(feed_id)
            self._active_feeds.discard(feed_id)

    def set_component_enabled(self, component_id: str, enabled: bool) -> None:
        if enabled:
            self._disabled_components.discard(component_id)
        else:
            self._disabled_components.add(component_id)

    def _seed_presentation_feeds(self) -> None:
        for fid in self._PRESENTATION_FEEDS:
            if fid not in self._disabled_feeds:
                self._active_feeds.add(fid)

    def seek_to(self, offset_minutes: float) -> None:
        """Reset and fast-forward to a scenario offset (for demos and screenshot capture)."""
        was_paused = self._paused
        self._paused = True
        time.sleep(0.05)
        target = max(0.0, float(offset_minutes))
        self.reset()
        self._seed_presentation_feeds()
        step = 1.0
        while self._sim_minutes < target - 1e-6:
            delta = min(step, target - self._sim_minutes)
            with self._lock:
                self._sim_minutes += delta
                self._feed_tick_counts = {}
                self._advance_motion(delta)
            self._process_timeline()
        self._refresh_picture_state()
        self._publish_active_sensor_tracks()
        self._publish(
            TOPIC_SCENARIO_CLOCK,
            f"<ScenarioClock simMinutes=\"{self._sim_minutes:.1f}\"/>",
        )
        self._paused = was_paused

    def sim_control_status(self, *, running: bool) -> dict[str, Any]:
        feed_defs = {
            f.get("feedId", ""): f.get("description", f.get("feedId", ""))
            for f in self._scenario.get("sensorFeeds", [])
            if f.get("feedId")
        }
        feeds = [
            {
                "id": fid,
                "label": label,
                "enabled": fid in self._active_feeds and fid not in self._disabled_feeds,
            }
            for fid, label in feed_defs.items()
        ]
        components = [
            {"id": "scenario_clock", "label": "Scenario clock", "enabled": not self._paused},
            {"id": "advisor", "label": "Mission advisor", "enabled": "advisor" not in self._disabled_components},
        ]
        bookmarks: list[dict[str, Any]] = []
        for ev in self._scenario.get("timeline", []):
            et = ev.get("event", "")
            if et in ("SCENARIO_START", "SCUD_LAUNCH", "TASK_REQUEST", "HVT_PHASE", "POPUP_THREAT"):
                bookmarks.append(
                    {
                        "label": et,
                        "offset_minutes": int(ev.get("simOffsetMinutes", 0)),
                        "narrative": ev.get("narrative", ""),
                    }
                )
        return {
            "sim_minutes": round(self._sim_minutes, 1),
            "running": running,
            "feeds": feeds,
            "components": components,
            "bookmarks": bookmarks[:12],
        }

    def _advance_sim(self, sim_delta_minutes: float) -> None:
        if self._external_processing:
            return
        with self._lock:
            self._sim_minutes += sim_delta_minutes
            self._feed_tick_counts = {}
            self._advance_motion(sim_delta_minutes)
        self._process_timeline()
        self._publish_platform_status()
        self._publish_active_sensor_tracks()
        self._publish_threat_picture()
        self._publish(
            TOPIC_SCENARIO_CLOCK,
            f"<ScenarioClock simMinutes=\"{self._sim_minutes:.1f}\"/>",
        )

    def reset(self) -> None:
        """Reset scenario to T+0 for a fresh demo run."""
        with self._lock:
            self._sim_minutes = 0.0
            self._fired_events.clear()
            self._active_feeds.clear()
            self._entities.clear()
            self._track_to_entity.clear()
            self._platforms.clear()
            self._tasks.clear()
            self._cues.clear()
            self._correlation_log.clear()
            self._track_history.clear()
            self._raw_track_log.clear()
            self._raw_tracks_by_id.clear()
            self._air_tick_cursor = 0
            self._feed_tick_counts.clear()
            self._entity_meta.clear()
            self._entity_meta = seed_entity_meta_from_hvts(self._scenario.get("highValueTargets", []))
            self._narrative = self._scenario.get("description", "")
            self._tick_positions.clear()
            self._init_positions()
            self._init_bulk_positions()
            self._kill_chains.clear()
            for hvt in self._scenario.get("highValueTargets", []):
                if hvt.get("killChain", {}).get("driver"):
                    eid = hvt["entityId"]
                    self._kill_chains[eid] = KillChainState(
                        target_entity_id=eid,
                        target_name=hvt.get("name", eid),
                        phase="Find",
                        notes="Awaiting sensor custody",
                    )
                    self._entity_meta.setdefault(eid, {})["last_updated_sim"] = 0.0
            self._seed_air_tasking_order()
        self._refresh_picture_state()

    def _refresh_picture_state(self) -> None:
        """Hydrate OMS platforms and threat counts for UI immediately after reset/seek."""
        self._publish_platform_status()
        self._publish_threat_picture()

    def _seed_air_tasking_order(self) -> None:
        """Seed ATO strike and ISR collection tasks at T+0 (known targets)."""
        for entry in self._scenario.get("airTaskingOrder", []):
            entity_id = entry.get("entityId", "")
            if not entity_id:
                continue
            task_id = f"ATO-{entity_id}-{entry.get('role', 'TSK')}"
            if task_id in self._tasks:
                continue
            hvt = self._hvt_by_id.get(entity_id)
            target_name = hvt.get("name", entity_id) if hvt else entity_id
            kind = entry.get("taskKind", "STRIKE")
            role = entry.get("role", "STRIKE")
            platform_id = entry.get("assignedPlatformId", "")
            lifecycle = "ACCEPTED" if platform_id else "NEW"
            self._tasks[task_id] = {
                "task_id": task_id,
                "target_entity_id": entity_id,
                "target_name": target_name,
                "assigned_platform_id": platform_id,
                "role": role,
                "task_kind": kind,
                "priority": int(entry.get("priority", 2)),
                "status": lifecycle,
                "lifecycle_state": lifecycle,
                "lifecycle_history": [
                    {"state": "NEW", "sim_minutes": 0.0, "note": "ATO published"},
                    {"state": lifecycle, "sim_minutes": 0.0, "note": entry.get("notes", "ATO assignment")},
                ],
                "assigned_at_sim": 0.0,
                "cost_nm": 0,
                "notes": entry.get("notes", "Air Tasking Order"),
            }
            if platform_id and platform_id in self._platforms:
                ps = self._platforms[platform_id]
                ps.active_task_count = getattr(ps, "active_task_count", 0) + 1

    def _init_positions(self) -> None:
        for p in self._scenario.get("coalitionPlatforms", []):
            pos = p.get("initialPosition") or p.get("orbit", {})
            self._tick_positions[p["platformId"]] = {
                "lat": float(pos.get("lat", 29.0)),
                "lon": float(pos.get("lon", 47.0)),
                "alt": float(pos.get("altitudeFeet", 20000)),
            }
        for p in self._scenario.get("threatPlatforms", []):
            pos = p["initialPosition"]
            self._tick_positions[p["platformId"]] = {
                "lat": float(pos["lat"]),
                "lon": float(pos["lon"]),
                "alt": float(pos.get("altitudeFeet", 15000)),
            }
        for h in self._scenario.get("highValueTargets", []):
            if "initialPosition" in h:
                pos = h["initialPosition"]
                self._tick_positions[h["entityId"]] = {
                    "lat": float(pos["lat"]),
                    "lon": float(pos["lon"]),
                    "alt": 0.0,
                }
        for n in self._scenario.get("navalContacts", []):
            pos = n["initialPosition"]
            self._tick_positions[n["contactId"]] = {
                "lat": float(pos["lat"]),
                "lon": float(pos["lon"]),
                "alt": 0.0,
            }

    def snapshot(self) -> EngineSnapshot:
        with self._lock:
            entities = []
            for e in self._entities.values():
                pos = self._tick_positions.get(e.entity_id, {})
                entities.append(
                    {
                        "entity_id": e.entity_id,
                        "latitude": e.latitude,
                        "longitude": e.longitude,
                        "altitude_feet": pos.get("alt", 0),
                        "domain": e.domain,
                        "affiliation": e.affiliation,
                        "platform_type": e.platform_type,
                        "confidence": e.confidence,
                        "sources": e.contributor_track_ids,
                    }
                )
            kill_chains = [
                {
                    "target_entity_id": k.target_entity_id,
                    "target_name": k.target_name,
                    "phase": k.phase,
                    "active_task_id": k.active_task_id,
                    "notes": k.notes,
                }
                for k in self._kill_chains.values()
            ]
            tasks = list(self._tasks.values())
            fkcm = build_fkcm_targets(
                sim_minutes=self._sim_minutes,
                kill_chains=kill_chains,
                entities=entities,
                tasks=tasks,
                hvt_lookup=self._hvt_by_id,
                entity_meta=self._entity_meta,
            )
            platforms = [self._platform_dict(p) for p in self._platforms.values()]
            corr_slice = list(self._correlation_log[-200:])
            raw_slice = list(self._raw_track_log[-300:])
            cues_with_time = [{**c, "sim_minutes": c.get("sim_minutes", self._sim_minutes)} for c in self._cues]
            fusion = build_fusion_rows(
                correlation_events=corr_slice,
                entities=entities,
                cues=cues_with_time,
                raw_tracks=raw_slice,
                limit=500,
            )
            task_grid = build_task_rows(
                tasks=tasks,
                kill_chains=kill_chains,
                platforms=platforms,
                entities=entities,
                cues=list(self._cues),
                entity_meta=self._entity_meta,
                hvt_by_id=self._hvt_by_id,
                sim_minutes=self._sim_minutes,
            )
            mission = build_mission_thread(
                sim_minutes=self._sim_minutes,
                narrative=self._narrative,
                timeline=self._scenario.get("timeline", []),
                fired_offsets=self._fired_events,
                kill_chains=kill_chains,
            )
            registry = build_entity_registry(
                entities=entities,
                fkcm_targets=fkcm,
                entity_meta=self._entity_meta,
                sim_minutes=self._sim_minutes,
            )
            feeds = build_feed_status(
                active_feeds=set(self._active_feeds),
                feed_counts=dict(self._feed_tick_counts),
                scenario_feeds=self._scenario.get("sensorFeeds", []),
            )
            attention = build_attention_queue(
                fkcm_targets=fkcm,
                task_rows=task_grid,
                sim_minutes=self._sim_minutes,
                entity_meta=self._entity_meta,
            )
            bda = build_bda_items(fkcm_targets=fkcm, task_rows=task_grid)
            plat_links = link_entities_to_platforms(
                self._entities,
                self._platforms,
                position_gate_nm=float(self._corr.get("platformLinkGateNm", 5.0)),
                track_by_id=self._raw_tracks_by_id,
            )
            plat_context = build_platform_context(plat_links, self._platforms)
            for ent in entities:
                ent["platform_id"] = plat_links.get(ent["entity_id"], "")
            return EngineSnapshot(
                sim_minutes=round(self._sim_minutes, 1),
                narrative=self._narrative,
                entities=entities,
                cues=list(self._cues),
                correlation_events=corr_slice[-80:],
                platforms=platforms,
                tasks=tasks,
                kill_chains=kill_chains,
                fkcm_targets=fkcm,
                track_history={k: list(v) for k, v in self._track_history.items()},
                threat_picture=dict(self._threat_picture_cache) if self._threat_picture_cache else dict(self._threat_counts()),
                fusion_rows=fusion,
                task_rows=task_grid,
                raw_tracks=raw_slice[-100:],
                mission_thread=mission,
                entity_registry=registry,
                feed_status=feeds,
                attention_queue=attention,
                bda_items=bda,
                platform_context=plat_context,
            )

    def _platform_dict(self, p: PlatformStatusReport) -> dict[str, Any]:
        d = {
            "platform_id": p.platform_id,
            "callsign": p.callsign,
            "platform_type": p.platform_type,
            "latitude": p.latitude,
            "longitude": p.longitude,
            "fuel_percent": p.fuel_percent,
            "weapons_remaining": p.weapons_remaining,
            "active_task_count": p.active_task_count,
            "readiness": p.readiness,
            "operational_role": p.operational_role,
            "route_name": p.route_name,
            "active_task_id": p.active_task_id,
            "subsystems": dict(p.subsystems),
            "mission_plan_id": p.mission_plan_id,
            "altitude_feet": p.altitude_feet,
            "kill_chain_phase": "",
            "task_role": "",
        }
        tid = p.active_task_id
        if not tid:
            for t in self._tasks.values():
                if t.get("assigned_platform_id") == p.platform_id and t.get("lifecycle_state") not in (
                    "EXECUTED",
                    "ABORTED",
                ):
                    tid = t.get("task_id", "")
                    break
        if tid:
            task = self._tasks.get(tid, {})
            d["active_task_id"] = tid
            d["task_role"] = task.get("role", "")
            eid = task.get("target_entity_id", "")
            kc = self._kill_chains.get(eid)
            if kc:
                d["kill_chain_phase"] = kc.phase
        return d

    def _threat_counts(self) -> dict[str, Any]:
        air = sum(1 for e in self._entities.values() if e.affiliation == "OPFOR" and e.domain == "AIR")
        surf = sum(1 for e in self._entities.values() if e.affiliation == "OPFOR" and e.domain == "SURFACE")
        ground = sum(1 for e in self._entities.values() if e.affiliation == "OPFOR" and e.domain == "GROUND")
        return {
            "air_threats": air,
            "surface_threats": surf,
            "ground_threats": ground,
            "active_cues": len(self._cues),
            "narrative": self._narrative,
            "entity_count": len(self._entities),
            "raw_track_buffer": len(self._raw_track_log),
            "bulk_air_catalog": len(self._bulk.get("air", [])),
            "bulk_ais_catalog": len(self._bulk.get("ais", [])),
            "bulk_mti_catalog": len(self._bulk.get("mti", [])),
            "priority_targets": len(self._hvt_by_id),
            "active_tasks": sum(
                1
                for t in self._tasks.values()
                if normalize_lifecycle(t) in ("NEW", "QUEUED", "ANALYZING", "ASSIGNMENT", "ACCEPTED")
            ),
        }

    def _init_bulk_positions(self) -> None:
        for item in self._bulk.get("air", []):
            pid = item["platform_id"]
            self._tick_positions[pid] = {
                "lat": float(item["lat"]),
                "lon": float(item["lon"]),
                "alt": float(item["alt"]),
            }
        for item in self._bulk.get("ais", []):
            cid = item["contact_id"]
            self._tick_positions[cid] = {"lat": float(item["lat"]), "lon": float(item["lon"]), "alt": 0.0}
        for item in self._bulk.get("mti", []):
            eid = item["entity_id"]
            self._tick_positions[eid] = {"lat": float(item["lat"]), "lon": float(item["lon"]), "alt": 0.0}
        for h in self._bulk.get("hvts", []):
            if h.get("killChain", {}).get("driver"):
                eid = h["entityId"]
                if eid not in self._kill_chains:
                    self._kill_chains[eid] = KillChainState(
                        target_entity_id=eid,
                        target_name=h.get("name", eid),
                        phase="Find",
                        notes="Bulk priority target — awaiting custody",
                    )
                    self._entity_meta.setdefault(eid, {})["last_updated_sim"] = 0.0

    def tick(self, sim_delta_minutes: float = 1.0) -> None:
        if self._external_processing or self._paused:
            return
        self._advance_sim(sim_delta_minutes)

    def _advance_motion(self, dt_min: float) -> None:
        for hvt in self._scenario.get("highValueTargets", []):
            eid = hvt["entityId"]
            if eid not in self._tick_positions:
                continue
            mov = hvt.get("movement", {})
            if mov.get("pattern") == "road_march":
                spd = mov.get("speedKph", 20) / 60.0 * dt_min / 111.0
                hdg = math.radians(mov.get("headingDeg", 180))
                self._tick_positions[eid]["lat"] += spd * math.cos(hdg)
                self._tick_positions[eid]["lon"] += spd * math.sin(hdg) / math.cos(
                    math.radians(self._tick_positions[eid]["lat"])
                )
            elif mov.get("pattern") == "relocate_periodic":
                self._tick_positions[eid]["lon"] += 0.002 * math.sin(self._sim_minutes / 10.0)

        from uci_common.platform_routes import advance_coalition_platform

        for p in self._scenario.get("coalitionPlatforms", []):
            pid = p["platformId"]
            if pid in self._tick_positions:
                advance_coalition_platform(p, self._tick_positions[pid], self._sim_minutes, dt_min)

        for nid, pos in list(self._tick_positions.items()):
            if nid.startswith("IRQ-"):
                phase = self._sim_minutes / 5.0 + (hash(nid) % 7)
                pos["lon"] += 0.001 * math.sin(phase)
                if "-AIR-" in nid or "-AIS-" in nid:
                    pos["lat"] += 0.0006 * math.cos(phase * 0.7)

    def _process_timeline(self) -> None:
        for ev in self._scenario.get("timeline", []):
            t = int(ev.get("simOffsetMinutes", 0))
            if t in self._fired_events or self._sim_minutes < t:
                continue
            self._fired_events.add(t)
            self._narrative = ev.get("narrative", self._narrative)
            etype = ev.get("event", "")
            if etype == "INJECT_RAW_TRACKS":
                self._active_feeds.add(ev.get("feedId", ""))
            elif etype == "INJECT_SIGNAL_REPORT":
                self._inject_signal(ev.get("cueId", ""))
            elif etype == "HVT_PHASE":
                self._set_kill_phase(ev.get("entityId", ""), ev.get("phase", "Find"))
            elif etype == "TASK_REQUEST":
                self._allocate_task(ev.get("entityId", ""), ev.get("role", "STRIKE"), int(ev.get("priority", 2)))
            elif etype == "POPUP_THREAT":
                self._spawn_popup_threat(ev)
            elif etype == "SCUD_LAUNCH":
                eid = ev.get("entityId", "HVT-SCUD-01")
                self._set_kill_phase(eid, "Find")
                promote_tst(
                    self._entity_meta,
                    eid,
                    sim_minutes=self._sim_minutes,
                    trigger="SCUD_LAUNCH",
                    hvt=self._hvt_by_id.get(eid),
                )
                self._narrative = ev.get("narrative", self._narrative)
            elif etype == "TST_ALERT":
                eid = ev.get("entityId", "")
                if eid:
                    promote_tst(
                        self._entity_meta,
                        eid,
                        sim_minutes=self._sim_minutes,
                        trigger="TST_ALERT",
                        window_minutes=float(ev.get("windowMinutes", 12)),
                        hvt=self._hvt_by_id.get(eid),
                    )


    def _spawn_popup_threat(self, ev: dict[str, Any]) -> None:
        """Fog-of-war pop-up: new threat appears without prior custody."""
        eid = ev.get("entityId", f"POPUP-{uuid4().hex[:6].upper()}")
        pos = ev.get("position") or {"lat": 29.2, "lon": 47.6}
        self._tick_positions[eid] = {
            "lat": float(pos["lat"]),
            "lon": float(pos["lon"]),
            "alt": 0.0,
        }
        ttype = ev.get("threatType", "UNKNOWN")
        ent = CorrelatedEntity(
            entity_id=eid,
            latitude=float(pos["lat"]),
            longitude=float(pos["lon"]),
            domain="GROUND",
            affiliation="OPFOR",
            platform_type=ttype,
            confidence=0.42,
            contributor_track_ids=[f"POPUP-{eid}"],
        )
        self._entities[eid] = ent
        self._entity_meta[eid] = {
            **self._entity_meta.get(eid, {}),
            "last_updated_sim": self._sim_minutes,
            "popup": True,
            "target_type": ttype,
            "preferred_roles": ["STRIKE", "ISR"],
        }
        promote_tst(
            self._entity_meta,
            eid,
            sim_minutes=self._sim_minutes,
            trigger="POPUP_THREAT",
            window_minutes=10.0,
        )
        self._kill_chains[eid] = KillChainState(
            target_entity_id=eid,
            target_name=ev.get("narrative", eid)[:48],
            phase="Find",
            notes="Pop-up threat — establish custody",
        )
        self._hvt_by_id[eid] = {
            "entityId": eid,
            "name": ev.get("narrative", "Pop-up threat"),
            "type": ttype,
            "priority": int(ev.get("priority", 2)),
            "affiliation": "OPFOR",
            "initialPosition": pos,
            "killChain": {"driver": True, "preferredRoles": ["STRIKE", "ISR"]},
        }
        self._emit_correlated(ent)
        tr = RawTrackUpdate(
            track_id=f"MTI-{eid}",
            source_feed="MTI",
            domain="GROUND",
            latitude=float(pos["lat"]),
            longitude=float(pos["lon"]),
            platform_type=ttype,
            affiliation="OPFOR",
            track_quality=0.55,
        )
        self._publish_raw(tr)
        self._narrative = ev.get("narrative", self._narrative)

    def _inject_signal(self, cue_id: str) -> None:
        for cue in self._scenario.get("satelliteCues", []):
            if cue["cueId"] != cue_id:
                continue
            geo = cue["geo"]
            sig = SignalReport(
                report_id=cue["cueId"],
                source_feed=cue["sourceFeed"],
                report_type=cue["reportType"],
                target_entity_id=cue.get("targetEntityId", ""),
                latitude=float(geo["lat"]),
                longitude=float(geo["lon"]),
                semi_major_nm=float(geo.get("semiMajorNm", 1)),
                semi_minor_nm=float(geo.get("semiMinorNm", 0.5)),
                orientation_deg=float(geo.get("orientationDeg", 0)),
                confidence=float(cue.get("confidence", 0.5)),
                emitter_or_target_type=cue.get("emitterOrTargetType", ""),
            )
            xml = build_signal_report_xml(sig)
            self._publish(TOPIC_SIGNAL_REPORT, xml)
            self._handle_signal(sig)
            return

    def _handle_signal(self, sig: SignalReport) -> None:
        cue = {
            "report_id": sig.report_id,
            "source_feed": sig.source_feed,
            "latitude": sig.latitude,
            "longitude": sig.longitude,
            "semi_major_nm": sig.semi_major_nm,
            "semi_minor_nm": sig.semi_minor_nm,
            "confidence": sig.confidence,
            "type": sig.emitter_or_target_type,
            "target_entity_id": sig.target_entity_id,
            "sim_minutes": self._sim_minutes,
        }
        self._cues.append(cue)
        if len(self._cues) > 25:
            self._cues.pop(0)

        assoc_nm = float(self._corr.get("signalCueAssociationNm", 3.0))
        for eid, ent in list(self._entities.items()):
            if point_in_ellipse_nm(
                ent.latitude,
                ent.longitude,
                sig.latitude,
                sig.longitude,
                max(sig.semi_major_nm, assoc_nm),
                max(sig.semi_minor_nm, assoc_nm * 0.6),
                sig.orientation_deg,
            ):
                ent.contributor_signal_ids = list(set(ent.contributor_signal_ids + [sig.report_id]))
                ent.confidence = min(0.99, ent.confidence + 0.1)
                self._entities[eid] = ent
                self._emit_correlated(ent)
                if sig.target_entity_id in self._kill_chains:
                    kc = self._kill_chains[sig.target_entity_id]
                    if kc.phase == "Find":
                        kc.phase = "Fix"
                        kc.notes = f"SAT cue {sig.report_id} corroborates position"
                        self._emit_killchain(kc)
                return

        if sig.target_entity_id and sig.target_entity_id in self._tick_positions:
            pos = self._tick_positions[sig.target_entity_id]
            ent = CorrelatedEntity(
                entity_id=sig.target_entity_id,
                latitude=pos["lat"],
                longitude=pos["lon"],
                domain="GROUND",
                affiliation="OPFOR",
                platform_type=sig.emitter_or_target_type,
                confidence=sig.confidence,
                contributor_signal_ids=[sig.report_id],
            )
            self._entities[ent.entity_id] = ent
            self._emit_correlated(ent)
            self._log_correlation("CUE_SPAWN", sig.report_id, ent.entity_id, 1.0 - sig.confidence, sig.source_feed)

    def _publish_active_sensor_tracks(self) -> None:
        if "LINK16-TACTICAL" in self._active_feeds:
            for pid in ["IRQ-MIG29-01", "IRQ-MIG23-01", "COAL-F15C-01"]:
                self._emit_link16(pid)
            self._emit_bulk_air("LINK16")
        if "AWACS-MAGIC" in self._active_feeds:
            for pid in ["IRQ-MIG29-01", "COAL-F15C-02"]:
                self._emit_awacs(pid)
            self._emit_bulk_air("AWACS")
        if "AIS-NAG" in self._active_feeds:
            for n in self._scenario.get("navalContacts", []):
                self._emit_ais(n)
            for contact in self._bulk.get("ais", []):
                self._emit_ais_bulk(contact)
        if "MTI-KUWAIT" in self._active_feeds or self._sim_minutes >= 10:
            for eid in ["HVT-SCUD-01", "HVT-ARMOR-01"]:
                self._emit_mti(eid)
            for item in self._bulk.get("mti", []):
                self._emit_mti(item["entity_id"])

    def _emit_link16(self, platform_id: str) -> None:
        pos = self._tick_positions.get(platform_id, {"lat": 29.5, "lon": 47.5, "alt": 20000})
        threat = platform_id.startswith("IRQ-")
        ptype = "MiG-29" if "MIG29" in platform_id else "F-15C" if "F15" in platform_id else "FIGHTER"
        tr = RawTrackUpdate(
            track_id=f"L16-TN-{platform_id[-2:]}",
            source_feed="LINK16",
            domain="AIR",
            latitude=pos["lat"],
            longitude=pos["lon"],
            altitude_feet=pos["alt"],
            heading_deg=90,
            ground_speed_kts=420 if threat else 380,
            platform_type=ptype,
            iff_mode="HOSTILE" if threat else "FRIEND",
            affiliation="OPFOR" if threat else "COALITION",
            callsign=platform_id,
            track_quality=0.92,
        )
        self._publish_raw(tr)

    def _emit_awacs(self, platform_id: str) -> None:
        pos = self._tick_positions.get(platform_id, {"lat": 29.5, "lon": 47.5, "alt": 20000})
        threat = platform_id.startswith("IRQ-")
        tr = RawTrackUpdate(
            track_id=f"BW-{platform_id}",
            source_feed="AWACS",
            domain="AIR",
            latitude=pos["lat"] + 0.01,
            longitude=pos["lon"] - 0.01,
            altitude_feet=pos["alt"],
            heading_deg=85,
            ground_speed_kts=400,
            platform_type="MiG-29" if threat else "F-15C",
            iff_mode="UNKNOWN",
            affiliation="OPFOR" if threat else "COALITION",
            callsign=f"AWACS-{platform_id}",
            track_quality=0.85,
        )
        self._publish_raw(tr)

    def _emit_ais(self, contact: dict[str, Any]) -> None:
        cid = contact["contactId"]
        pos = self._tick_positions.get(cid, contact["initialPosition"])
        tr = RawTrackUpdate(
            track_id=f"AIS-{contact.get('mmsiSim', cid)}",
            source_feed="AIS",
            domain="SURFACE",
            latitude=float(pos["lat"]),
            longitude=float(pos["lon"]),
            platform_type=contact.get("type", "SHIP"),
            affiliation=contact.get("affiliation", "OPFOR"),
            mmsi=contact.get("mmsiSim", ""),
            callsign=contact.get("name", cid),
            ground_speed_kts=float(contact.get("movement", {}).get("speedKnots", 12)),
            track_quality=0.88,
        )
        self._publish_raw(tr)

    def _emit_bulk_air(self, feed: str) -> None:
        catalog = self._bulk.get("air", [])
        if not catalog:
            return
        batch = 60
        start = self._air_tick_cursor % max(1, len(catalog))
        self._air_tick_cursor = (start + batch) % max(1, len(catalog))
        chunk = catalog[start : start + batch]
        if len(chunk) < batch:
            chunk = chunk + catalog[: batch - len(chunk)]
        for item in chunk:
            pid = item["platform_id"]
            pos = self._tick_positions.get(pid, item)
            threat = item["affiliation"] == "OPFOR"
            if feed == "LINK16":
                tr = RawTrackUpdate(
                    track_id=f"L16-{pid}",
                    source_feed="LINK16",
                    domain="AIR",
                    latitude=float(pos["lat"]),
                    longitude=float(pos["lon"]),
                    altitude_feet=float(pos.get("alt", item["alt"])),
                    heading_deg=float(item.get("heading_deg", 90)),
                    ground_speed_kts=float(item.get("speed_kts", 400)),
                    platform_type=item["platform_type"],
                    iff_mode="HOSTILE" if threat else "FRIEND",
                    affiliation=item["affiliation"],
                    callsign=pid,
                    track_quality=0.88,
                )
            else:
                tr = RawTrackUpdate(
                    track_id=f"BW-{pid}",
                    source_feed="AWACS",
                    domain="AIR",
                    latitude=float(pos["lat"]) + 0.008,
                    longitude=float(pos["lon"]) - 0.008,
                    altitude_feet=float(pos.get("alt", item["alt"])),
                    heading_deg=float(item.get("heading_deg", 85)),
                    ground_speed_kts=float(item.get("speed_kts", 380)),
                    platform_type=item["platform_type"],
                    iff_mode="UNKNOWN",
                    affiliation=item["affiliation"],
                    callsign=f"AWACS-{pid}",
                    track_quality=0.82,
                )
            self._publish_raw(tr)

    def _emit_ais_bulk(self, contact: dict[str, Any]) -> None:
        cid = contact["contact_id"]
        pos = self._tick_positions.get(cid, contact)
        tr = RawTrackUpdate(
            track_id=f"AIS-{contact.get('mmsi', cid)}",
            source_feed="AIS",
            domain="SURFACE",
            latitude=float(pos["lat"]),
            longitude=float(pos["lon"]),
            platform_type=contact.get("type", "SHIP"),
            affiliation=contact.get("affiliation", "OPFOR"),
            mmsi=contact.get("mmsi", ""),
            callsign=contact.get("name", cid),
            ground_speed_kts=float(contact.get("speed_kts", 12)),
            track_quality=0.86,
        )
        self._publish_raw(tr)

    def _emit_mti(self, entity_id: str) -> None:
        pos = self._tick_positions.get(entity_id)
        if not pos:
            return
        domain = "GROUND"
        tr = RawTrackUpdate(
            track_id=f"MTI-{entity_id}",
            source_feed="MTI",
            domain=domain,
            latitude=pos["lat"],
            longitude=pos["lon"],
            platform_type=self._hvt_by_id.get(entity_id, {}).get("type", "UNKNOWN"),
            affiliation="OPFOR",
            track_quality=0.75,
        )
        self._publish_raw(tr)

    def _feed_count_key(self, source_feed: str) -> str:
        fk = (source_feed or "OTHER").upper()
        if "LINK16" in fk:
            return "LINK16"
        if "AWACS" in fk:
            return "AWACS"
        if "AIS" in fk:
            return "AIS"
        if "MTI" in fk:
            return "MTI"
        if "SAT" in fk:
            return "SAT"
        return fk

    def _bump_feed_count(self, source_feed: str) -> None:
        key = self._feed_count_key(source_feed)
        self._feed_tick_counts[key] = self._feed_tick_counts.get(key, 0) + 1

    def _resolve_entity_id_for_track(self, track_id: str) -> str:
        eid = self._track_to_entity.get(track_id, "")
        if eid:
            return eid
        for ent in self._entities.values():
            if track_id in ent.contributor_track_ids:
                self._track_to_entity[track_id] = ent.entity_id
                return ent.entity_id
        return ""

    def ingest_raw_track_bus_display(self, tr: RawTrackUpdate) -> None:
        """Microservices mode: record raw tracks for Fusion Tracks/Sources (no in-engine correlate)."""
        with self._lock:
            self._raw_tracks_by_id[tr.track_id] = tr
            entry = {
                "track_id": tr.track_id,
                "source_feed": tr.source_feed,
                "domain": tr.domain,
                "latitude": tr.latitude,
                "longitude": tr.longitude,
                "altitude_feet": tr.altitude_feet,
                "platform_type": tr.platform_type,
                "affiliation": tr.affiliation,
                "track_quality": tr.track_quality,
                "sim_minutes": self._sim_minutes,
                "entity_id": self._resolve_entity_id_for_track(tr.track_id),
            }
            self._raw_track_log.append(entry)
            if len(self._raw_track_log) > 800:
                self._raw_track_log.pop(0)
            self._bump_feed_count(tr.source_feed)

    def ingest_signal_report_bus_display(self, sig: SignalReport) -> None:
        """Microservices mode: SAT/SIGINT cues for Fusion Sources (correlator owns fusion logic)."""
        with self._lock:
            cue = {
                "report_id": sig.report_id,
                "source_feed": sig.source_feed,
                "latitude": sig.latitude,
                "longitude": sig.longitude,
                "semi_major_nm": sig.semi_major_nm,
                "semi_minor_nm": sig.semi_minor_nm,
                "confidence": sig.confidence,
                "type": sig.emitter_or_target_type,
                "target_entity_id": sig.target_entity_id,
                "sim_minutes": self._sim_minutes,
            }
            self._cues.append(cue)
            if len(self._cues) > 25:
                self._cues.pop(0)
            self._bump_feed_count(sig.source_feed)

    def _publish_raw(self, tr: RawTrackUpdate) -> None:
        xml = build_raw_track_xml(tr)
        self._publish(TOPIC_RAW_TRACK, xml)
        if self._external_processing:
            self.ingest_raw_track_bus_display(tr)
        else:
            with self._lock:
                self._raw_tracks_by_id[tr.track_id] = tr
                entry = {
                    "track_id": tr.track_id,
                    "source_feed": tr.source_feed,
                    "domain": tr.domain,
                    "latitude": tr.latitude,
                    "longitude": tr.longitude,
                    "altitude_feet": tr.altitude_feet,
                    "platform_type": tr.platform_type,
                    "affiliation": tr.affiliation,
                    "track_quality": tr.track_quality,
                    "sim_minutes": self._sim_minutes,
                    "entity_id": self._track_to_entity.get(tr.track_id, ""),
                }
                self._raw_track_log.append(entry)
                if len(self._raw_track_log) > 800:
                    self._raw_track_log.pop(0)
                self._bump_feed_count(tr.source_feed)
            self.ingest_raw_track(tr)

    def ingest_raw_track(self, tr: RawTrackUpdate) -> None:
        gate = float(self._corr.get("positionGateNm", 5.0))
        if tr.domain == "SURFACE":
            gate = float(self._corr.get("surfaceGateNm", 2.0))
        merge_threshold = float(self._corr.get("mergeThreshold", 8.0))
        spawn_threshold = float(self._corr.get("spawnThreshold", 12.0))

        best_id = None
        best_score = spawn_threshold
        for eid, ent in self._entities.items():
            if ent.domain != tr.domain and tr.domain != "GROUND":
                continue
            d = haversine_nm(tr.latitude, tr.longitude, ent.latitude, ent.longitude)
            score = d
            if tr.affiliation == ent.affiliation == "OPFOR":
                score *= 0.8
            if tr.source_feed == "LINK16" and tr.iff_mode == "HOSTILE":
                score *= 0.7
            if tr.track_id in ent.contributor_track_ids:
                score = 0.0
            if d <= gate and score < best_score:
                best_score = score
                best_id = eid

        if best_id and best_score < merge_threshold:
            ent = self._entities[best_id]
            ent.latitude = (ent.latitude + tr.latitude) / 2
            ent.longitude = (ent.longitude + tr.longitude) / 2
            if tr.track_id not in ent.contributor_track_ids:
                ent.contributor_track_ids.append(tr.track_id)
            ent.confidence = min(0.99, ent.confidence + 0.05)
            if tr.platform_type:
                ent.platform_type = tr.platform_type
            self._entities[best_id] = ent
            self._track_to_entity[tr.track_id] = best_id
            self._emit_correlated(ent)
            self._log_correlation("MERGE", tr.track_id, best_id, best_score, tr.source_feed)
            self._emit_entity_for_map(ent, tr)
            self._classify_entity(ent)
        else:
            eid = self._track_to_entity.get(tr.track_id) or f"ENT-{tr.track_id}"
            if eid in self._entities:
                return
            ent = CorrelatedEntity(
                entity_id=eid,
                latitude=tr.latitude,
                longitude=tr.longitude,
                domain=tr.domain,
                affiliation=tr.affiliation,
                platform_type=tr.platform_type or tr.callsign,
                confidence=tr.track_quality,
                contributor_track_ids=[tr.track_id],
            )
            self._entities[eid] = ent
            self._track_to_entity[tr.track_id] = eid
            self._emit_correlated(ent)
            self._log_correlation("SPAWN", tr.track_id, eid, best_score, tr.source_feed)
            self._emit_entity_for_map(ent, tr)
            self._classify_entity(ent)

    def _touch_entity(self, entity_id: str, *, bda_status: str | None = None) -> None:
        meta = self._entity_meta.setdefault(entity_id, {})
        meta["last_updated_sim"] = self._sim_minutes
        if bda_status is not None:
            meta["bda_status"] = bda_status
        pos = self._tick_positions.get(entity_id)
        if pos:
            meta["lat"] = pos["lat"]
            meta["lon"] = pos["lon"]
            meta["alt"] = pos.get("alt", 0)
            hist = self._track_history.setdefault(entity_id, [])
            pt = [float(pos["lat"]), float(pos["lon"])]
            if not hist or hist[-1] != pt:
                hist.append(pt)
                if len(hist) > 30:
                    hist.pop(0)

    def _emit_correlated(self, ent: CorrelatedEntity) -> None:
        self._touch_entity(ent.entity_id)
        xml = build_correlated_entity_xml(ent)
        self._publish(TOPIC_CORRELATED, xml)

    def _log_correlation(self, event_type: str, track_id: str, entity_id: str, score: float, feed: str) -> None:
        ev = CorrelationEvent(event_type=event_type, track_id=track_id, entity_id=entity_id, score=score, source_feed=feed)
        xml = build_correlation_event_xml(ev)
        self._publish(TOPIC_CORRELATION_EVENT, xml)
        entry = {
            "event_type": event_type,
            "track_id": track_id,
            "entity_id": entity_id,
            "score": round(score, 2),
            "source_feed": feed,
            "sim_minutes": self._sim_minutes,
        }
        self._correlation_log.append(entry)
        if len(self._correlation_log) > 80:
            self._correlation_log.pop(0)

    def _emit_entity_for_map(self, ent: CorrelatedEntity, tr: RawTrackUpdate) -> None:
        """Publish UCI TrackReport-shaped entity for map display (legacy topic)."""
        track = TrackReport(
            message_id="",
            track_id=ent.entity_id,
            callsign=tr.callsign or ent.platform_type,
            icao_address=ent.entity_id[:6],
            latitude=ent.latitude,
            longitude=ent.longitude,
            altitude_feet=tr.altitude_feet or 0,
            ground_speed_kts=tr.ground_speed_kts or 0,
            heading_deg=tr.heading_deg or 0,
            aircraft_type=ent.platform_type,
            category="Threat" if ent.affiliation == "OPFOR" else "Coalition",
        )
        self._publish(TOPIC_ENTITY, build_track_report_xml(track))

    def _classify_entity(self, ent: CorrelatedEntity) -> None:
        if ent.affiliation == "COALITION":
            primary, threat, tags = "Coalition-Asset", "Low", ["Friendly", ent.domain]
        elif ent.domain == "SURFACE":
            primary, threat, tags = "Surface-Threat", "High", ["OPFOR", "Naval", "AIS"]
        elif ent.domain == "GROUND":
            primary, threat, tags = "Ground-Threat", "High", ["OPFOR", "MTI", ent.platform_type]
        else:
            primary, threat, tags = "Air-Threat", "High", ["OPFOR", "Bandit"]
        cat = CategorizedEntity(
            message_id="",
            reference_message_id=ent.entity_id,
            original_track_id=ent.entity_id,
            primary_category=primary,
            sub_category=ent.platform_type,
            threat_level=threat,
            confidence=ent.confidence,
            tags=tags,
            sort_criteria="GulfWar threat picture",
        )
        self._publish(TOPIC_ENTITY_NOTIFICATION, build_categorized_entity_xml(cat))

    def _publish_platform_status(self) -> None:
        from uci_common.gulfwar_sim.feeds import platform_status as build_plat_meta
        from uci_common.platform_comm_state import get_platform_comm_state

        comm_state = get_platform_comm_state()
        for p in self._scenario.get("coalitionPlatforms", []):
            pid = p["platformId"]
            active_task_id = ""
            active = 0
            for t in self._tasks.values():
                if t.get("assigned_platform_id") == pid and t.get("status") not in ("COMPLETE",):
                    active += 1
                    if not active_task_id and t.get("lifecycle_state") not in ("EXECUTED", "ABORTED"):
                        active_task_id = t.get("task_id", "")
            meta = build_plat_meta(
                p,
                self._tick_positions,
                self._sim_minutes,
                active,
                active_task_id=active_task_id,
                comm_subsystems=comm_state.platform_subsystems(pid),
            )
            ps = PlatformStatusReport(**meta)
            self._platforms[pid] = ps
            self._publish(TOPIC_PLATFORM_STATUS, build_platform_status_xml(ps))


    def request_task(self, target_entity_id: str, role: str, priority: int = 2) -> str:
        """Public API: CAOC / operator task request (also used by advisor Accept)."""
        before = set(self._tasks.keys())
        self._allocate_task(target_entity_id, role, priority)
        new_ids = [t for t in self._tasks if t not in before]
        return new_ids[0] if new_ids else ""

    def _allocate_task(self, target_entity_id: str, role: str, priority: int) -> None:
        hvt = self._hvt_by_id.get(target_entity_id)
        meta = self._entity_meta.get(target_entity_id, {})
        role = resolve_role_for_target(requested_role=role, hvt=hvt, entity_meta=meta)
        task_id = f"TSK-{uuid4().hex[:8].upper()}"
        target_name = hvt.get("name", target_entity_id) if hvt else target_entity_id
        self._tasks[task_id] = enrich_task_tst_fields(
            {
            "task_id": task_id,
            "target_entity_id": target_entity_id,
            "target_name": target_name,
            "assigned_platform_id": "",
            "role": role,
            "priority": priority,
            "status": "NEW",
            "lifecycle_state": "NEW",
            "lifecycle_history": [{"state": "NEW", "sim_minutes": self._sim_minutes, "note": "CAOC task request"}],
            "assigned_at_sim": self._sim_minutes,
            "cost_nm": 0,
            "notes": "Analyzing asset availability",
        },
            entity_meta=meta,
            sim_minutes=self._sim_minutes,
            hvt=hvt,
        )
        threading.Timer(0.4, lambda: self._finish_allocate_task(task_id, target_entity_id, role, priority)).start()

    def _finish_allocate_task(self, task_id: str, target_entity_id: str, role: str, priority: int) -> None:
        with self._lock:
            pending = self._tasks.get(task_id)
            if not pending or pending.get("lifecycle_state") not in ("NEW", "ANALYZING"):
                return
            pending["lifecycle_state"] = "ANALYZING"
            pending["status"] = "ANALYZING"
            pending["lifecycle_history"] = list(pending.get("lifecycle_history", [])) + [
                {"state": "ANALYZING", "sim_minutes": self._sim_minutes, "note": "Matching platform capability"}
            ]

        ent_dict = None
        if target_entity_id in self._entities:
            e = self._entities[target_entity_id]
            ent_dict = {
                "entity_id": e.entity_id,
                "latitude": e.latitude,
                "longitude": e.longitude,
                "confidence": e.confidence,
                "affiliation": e.affiliation,
            }
        kc_dict = {}
        if target_entity_id in self._kill_chains:
            kc = self._kill_chains[target_entity_id]
            kc_dict = {
                "target_entity_id": kc.target_entity_id,
                "phase": kc.phase,
                "active_task_id": kc.active_task_id,
            }
        with self._lock:
            pending = self._tasks.get(task_id)
        if pending:
            reasons, actionable = assess_task_readiness(
                task=pending,
                target_entity_id=target_entity_id,
                role=role,
                entity=ent_dict,
                cues=list(self._cues),
                entity_meta=self._entity_meta.get(target_entity_id, {}),
                kill_chain=kc_dict,
            )
            if not actionable:
                with self._lock:
                    t = self._tasks.get(task_id)
                    if t:
                        t["lifecycle_state"] = "QUEUED"
                        t["status"] = "QUEUED"
                        t["blocking_reasons"] = reasons
                        t["is_actionable"] = False
                        t["notes"] = "Queued: " + ", ".join(reasons)
                        t["lifecycle_history"] = list(t.get("lifecycle_history", [])) + [
                            {
                                "state": "QUEUED",
                                "sim_minutes": self._sim_minutes,
                                "note": t["notes"],
                            }
                        ]
                return

        hvt = self._hvt_by_id.get(target_entity_id)
        pos = self._tick_positions.get(target_entity_id, {"lat": 29.5, "lon": 47.5})
        target_type = str(self._entity_meta.get(target_entity_id, {}).get("target_type") or (hvt.get("type") if hvt else ""))
        best_pid, best_cost, _, _reject = select_best_platform(
            scenario=self._scenario,
            platforms=self._platforms,
            target_position=pos,
            role=role,
            target_type=target_type,
            entity_meta=self._entity_meta.get(target_entity_id),
            sim_minutes=self._sim_minutes,
            task_defaults=self._task_defaults,
            comm_mapping=self._comm_mapping,
        )

        if not best_pid:
            with self._lock:
                t = self._tasks.get(task_id)
                if t:
                    t["lifecycle_state"] = "ABORTED"
                    t["status"] = "ABORTED"
                    t["notes"] = "No suitable platform in range"
            return

        with self._lock:
            t = self._tasks[task_id]
            t["assigned_platform_id"] = best_pid
            t["status"] = "ASSIGNED"
            t["lifecycle_state"] = "ASSIGNMENT"
            t["cost_nm"] = round(best_cost, 1)
            t["notes"] = f"Allocated {role} → {best_pid}"
            t["is_actionable"] = True
            t["blocking_reasons"] = []
            t["lifecycle_history"] = list(t.get("lifecycle_history", [])) + [
                {"state": "ASSIGNMENT", "sim_minutes": self._sim_minutes, "note": f"Assigned to {best_pid}"}
            ]

        task = TaskAllocation(
            task_id=task_id,
            target_entity_id=target_entity_id,
            assigned_platform_id=best_pid,
            role=role,
            priority=priority,
        )
        self._touch_entity(target_entity_id)
        self._publish(TOPIC_TASK, build_task_xml(task))
        ts = TaskStatusMsg(task_id=task_id, status="ASSIGNED", reason=f"Allocated at T+{self._sim_minutes:.0f}")
        self._publish(TOPIC_TASK_STATUS, build_task_status_xml(ts))

        if target_entity_id in self._kill_chains:
            kc = self._kill_chains[target_entity_id]
            kc.phase = "Target"
            kc.active_task_id = task_id
            kc.notes = f"Task {role} → {best_pid}"
            self._emit_killchain(kc)

        threading.Timer(8.0, lambda: self._advance_task(task_id)).start()

    def _advance_task(self, task_id: str) -> None:
        with self._lock:
            t = self._tasks.get(task_id)
            if not t or t.get("lifecycle_state") == "EXECUTED":
                return
            t["status"] = "IN_PROGRESS"
            t["lifecycle_state"] = "ACCEPTED"
            t["lifecycle_history"] = list(t.get("lifecycle_history", [])) + [
                {"state": "ACCEPTED", "sim_minutes": self._sim_minutes, "note": "Wingman ack — package commits"}
            ]
            self._publish(
                TOPIC_TASK_STATUS,
                build_task_status_xml(TaskStatusMsg(task_id=task_id, status="IN_PROGRESS", reason="Wingman ack")),
            )
            eid = t["target_entity_id"]
            if eid in self._kill_chains:
                kc = self._kill_chains[eid]
                kc.phase = "Engage"
                kc.notes = "Strike package commits"
                self._emit_killchain(kc)

        threading.Timer(10.0, lambda: self._complete_task(task_id)).start()

    def _complete_task(self, task_id: str) -> None:
        with self._lock:
            t = self._tasks.get(task_id)
            if not t:
                return
            t["status"] = "COMPLETE"
            t["lifecycle_state"] = "EXECUTED"
            t["lifecycle_history"] = list(t.get("lifecycle_history", [])) + [
                {"state": "EXECUTED", "sim_minutes": self._sim_minutes, "note": "BDA complete"}
            ]
            self._publish(
                TOPIC_TASK_STATUS,
                build_task_status_xml(TaskStatusMsg(task_id=task_id, status="COMPLETE", reason="BDA: objective destroyed (sim)")),
            )
            eid = t["target_entity_id"]
            if eid in self._kill_chains:
                kc = self._kill_chains[eid]
                kc.phase = "Assess"
                kc.notes = "BDA complete — restrike not required"
                self._emit_killchain(kc)
                t["bda_result"] = "Destroyed"
                self._touch_entity(eid, bda_status="Destroyed")

    def _set_kill_phase(self, entity_id: str, phase: str) -> None:
        if entity_id not in self._kill_chains:
            return
        kc = self._kill_chains[entity_id]
        kc.phase = phase
        self._touch_entity(entity_id)
        self._emit_killchain(kc)
        if phase == "Track" and entity_id in self._entities:
            ent = self._entities[entity_id]
            ent.confidence = min(0.99, ent.confidence + 0.15)
            self._emit_correlated(ent)

    def _emit_killchain(self, kc: KillChainState) -> None:
        self._touch_entity(kc.target_entity_id)
        self._publish(TOPIC_KILLCHAIN, build_killchain_xml(kc))

    def _publish_threat_picture(self) -> None:
        counts = self._threat_counts()
        tp = ThreatPictureUpdate(
            air_threats=counts["air_threats"],
            surface_threats=counts["surface_threats"],
            active_cues=counts["active_cues"],
            narrative=self._narrative,
        )
        self._publish(TOPIC_THREAT_PICTURE, build_threat_picture_xml(tp))

    def ingest_external_task(self, alloc: TaskAllocation) -> None:
        """Apply uci.task from bus (e.g. mission-advisor ISR) without re-publishing."""
        with self._lock:
            existing = self._tasks.get(alloc.task_id)
            if existing:
                if (
                    existing.get("assigned_platform_id") == alloc.assigned_platform_id
                    and existing.get("role") == alloc.role
                ):
                    return
                if alloc.assigned_platform_id:
                    existing["assigned_platform_id"] = alloc.assigned_platform_id
                    existing["status"] = "ASSIGNED"
                    existing["lifecycle_state"] = "ASSIGNMENT"
                return

            hvt = self._hvt_by_id.get(alloc.target_entity_id)
            target_name = hvt.get("name", alloc.target_entity_id) if hvt else alloc.target_entity_id
            is_advisor_isr = alloc.task_id.startswith("ADV-ISR") or alloc.role.upper() in (
                "ISR",
                "ISR_COLLECTION",
                "RECON",
            )
            self._tasks[alloc.task_id] = {
                "task_id": alloc.task_id,
                "target_entity_id": alloc.target_entity_id,
                "target_name": target_name,
                "assigned_platform_id": alloc.assigned_platform_id,
                "role": alloc.role,
                "priority": alloc.priority,
                "status": "ASSIGNED" if alloc.assigned_platform_id else "NEW",
                "lifecycle_state": "ASSIGNMENT" if alloc.assigned_platform_id else "NEW",
                "lifecycle_history": [
                    {
                        "state": "ASSIGNMENT" if alloc.assigned_platform_id else "NEW",
                        "sim_minutes": self._sim_minutes,
                        "note": "External task ingest (bus)",
                    }
                ],
                "assigned_at_sim": self._sim_minutes,
                "cost_nm": 0,
                "notes": "Mission advisor ISR" if is_advisor_isr else "External task",
                "proposed_by": "mission-advisor" if is_advisor_isr else "external",
                "is_actionable": True,
                "blocking_reasons": [],
            }
            if alloc.target_entity_id in self._kill_chains and alloc.assigned_platform_id:
                kc = self._kill_chains[alloc.target_entity_id]
                kc.phase = "Target"
                kc.active_task_id = alloc.task_id
                kc.notes = f"Task {alloc.role} → {alloc.assigned_platform_id}"
        if alloc.target_entity_id in self._kill_chains and alloc.assigned_platform_id:
            self._emit_killchain(self._kill_chains[alloc.target_entity_id])
        self._touch_entity(alloc.target_entity_id)

    def ingest_external_task_status(self, ts: TaskStatusMsg) -> None:
        """Apply uci.task.status from bus without re-publishing."""
        status_map = {
            "ASSIGNED": "ASSIGNMENT",
            "IN_PROGRESS": "ACCEPTED",
            "COMPLETE": "EXECUTED",
            "QUEUED": "QUEUED",
            "ABORTED": "ABORTED",
        }
        with self._lock:
            t = self._tasks.get(ts.task_id)
            if not t:
                return
            lc = status_map.get(ts.status.upper(), ts.status)
            if t.get("lifecycle_state") == lc and t.get("status") == ts.status:
                return
            t["status"] = ts.status
            t["lifecycle_state"] = lc
            t["lifecycle_history"] = list(t.get("lifecycle_history", [])) + [
                {"state": lc, "sim_minutes": self._sim_minutes, "note": ts.reason or ts.status}
            ]
            eid = t.get("target_entity_id")
            if ts.status.upper() == "COMPLETE" and eid and eid in self._kill_chains:
                kc = self._kill_chains[eid]
                kc.phase = "Assess"
                kc.notes = ts.reason or "BDA complete"
        if ts.status.upper() == "COMPLETE":
            eid = self._tasks.get(ts.task_id, {}).get("target_entity_id")
            if eid and eid in self._kill_chains:
                self._emit_killchain(self._kill_chains[eid])


    def ingest_correlated_entity(self, ent: CorrelatedEntity) -> None:
        with self._lock:
            self._entities[ent.entity_id] = ent
            self._tick_positions[ent.entity_id] = {"lat": ent.latitude, "lon": ent.longitude, "alt": 0}
            for tid in ent.contributor_track_ids:
                self._track_to_entity[tid] = ent.entity_id
                for entry in self._raw_track_log:
                    if entry.get("track_id") == tid:
                        entry["entity_id"] = ent.entity_id
        self._touch_entity(ent.entity_id)

    def ingest_killchain_bus(self, kc: KillChainState) -> None:
        with self._lock:
            self._kill_chains[kc.target_entity_id] = kc

    def ingest_threat_picture_bus(self, tp: ThreatPictureUpdate) -> None:
        with self._lock:
            self._threat_picture_cache = {
                "air_threats": tp.air_threats,
                "surface_threats": tp.surface_threats,
                "active_cues": tp.active_cues,
                "narrative": tp.narrative,
            }
            if tp.narrative:
                self._narrative = tp.narrative

    def ingest_platform_status_bus(self, ps: PlatformStatusReport) -> None:
        with self._lock:
            self._platforms[ps.platform_id] = ps

    def ingest_scenario_clock_bus(self, sim_minutes: float) -> None:
        with self._lock:
            if self._external_processing and sim_minutes != self._sim_minutes:
                self._feed_tick_counts = {}
            self._sim_minutes = sim_minutes

    def ingest_correlation_event_bus(self, ev: CorrelationEvent) -> None:
        with self._lock:
            entry = {
                "event_type": ev.event_type,
                "track_id": ev.track_id,
                "entity_id": ev.entity_id,
                "score": round(ev.score, 2),
                "source_feed": ev.source_feed,
                "sim_minutes": self._sim_minutes,
            }
            self._correlation_log.append(entry)
            if len(self._correlation_log) > 80:
                self._correlation_log.pop(0)

    def ingest_scenario_event_bus(self, ev: Any) -> None:
        with self._lock:
            if ev.narrative:
                self._narrative = ev.narrative
            if ev.event_type == "INJECT_RAW_TRACKS" and ev.feed_id:
                self._active_feeds.add(ev.feed_id)
            elif ev.event_type == "INJECT_SIGNAL_REPORT" and ev.feed_id:
                self._active_feeds.add(ev.feed_id)

    def wire_bus_handlers(self, bus: Any) -> None:
        """Subscribe bus topics back into engine (for multi-process mode)."""

        def handle(topic: str, xml_body: str) -> None:
            try:
                if topic == TOPIC_SCENARIO_CLOCK:
                    from uci_common.gulfwar_sim.messages import parse_scenario_clock_xml
                    self.ingest_scenario_clock_bus(parse_scenario_clock_xml(xml_body).sim_minutes)
                elif topic == TOPIC_CORRELATED:
                    self.ingest_correlated_entity(parse_correlated_entity_xml(xml_body))
                elif topic == TOPIC_KILLCHAIN:
                    self.ingest_killchain_bus(parse_killchain_xml(xml_body))
                elif topic == TOPIC_THREAT_PICTURE:
                    self.ingest_threat_picture_bus(parse_threat_picture_xml(xml_body))
                elif topic == TOPIC_PLATFORM_STATUS:
                    self.ingest_platform_status_bus(parse_platform_status_xml(xml_body))
                elif topic == TOPIC_RAW_TRACK:
                    tr = parse_raw_track_xml(xml_body)
                    self.ingest_raw_track_bus_display(tr)
                    if not self._external_processing:
                        self.ingest_raw_track(tr)
                elif topic == TOPIC_SIGNAL_REPORT:
                    sig = parse_signal_report_xml(xml_body)
                    if self._external_processing:
                        self.ingest_signal_report_bus_display(sig)
                    else:
                        self._handle_signal(sig)
                elif topic == TOPIC_TASK:
                    self.ingest_external_task(parse_task_xml(xml_body))
                elif topic == TOPIC_TASK_STATUS:
                    self.ingest_external_task_status(parse_task_status_xml(xml_body))
                elif topic == TOPIC_CORRELATION_EVENT:
                    self.ingest_correlation_event_bus(parse_correlation_event_xml(xml_body))
                elif topic == TOPIC_SCENARIO_EVENT:
                    from uci_common.gulfwar_sim.messages import parse_scenario_event_xml

                    self.ingest_scenario_event_bus(parse_scenario_event_xml(xml_body))
            except Exception:
                pass

        topics = [
            TOPIC_SCENARIO_CLOCK,
            TOPIC_CORRELATED,
            TOPIC_CORRELATION_EVENT,
            TOPIC_SCENARIO_EVENT,
            TOPIC_KILLCHAIN,
            TOPIC_THREAT_PICTURE,
            TOPIC_PLATFORM_STATUS,
            TOPIC_TASK,
            TOPIC_TASK_STATUS,
            TOPIC_RAW_TRACK,
            TOPIC_SIGNAL_REPORT,
        ]
        threading.Thread(target=lambda: bus.subscribe(topics, handle), daemon=True).start()
