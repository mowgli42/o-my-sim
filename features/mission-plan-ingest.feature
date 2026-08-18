@mission-plan @cross-stack
Feature: MissionPlan ingest, gulf EOB, and in-mission C2
  o-my-sim flies RoutePlans from o-my-mission-plan and detects gulf_delta
  sites without rewriting the planned order of battle.

  Scenario: Exported plan flies without renaming ids
    Given a MissionPlan XML from o-my-mission-plan GET /api/uci/export
    When scenario-director activates it
    Then each RoutePlan platform publishes PlatformStatus with the same MissionPlanID
    And Task TargetEntityID values match the export

  Scenario: Activation command always yields status
    Given a persisted MissionPlan
    When MissionPlanActivation Command is ACTIVATE
    Then MissionPlanActivationStatus is published with Accepted set

  Scenario: Relocated delta is a detection not a plan rewrite
    Given a base entity and a delta entity with the same id and different lat/lon
    When the delta feed runs
    Then a SignalReport or track is published at the delta position
    And the loaded RoutePlan waypoints are unchanged

  Scenario: TaskCommand on the bus is acknowledged
    Given an executing MissionPlan
    When a TaskCommand arrives on uci.task.command
    Then TaskStatus is published for that TaskID
    And MissionPlanExecutionStatus InMissionRetask is true
