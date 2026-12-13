@scenario @orchestrator
Feature: Multi-scenario orchestrator
  scenario-director lists catalog scenarios and loads a chosen fixture
  so publishers fly the correct aircraft, routes, and timeline.

  Scenario: Catalog exposes the four ready campaigns
    Given the scenario catalog at fixtures/scenarios/catalog.json
    When an operator lists scenarios
    Then doolittle_raid_1942, dday_neptune_1944, linebacker_1972, and gulf_war_1991 are ready
    And planned follow-ons include afghanistan_withdrawal_2021, venezuela_maduro_extraction, and midnight_hammer

  Scenario: Load switches clock, platforms, and mission plan link
    Given scenario-director is running
    When the operator loads linebacker_1972
    Then /api/sim/status reports that scenario slug
    And the fixture includes B-52 and F-105G platforms
    And a linked o-my.mission-plan.routes/v1 mission plan exists

  Scenario: Sensors reload on SCENARIO_LOAD
    Given a sensor runtime subscribed to uci.scenario.event
    When scenario-director publishes SCENARIO_LOAD for doolittle_raid_1942
    Then the runtime coalition picture matches the Doolittle fixture
