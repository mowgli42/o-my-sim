# OMS-UCI message inventory

Maps Open Arsenal UCI/OMS artifacts to o-my-sim implementations for the OMS-UCI-SIM program.

**Reference repos:** clone via `./scripts/vendor-clone.sh` → `vendor/open-arsenal-uci`, `vendor/open-arsenal-oms`.

## Target message types (AWACS / SAT / platform C2)

| UCI / pedagogical name | Open Arsenal element | o-my-sim today | oms_uci_sim action |
|------------------------|----------------------|----------------|---------------------|
| TrackReport | Entity / track situational data | `messages.TrackReport`, `gw_messages.RawTrackUpdate` | Map `SensedTrack` → both; extend namespaces from uci repo |
| PlatformStatus | Platform telemetry / readiness | `gw_messages.PlatformStatusReport` | Map `GroundTruthState` + OMS platform → status XML |
| SensorObservation / SignalReport | Collection / SIGINT cue | `gw_messages.SignalReport` | Map `SensorObservation` → signal XML |
| CategorizedEntity | Entity classification | `messages.CategorizedEntity` | Reuse entity-sorter path; out of scope for feed sim |
| Task / TaskStatus | C2 tasking | `gw_messages.TaskAllocation`, `TaskStatusMsg` | Existing task-allocator; sim does not originate |
| Command | Platform / system command | — | Phase 6 Sentinel hook stub only |

## Namespaces (UCI-Lite today)

| Prefix | URI | Used in |
|--------|-----|---------|
| uci | urn:uci:standard:1.0 | Header on all messages |
| entity | urn:uci:entity:1.0 | TrackReport body (`messages.py`) |
| cat | urn:uci:categorization:1.0 | CategorizedEntity |
| gw | urn:omy:gulfwar:1.0 | Gulf War extensions (`gw_messages.py`) |

Phase 4 will cross-check against `vendor/open-arsenal-uci/standard` XSD releases and align element names with UCI 2.5 where feasible (Tier B per `docs/UCI_COMPLIANCE_TIERS.md`).

## MissionPlan / EOB (ingest + fly — JSON routes/v1)

See [MISSION-PLAN-INGEST.md](MISSION-PLAN-INGEST.md). `uci_common.mission_plan_ingest` persists `o-my.mission-plan.routes/v1`; `platform-status-sim` flies transit waypoints, ACKs `MissionPlanActivation` with `MissionPlanActivationStatus`, and publishes coarse `MissionPlanExecutionStatus` (EXECUTING→COMPLETE). TaskCommand C2 is follow-on (`u1n.3`).

## Redis topics (do not hardcode strings)

| Topic constant | Payload | Publisher |
|----------------|---------|-----------|
| `TOPIC_RAW_TRACK` | RawTrackUpdate XML | AWACS / Link-16 sensor sims |
| `TOPIC_PLATFORM_STATUS` | PlatformStatusReport XML | platform-status-sim, oms_uci_sim |
| `TOPIC_SIGNAL_REPORT` | SignalReport XML | sat-feed-sensor, oms_uci_sim |

Defined in `packages/uci_common/src/uci_common/topics.py`.

## OMS platform model (Phase 2)

From Open Arsenal OMS standard (vendor clone):

- **Platform** — identity, type, affiliation, geolocation
- **Service / capability** — radar, datalink, SATCOM interfaces
- **Interface point** — connection to ASB topics

`oms_uci_sim.models.PlatformModel` holds the sim-side subset; full OMS catalog alignment tracked in bead `o-my-sim-05o`.

## Ground truth vs sensed

| Layer | Type | Published to UCI? |
|-------|------|-------------------|
| Retribution route interpolation | `GroundTruthState` | No — internal only |
| AWACS / SAT feed | `SensedTrack`, `SensorObservation` | Yes — after noise model |

## Acceptance (Phase 0.4)

- [x] Message types listed with o-my-sim mapping
- [x] Topic constants referenced
- [ ] XSD paths filled after `vendor-clone.sh` run (Phase 4 / 7.1)

See also: `open-arsenal-msg.md`, `docs/o-my-uci-service-lifecycle-and-interop-spec.md`.
