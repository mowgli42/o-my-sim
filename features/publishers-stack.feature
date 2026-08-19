@publishers @happy-path
Feature: Publisher-only stack clock and sensors
  The publishers compose runs scenario-director plus sensor sims on Redis.
  It does not start correlator, task-allocator, or kill-chain.

  Scenario: Publishers compose is clock and sensors only
    Given docker-compose.publishers.yml
    Then it starts scenario-director, link16-tactical-sensor, and platform-status-sim
    And it does not start entity-correlator or task-allocator

  Scenario: Scenario director publishes clock and activates Link-16
    Given the gulf_war_1991 scenario fixture
    When the director ticks through the first minutes
    Then uci.scenario.clock advances
    And LINK16-TACTICAL is among the active feeds
    And a scenario event of type INJECT_RAW_TRACKS has been published

  Scenario: Link-16 sensor publishes uci.raw.track when the feed is active
    Given LINK16-TACTICAL is active
    When a scenario clock tick arrives
    Then at least one uci.raw.track message is published with sourceFeed LINK16
