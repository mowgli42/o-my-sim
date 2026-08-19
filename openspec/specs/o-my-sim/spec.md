# o-my-sim — OpenSpec (living)

Publisher of sensed kinematics and task execution. Does **not** own fusion, COP, or deliberate planning.

| Related | Location |
|---------|----------|
| Lifecycle / profiles | [docs/o-my-uci-service-lifecycle-and-interop-spec.md](../../docs/o-my-uci-service-lifecycle-and-interop-spec.md) |
| Message inventory | [docs/OMS-UCI-MESSAGE-INVENTORY.md](../../docs/OMS-UCI-MESSAGE-INVENTORY.md) |
| Compliance tiers | [docs/UCI_COMPLIANCE_TIERS.md](../../docs/UCI_COMPLIANCE_TIERS.md) |
| **MissionPlan ingest (normative send/ingest)** | [docs/MISSION-PLAN-INGEST.md](../../docs/MISSION-PLAN-INGEST.md) |
| Hub contracts | o-my-mission-plan `docs/UCI-CONTRACTS.md` |

This file is the MissionPlan ingest slice of GitHub **#20**. Publishers / sensors / sim-control architecture: [`architecture.md`](architecture.md). Gherkin: `features/mission-plan-ingest.feature` (GitHub **#21**).

## Purpose

o-my-sim SHALL ingest a UCI 2.5 `MissionPlan` (and sub-plans), fly `RoutePlan` published waypoints, execute `TaskPlan` at `RouteActivityPlan` offsets, and publish `PlatformStatus`, `TaskStatus`, `MissionPlanActivationStatus`, and coarse `MissionPlanExecutionStatus`. Gulf **base** laydown is the known OB for planning consumers; **delta** is detections only (issues **#18**, **#19**).

## Requirements

### Requirement: Ingest MissionPlan bundle

The sim SHALL persist `MissionPlanID`, per-platform `RoutePlan` waypoints (published names only), `TaskPlan` tasks (`TargetEntityID` = fuzzy `id`), and `RouteActivityPlan` offsets. JSON `o-my.mission-plan.routes/v1` MAY be used until XML ingest ships; XML is then authoritative. Field tables: `docs/MISSION-PLAN-INGEST.md`.

#### Scenario: Exported plan flies without renaming ids

- **GIVEN** a MissionPlan XML from o-my-mission-plan `GET /api/uci/export`
- **WHEN** scenario-director activates it
- **THEN** each RoutePlan platform publishes PlatformStatus with the same MissionPlanID
- **AND** Task.TargetEntityID values match the export

### Requirement: Activation is Command-2 with status

`MissionPlanActivation` SHALL produce `MissionPlanActivationStatus` (`Accepted`, `State`, `Reason` if rejected). Missing ACK is a spec failure.

### Requirement: In-mission TaskCommand on the bus

The sim SHALL ingest `TaskCommand`, `TaskCancelCommand`, and `RouteModificationRequest` from the bus and ACK with status. Route modification SHALL publish a **new** RoutePlan version. `[Capability]Command` SHALL NOT replace the kinematic plan. Cross-stack SHALL NOT require HTTP POST to `:8018`.

### Requirement: Gulf base vs delta identity

`gulf_base.json` SHALL seed known OB / fixed HVTs. `gulf_delta.json` SHALL drive detections (relocated + spatial-proximity). Entity `id` SHALL be shared with the planner. Planner geometry SHALL NOT be taken from delta.

#### Scenario: Relocated delta is a detection not a plan rewrite

- **GIVEN** a base entity and a delta entity with the same id and different lat/lon
- **WHEN** the delta feed runs
- **THEN** a SignalReport or track is published at the delta position
- **AND** the loaded RoutePlan waypoints are unchanged
