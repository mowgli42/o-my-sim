@sim-control @happy-path
Feature: Sim control panel drives scenario-director
  The Svelte sim-control UI proxies clock and feed toggles to
  scenario-director /api/sim/* and does not own simulation state.

  Scenario: Status shows clock, feeds, and bookmarks
    Given scenario-director is running the gulf_war_1991 scenario
    When GET /api/sim/status
    Then the response includes sim_minutes, feeds, and bookmarks
    And bookmarks include the SCUD launch offset

  Scenario: Seek replays the timeline
    Given a director at T+0
    When POST /api/sim/seek with offset_minutes 22
    Then sim_minutes is at least 22
    And LINK16-TACTICAL is among the active feeds

  Scenario: Feed toggle disables a sensor
    Given AWACS-MAGIC is enabled
    When POST /api/sim/feeds/AWACS-MAGIC with enabled false
    Then GET /api/sim/status shows that feed as disabled
