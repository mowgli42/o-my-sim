# MissionPlan ingest and execution contract (o-my-sim)

**This repo is the PUBLISHER of kinematics and task execution, and the CONSUMER of MissionPlan / RoutePlan / TaskCommand / gulf EOB.** Fusion, deviation scoring, and COP live in o-my / battlespace-manager.

Hub field tables: [o-my-mission-plan `docs/UCI-CONTRACTS.md`](https://github.com/mowgli42/o-my-mission-plan/blob/cursor/mission-plan-uci-flow-1dca/docs/UCI-CONTRACTS.md) hops 2–3. Gaps: `docs/UCI-GAPS.md` in that repo.

Related GitHub: **#18** (gulf base/delta import), **#19** (delta detections). Do not duplicate those; this doc is the UCI send/ingest overlay.

---

## Roles

| Message | Direction | Topic |
|---------|-----------|-------|
| `MissionPlan`, `RoutePlan`, `TaskPlan`, `RouteActivityPlan` | **ingest** | `uci.mission.plan`, `uci.route.plan`, `uci.task.plan`, `uci.route.activity.plan` |
| `OrderOfBattle` / gulf_base JSON | **ingest** | `uci.oob` or fixture; static known-OB layer only |
| gulf_delta JSON | **ingest → send detections** | `uci.signal.report`, `uci.raw.track` |
| `MissionPlanActivation` | ingest | `uci.mission.plan.activation` |
| `MissionPlanActivationStatus` | **send** | `uci.mission.plan.activation.status` |
| `PlatformStatus` | **send** | `uci.platform.status` |
| `MissionPlanExecutionStatus` | **send** (coarse) | `uci.mission.plan.execution` |
| `TaskStatus` | **send** | `uci.task.status` |
| `TaskCommand` / `TaskCancelCommand` / `RouteModificationRequest` | **ingest** + status **send** | `uci.task.command`, `uci.task.cancel`, `uci.route.modification` |

`CorrelationID` = `MissionPlanID`. Do not rename `EntityID` / fuzzy `id`.

JSON companion `o-my.mission-plan.routes/v1` (`uci.route`) remains valid until XML ingest lands; after that XML is authoritative.

---

## Ingest: MissionPlan bundle (required fields)

Must persist (not fire-and-forget):

| Message | Fields to persist |
|---------|-------------------|
| MissionPlan | `MissionPlanID`, `SystemID`, `RoutePlanID[]`, `TaskPlanID[]`, `RouteActivityPlanID[]`, `ExecutionOrder[]`, `ThreatEntityID[]`, optional `OrderOfBattleID` |
| RoutePlan | `RoutePlanID`, `PlatformID`, `RouteName`, `Pattern`, `Waypoint[]` name/lat/lon/alt (published names only — never invent `PROX-*`) |
| TaskPlan | `TaskID`, `Role`, `TargetEntityID`, `AssignedPlatformID`, `Priority`, lat/lon, `PredecessorTaskID[]` |
| RouteActivityPlan | `TaskID`, `WaypointName` (must exist on RoutePlan), `OffsetMinutes`, `Action` |

Ignore OK: planner UI option labels beyond `Name`, cost-grid internals.

### Activation ACK (Command-2 — always status)

Ingest `Command=ACTIVATE|DEACTIVATE`. Send:

| Field | Required |
|-------|----------|
| `MissionPlanID` | yes |
| `Accepted` | yes |
| `State` | `ACTIVATING` \| `EXECUTING` \| `REJECTED` |
| `Reason` | if rejected |

---

## Send: fly + execution

Interpolate RoutePlan `pattern: transit`. Publish existing PlatformStatus **plus**:

| Field | Required once activated |
|-------|-------------------------|
| `PlatformID` | = RoutePlan.PlatformID |
| `Latitude` `Longitude` `AltitudeFeet` | yes |
| `RouteName` | = RoutePlan.RouteName |
| `MissionPlanID` | **yes** |
| `ActiveTaskID` | when a TaskPlan activity is current |

Coarse `MissionPlanExecutionStatus` (o-my plan-monitor adds ON_PLAN/OFF_PLAN):

| Field | Required |
|-------|----------|
| `MissionPlanID` `PlatformID` | yes |
| `State` | `EXECUTING` \| `COMPLETE` \| `ABORTED` (sim); may also send `ON_PLAN` if local |
| `InMissionRetask` | yes bool |

At RouteActivityPlan offsets emit `TaskStatus` `IN_PROGRESS` / `COMPLETE` with `TaskID`, `PlatformID`, CorrelationID=`MissionPlanID`.

---

## Ingest: in-mission C2

| In | Persist | Send ACK |
|----|---------|----------|
| `TaskCommand` | new task; do not silently rewrite RoutePlan | `TaskStatus` + `InMissionRetask=true` |
| `TaskCancelCommand` | cancel id | `TaskCancelCommandStatus` |
| `RouteModificationRequest` | **new** RoutePlan version | `RouteModificationRequestStatus` + new `RoutePlan` |

HTTP POST to task-allocator is legacy; bus is required for cross-stack.

---

## Gulf base vs delta (#18 / #19)

| File | Send as | Do not |
|------|---------|--------|
| `gulf_base.json` | known OB / HVTs `movement.pattern=fixed`; optional `OrderOfBattle` | live detections |
| `gulf_delta.json` | SignalReport / tracks for relocated + spatial-proximity | planner geometry |

Same entity `id`. Relocated delta ≠ new RoutePlan waypoint.

Mapper minimum: `id`, `name`, `lat`/`lon`, `category` → target_type; pass EOB reserved attributes when present (`eob_record_id`, `elnot`, …).

---

## Topics to add (`packages/uci_common/.../topics.py`)

See hop 0 in the hub contract. Strings must match o-my-mission-plan `topics.py` exactly.

---

## Acceptance

- [x] Load exported MissionPlan routes (`o-my.mission-plan.routes/v1`); fly waypoints; `PlatformStatus.MissionPlanID` matches (`u1n.1`)
- [x] Activation command always yields ActivationStatus (`u1n.2`)
- [ ] TaskCommand on bus yields TaskStatus (no HTTP-only path in cross-stack profile) (`u1n.3`)
- [ ] gulf_base seeds OB; gulf_delta produces at least one detection whose geometry differs for a known id (#18/#19)
