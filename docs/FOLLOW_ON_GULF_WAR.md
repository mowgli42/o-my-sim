# Follow-on phases: Gulf War (1991) scenario — correlation, tasking, F2T2EA

Design for extending **o-my** beyond the ADS-B MVP into a **1990–91 Gulf War**-themed battlespace with algorithmic **track/entity correlation**, **OMS-style platform tasking**, and a **Find–Fix–Track–Target–Engage–Assess (F2T2EA)** kill chain. Builds on the existing **UCI XML + Redis pub/sub** bus (and optional **UCI-Lite** program schema when present); does not require full UCI 2.5 catalog validation in v1 of these phases.

---

## 1. Operational narrative (Desert Storm slice)

**Setting:** January–February 1991, Kuwait / southern Iraq / Saudi border area. Coalition air campaign: suppression of Iraqi IADS, SCUD hunt, tank-plinking, air superiority.

**Player-facing story for the demo:**

1. **Supplemental sensors** beyond ADS-B build the threat picture: **Link-16–style tactical air tracks**, **AIS-like naval contacts**, and **SAT IMINT/SIGINT cues** (entity/signal reports), plus E-3/MTI raw tracks.
2. A **correlation engine** fuses tracks and signal cues into **stable entities** (aircraft, ships, ground columns).
3. **OMS platforms** (F-15C, F-16C, F/A-18C, A-10, EF-111, E-3) publish **position + system status** (fuel, weapons, task load).
4. A **task allocator** assigns **strike / CAP / SEAD / recon** tasks to the nearest capable platform.
5. A **kill-chain orchestrator** drives high-value targets (SCUD TEL, SA-6 site, division HQ) through **F2T2EA** with **Task** / **TaskStatus** updates.
6. **Displays:** entity map (existing), correlation debugger, tasking board, kill-chain timeline.

---

## 2. Architecture overview

```mermaid
flowchart TB
  subgraph sensors["Sensor layer"]
    ADS[ads-b-sensor]
    L16[link16-tactical-sensor]
    AIS[ais-naval-sensor]
    SAT[sat-feed-sensor]
    MTI[mti-sensor sim]
    AWACS[awacs-tracker sim]
  end

  subgraph bus["Redis ASB stand-in"]
    T1[uci.entity / .lite]
    T2[uci.raw.track]
    SIG[uci.signal.report]
    P1[uci.platform.status]
    K1[uci.killchain.state]
    TK[uci.task / uci.task.status]
  end

  subgraph processing["Processing layer"]
    CORR[entity-correlator]
    SORT[entity-sorter]
    TASK[task-allocator]
    KC[kill-chain-service]
  end

  subgraph platforms["Platform sims"]
    PLAT[platform-status-sim]
  end

  subgraph ui["Displays"]
    MAP[entity-display]
    CORRD[correlation-display]
    TASKD[tasking-display]
    KCD[killchain-display]
  end

  ADS --> T1
  L16 --> T2
  AIS --> T2
  SAT --> SIG
  MTI --> T2
  AWACS --> T2
  T1 --> CORR
  T2 --> CORR
  SIG --> CORR
  CORR --> T1
  CORR --> SORT
  PLAT --> P1
  P1 --> TASK
  T1 --> TASK
  TASK --> TK
  T1 --> KC
  TK --> KC
  KC --> K1
  T1 --> MAP
  K1 --> KCD
  TK --> TASKD
  CORR --> CORRD
```

---

## 3. New / extended services

| Service | Role | Subscribes | Publishes |
|---------|------|------------|-----------|
| **scenario-director** | Replay Gulf War script (phase shifts, inject events) | — | control topic / clock |
| **link16-tactical-sensor** (sim) | Link-16–style air tactical picture (TN, type, IFF) | scenario clock | `uci.raw.track` (`sourceFeed=LINK16`) |
| **ais-naval-sensor** (sim) | Maritime AIS-like surface contacts | scenario clock | `uci.raw.track` (`sourceFeed=AIS`) |
| **sat-feed-sensor** (sim) | SAT IMINT/SIGINT entity/signal reports (cues) | scenario clock | `uci.signal.report` |
| **mti-sensor** (sim) | Ground-MTI–like raw tracks (convoys, TELs) | — | `uci.raw.track` |
| **awacs-tracker** (sim) | Air picture tracks (coalition + bandit) | — | `uci.raw.track` |
| **entity-correlator** | Algorithmic fusion | `uci.raw.track`, `uci.signal.report`, `uci.entity` | `CorrelatedEntity`, `CorrelationEvent` |
| **entity-sorter** | Classification + threat-picture merge | `uci.entity`, correlated entities | `EntityClassification`, optional `ThreatPictureUpdate` |
| **platform-status-sim** | OMS-capable platforms | scenario clock | `PlatformStatusReport` |
| **task-allocator** | Assign tasks by proximity + capability | `PlatformStatusReport`, `uci.entity`, `uci.task` (requests) | `TaskAllocation`, `TaskStatus` |
| **kill-chain-service** | F2T2EA state machine per HVT | `uci.entity`, `TaskStatus`, `CorrelatedEntity` | `KillChainState`, `Task` |
| **entity-display** | Map + order of battle | entity + classification topics | — |
| **correlation-display** | Fusion debug (gates, scores) | `CorrelationEvent` | — |
| **tasking-display** | Platform–task matrix | `TaskAllocation`, `TaskStatus`, `PlatformStatusReport` | — |
| **killchain-display** | Per-target F2T2EA timeline | `KillChainState`, `TaskStatus` | — |

All new services: **Python + FastAPI**, same Docker/Redis patterns as MVP.

---

## 3.1 Supplemental feeds (beyond ADS-B)

ADS-B remains useful for **coalition support / civil** traffic but is **not** the primary bandit sensor in Desert Storm. Supplemental feeds add **detected threats** and **cues** that merge into the same threat picture as correlated aircraft entities.

### Feed roles

| Feed | Sim service | Wire | Typical content | Threat picture role |
|------|-------------|------|-----------------|---------------------|
| **ADS-B** | `ads-b-sensor` (existing) | `uci.entity` demo XML | ICAO, callsign, squawk | Friendly/support air; weak for OPFOR fighters |
| **Link-16 tactical** | `link16-tactical-sensor` | `RawTrackUpdate` on `uci.raw.track` | Track Number (TN), platform type, IFF/SIF, quality, kinematics | **Primary air combat picture** for fighters/strikers |
| **AIS maritime** | `ais-naval-sensor` | `RawTrackUpdate` (`domain=SURFACE`) | MMSI-like ID, ship class, COG/SOG | **Naval threats** (FAC, minelayers) + coalition sea lines |
| **SAT IMINT** | `sat-feed-sensor` | `SignalReport` on `uci.signal.report` | Geo ellipse, target type hint, confidence, collect time | **Find/Fix** cue for mobile HVTs (SCUD hide, revetments) |
| **SAT SIGINT** | `sat-feed-sensor` | `SignalReport` | Emitter type (radar/comm), bearing/ellipse | **Find** cue for SAM sites, C2 nodes |
| **AWACS / MTI** | existing sims | `uci.raw.track` | Air/surface movers | Corroboration and custody |

### Link-16 tactical track (simulated)

Not a full JRE implementation — enough fields to correlate with AWACS and drive CAP/strike tasking:

```text
RawTrackUpdate:
  sourceFeed: LINK16
  trackId: L16-TN-04217          # tactical track number
  platformType: F-15C | MiG-29 | ...
  iffMode: FRIEND | HOSTILE | UNKNOWN
  position, velocity, altitude
  trackQuality: 0.0–1.0
  contributingUnit: EAGLE01       # optional
```

**Correlation:** Prefer TN + kinematics when merging with `AWACS-MAGIC` tracks; IFF `HOSTILE` boosts threat classification without waiting for ADS-B.

### AIS naval track (simulated)

```text
RawTrackUpdate:
  sourceFeed: AIS
  domain: SURFACE
  trackId: AIS-463000001
  mmsi: "463000001"               # simulated, not real MMSI registry
  vesselName: "OSA-II FAC"
  shipType: FAST_ATTACK_CRAFT
  affiliation: OPFOR | COALITION
  position, cogDeg, sogKnots
```

**Correlation:** Surface gate (nm) wider than air; merge AIS with MTI slow-mover blobs on same HVT. Display as **ship icon** layer on map.

Historical OPFOR contacts in fixture: **Osa-II FAC**, **Zhuk-class patrol craft** in northern Gulf / Faylaka area.

### SAT entity / signal reports

SAT products are **episodic cues**, not 2 Hz tracks — published as **`SignalReport`** (entity/signal report pattern):

```text
SignalReport:
  reportId: SAT-SIGINT-SA6-01
  sourceFeed: SAT_SIGINT | SAT_IMINT
  reportType: ENTITY_CUE | SIGNAL_CUE
  targetEntityId: HVT-SA6-01     # optional pre-link
  geo: { lat, lon, semiMajorNm, semiMinorNm, orientationDeg }
  confidence: 0.0–1.0
  emitterOrTargetType: SA-6_RADAR | SCUD_LAUNCHER | ...
  collectTime: ISO-8601
  expiresAt: ISO-8601            # cue staleness for kill-chain Find
```

**Correlation:** Associate cue ellipse to nearest tentative entity or spawn **low-rate entity** with `custody=SAT_CUE` until MTI/Link-16/AWACS corroborates. Multiple cues on same `targetEntityId` increase **threat confidence** in `entity-sorter`.

### Threat picture merge (entity-sorter extension)

`entity-sorter` (or a thin **threat-picture-service**) maintains a rolling view:

| Input | Effect on threat picture |
|-------|--------------------------|
| `EntityClassification` (air) | Baseline category from kinematics/rules |
| Link-16 `HOSTILE` + AWACS merge | Promote to **THREAT_AIR** |
| AIS OPFOR + MTI corroboration | **THREAT_SURFACE** |
| SAT cue + any track in ellipse | Boost **confidence**; advance kill-chain **Find** |
| Coalition Link-16/AIS | **FRIENDLY** — excluded from strike tasking |

Published optionally as `ThreatPictureUpdate` on `uci.threat.picture` for displays (layer toggles: air / surface / cue ellipses).

---

## 4. Algorithm: track / entity correlation

### 4.1 Problem

Multiple sources report the same physical object with different IDs, noise, and latency:

- ADS-B callsign `N123AB` vs AWACS track `BW001` vs Link-16 TN `L16-TN-04217`
- AIS surface track vs MTI slow-mover on same FAC
- SAT `SignalReport` ellipse overlapping SCUD TEL tracklet with no shared track ID
- MTI blob vs fixed entity after stop

### 4.2 Approach (incremental complexity)

**Phase A — Gating + single-hypothesis nearest neighbor**

For each raw track update \(z_t\) at time \(t\):

1. **Gate** candidate entities \(e\) using:
   - Mahalanobis or Euclidean distance in \((lat, lon)\) scaled by position uncertainty
   - Velocity heading difference \(< 30°\)
   - Altitude band overlap (±2000 ft air / ±500 ft surface)
2. **Score** \(S = w_p d_p + w_v d_v + w_{id} \cdot \mathbb{1}[\text{ICAO/callsign match}]\)
3. Assign to \(\arg\min S\) if \(S < S_{\threshold}\); else **spawn** new entity.

**Phase B — Track-to-track correlation (before entity promotion)**

- Maintain **tentative tracklets** (TBD list) for 3+ updates
- Merge tracklets if average position error < gate for 30 s

**Phase C — Identity-assisted fusion**

- If `EntityClassification` or intel says `SCUD-TEL`, boost merge with MTI slow-mover class
- Link-16 `iffMode=HOSTILE` + AWACS within gate → force merge (air domain)
- AIS `affiliation=OPFOR` + MTI within `surfaceGateNm` → merge (surface domain)

**Phase D — Signal cue association**

- On `SignalReport`, find entities/tracklets whose position lies inside cue ellipse
- If match: attach `contributorSignalIds[]`, raise confidence; else spawn **cue-backed tentative entity**
- Expire cue after `expiresAt` unless corroborated by track feed

### 4.3 Outputs

| Message | Purpose |
|---------|---------|
| `CorrelatedEntity` | Canonical entity ID + contributor track IDs + confidence |
| `CorrelationEvent` | Merge/split/spawn for correlation-display (audit trail) |

### 4.4 Pseudocode (core loop)

```text
on RawTrackUpdate(z):
  candidates = entities within spatial gate(z)
  best = min_score(candidates, z)
  if best.score < THRESHOLD:
    best.entity.ingest(z)
    publish CorrelatedEntity(best.entity)
    publish CorrelationEvent(MERGE, z.id, best.entity.id, best.score)
  else:
    e = new_entity(z)
    publish CorrelatedEntity(e)
    publish CorrelationEvent(SPAWN, z.id, e.id)
```

Reference implementation target: `services/entity-correlator/` using `packages/uci_common/correlation.py`.

---

## 5. Algorithm: task allocation (OMS platform closeness)

### 5.1 Inputs

- **Entities** (targets): position, priority, type (SCUD, SAM, armor, air threat)
- **Platforms** (`PlatformStatusReport`): ID, type, position, fuel %, weapons remaining, current task load, readiness

### 5.2 Platform types (Gulf War roster)

See [fixtures/scenarios/gulf_war_1991.json](../fixtures/scenarios/gulf_war_1991.json) for full list.

| Platform ID | Type | Primary roles |
|-------------|------|----------------|
| COAL-F15C-01 | F-15C | CAP, air superiority |
| COAL-F16C-01 | F-16C | Multi-role, SEAD |
| COAL-FA18-01 | F/A-18C | Strike, SEAD |
| COAL-A10-01 | A-10 | CAS, armor kill |
| COAL-EF111-01 | EF-111 | EW support |
| COAL-E3-01 | E-3 | ISR / track feed (non-tasked striker) |

### 5.3 Cost function (assign task \(\tau\) to platform \(p\))

\[
C(p,\tau) = d_{nm}(p,\tau) + \lambda_1 \cdot \text{capability\_gap} + \lambda_2 \cdot (1 - \text{fuel\_frac}) + \lambda_3 \cdot \text{busy\_penalty}
\]

- \(d_{nm}\): great-circle distance (nm) platform → target
- `capability_gap`: 0 if platform can perform role (strike/CAP/SEAD), else large constant
- `busy_penalty`: number of active tasks already assigned

**Algorithm:** Greedy or Hungarian assignment per task batch (every 10 s sim time); publish `TaskAllocation` + initial `TaskStatus=ASSIGNED`.

### 5.4 OMS alignment

- Platforms are **OMS services** reporting **position + status** (analogous to Capability/Status messages; lite schema `PlatformStatusReport`).
- Tasking references **entity ID** and **platform ID**; status transitions on `uci.task.status`.

---

## 6. Kill chain: F2T2EA workflow

### 6.1 Phases

| Phase | Meaning (Gulf War context) | Typical platform action |
|-------|---------------------------|-------------------------|
| **Find** | Detect / correlate HVT | AWACS, MTI, intel |
| **Fix** | Refine position, ID | JSTARS, recon, corroboration |
| **Track** | Maintain custody | Continuous entity updates |
| **Target** | Weaponeering, ROE check | CAOC, F-16/F/A-18 |
| **Engage** | Weapons release | F-15/F-16/A-10 strike |
| **Assess** | BDA, restrike decision | MTI, imagery sim |

### 6.2 State machine (per high-value target)

```mermaid
stateDiagram-v2
  [*] --> Find
  Find --> Fix: correlation_confidence > 0.7
  Fix --> Track: position_variance < threshold
  Track --> Target: task_allocated
  Target --> Engage: task_status=WINGMAN_ACK / IN_PROGRESS
  Engage --> Assess: task_status=COMPLETE
  Assess --> Track: restrike_required
  Assess --> [*]: target_destroyed
```

### 6.3 Messages

| Message | Fields (lite) |
|---------|----------------|
| `KillChainState` | `targetEntityId`, `phase` (F2T2EA enum), `activeTaskId`, `timestamp`, `notes` |
| `Task` | `taskId`, `targetEntityId`, `assignedPlatformId`, `role`, `priority` |
| `TaskStatus` | `taskId`, `status` (REQUESTED, ASSIGNED, IN_PROGRESS, COMPLETE, ABORTED), `reason` |

**kill-chain-service** advances phase when rules fire (e.g. `TaskStatus=COMPLETE` for strike task → Engage → Assess).

### 6.4 Scripted HVTs (scenario)

| Entity ID | Name | Type | Kill chain driver |
|-----------|------|------|-------------------|
| HVT-SCUD-01 | SCUD TEL #1 | Mobile SAM/SSM | SCUD hunt narrative |
| HVT-SA6-01 | SA-6 site | Fixed SAM | SEAD then strike |
| HVT-ARMOR-01 | Republican Guard column | Armor | A-10 CAS |
| HVT-AIR-01 | MiG-29 bandit | Air | CAP / engagement |
| HVT-NAV-01 | Osa-II FAC | Surface | Maritime strike / FAC suppression |

---

## 7. UCI-Lite extensions (proposed OMY-GW-1)

Extend the program schema (`schemas/uci-lite/omy-adsb.xsd` when UCI-Lite is merged) or add `schemas/uci-lite/omy-gulfwar.xsd` (namespace **OMY-GW-1**):

| Element | Replaces / adds |
|---------|-----------------|
| `RawTrackUpdate` | Pre-correlation sensor track (`sourceFeed`, optional `domain`, Link-16/AIS fields) |
| `SignalReport` | SAT/ELINT entity or signal cue (ellipse, confidence, type hint) |
| `CorrelatedEntity` | Fused entity + `contributorTrackIds` + `contributorSignalIds` |
| `ThreatPictureUpdate` | Aggregated threat layers for display |
| `CorrelationEvent` | Audit merge/split |
| `PlatformStatusReport` | OMS platform position + systems |
| `Task` | Task definition |
| `TaskStatus` | State transition |
| `KillChainState` | F2T2EA phase per HVT |

Redis topics (draft):

```text
uci.raw.track
uci.signal.report
uci.threat.picture
uci.correlation.event
uci.platform.status
uci.task
uci.task.status
uci.killchain.state
```

---

## 8. Displays

| Display | URL (draft) | Primary widgets |
|---------|-------------|-----------------|
| **entity-display** (existing) | `:8080` | Leaflet map, tracks, categories, layers: air / surface / SAT cue ellipses |
| **correlation-display** | `:8081` | Tracklet list, merge graph, gate scores |
| **tasking-display** | `:8082` | Platform cards, distance bars, task queue |
| **killchain-display** | `:8083` | HVT timeline, F2T2EA stepper, linked tasks |

Shared: SSE from each API service; dark HUD styling from MVP.

---

## 9. Simulated data & scenario director

**Fixture:** [fixtures/scenarios/gulf_war_1991.json](../fixtures/scenarios/gulf_war_1991.json)

- Geographic bbox: Kuwait / 28–31°N, 46–49°E; **maritime** extension into Persian Gulf (26.5°N south)
- Platform initial orbits over Saudi/Eastern Province
- **Naval contacts** (AIS sim): OPFOR FAC + coalition MCM/strike group stand-ins
- **SAT cues** in `satelliteCues[]` for SCUD hide and SA-6 radar
- HVT waypoints (SCUD TEL relocates every N minutes)
- Event script: Link-16 picture at T+3, AIS at T+8, SAT SIGINT at T+12, SCUD launch T+22, etc.

**scenario-director** publishes sim clock + injects events into sensor sims.

---

## 10. Implementation phases (sequenced)

| Phase | Deliverable | Status |
|-------|-------------|--------|
| **5a** | Scenario + sensor sims (Link-16, AIS, SAT, MTI, AWACS) | **Prototype** (`gulfwar_engine.py`) |
| **5b** | Correlator + fusion log UI | **Prototype** |
| **5c** | Platform status (OMS) | **Prototype** |
| **5d** | Task allocator + tasking UI | **Prototype** |
| **5e** | Kill chain F2T2EA UI | **Prototype** |
| **5f** | `run-gulfwar-local.py` + battlespace display | **Prototype** |

**Run:** [GULF_WAR_BUILD_SEQUENCE.md](GULF_WAR_BUILD_SEQUENCE.md) · **Walkthrough:** [GULF_WAR_SCENARIO.md](GULF_WAR_SCENARIO.md)

The prototype uses one process with **separate ASB topics** per logical OMS service. Splitting into Docker microservices is a follow-up.

---

## 11. Non-goals (these follow-on phases)

- Live OpenSky or classified data
- Full UCI 2.5 `Entity` XSD for every message
- Real-time weapon ballistics or ATO optimization
- Multi-tenant security / mTLS (use existing Dapr path later if needed)

---

## 12. References

- [DEMO_PLAN.md](DEMO_PLAN.md) — MVP phases 0–4
- [SEQUENCE.md](SEQUENCE.md) — current ADS-B sequence
- [open-arsenal/oms/standard](https://gitlab.com/open-arsenal/oms/standard) — ASB, services, platforms
- F2T2EA: USAF kill-chain terminology (Find, Fix, Track, Target, Engage, Assess)
