@sensors @correlator @happy-path
Feature: Sensor feeds and entity correlation
  Sensors publish raw tracks or signal reports. Correlation is a processing
  service (Gulf War compose or o-my), not part of publishers.yml.

  Scenario: SAT feed publishes signal reports not raw tracks
    Given SAT feed sensor is running and its feed is active
    When a scenario clock tick arrives
    Then uci.signal.report is published
    And the payload is not a uci.raw.track

  Scenario: Correlator fuses Link-16 and AWACS into one entity
    Given entity-correlator is running
    And a LINK16 raw track and a nearby AWACS raw track for the same fighter
    When both tracks are ingested
    Then one uci.correlated.entity is published
    And a correlation event of type MERGE is published

  @wip
  Scenario: Certified OMS ASB replaces Redis
    Given a certified OMS ASB endpoint
    When publishers start
    Then they publish on ASB instead of Redis
