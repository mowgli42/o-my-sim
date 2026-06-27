# Commlink OMS integration roadmap

## Strategic goal

Use Commlink-Directory and Commlink-Schedule data to drive communication subsystem state for OMS-style platforms in o-my-sim.

The sim should not maintain a separate hand-authored comms model. It should consume the same source data used by the scheduler and prototype status service.

```text
Commlink-Directory XML v1.1
        |
        v
Commlink-Schedule validates resources/reservations
        |
        v
o-my commlink status service messages
        |
        v
o-my-sim PlatformStatusReport comm subsystems
```

## Current state

`PlatformStatusReport` currently reports:

- platform id
- callsign
- platform type
- position
- fuel
- weapons remaining
- active task count
- readiness
- route name
- active task id
- generic subsystem map

The subsystem map is the extension point:

```python
subsystems = {
    "radar": "ONLINE",
    "datalink": "ONLINE",
    "navigation": "ONLINE"
}
```

Commlink data should eventually populate subsystem names like:

```python
{
  "satcom:res-iridium-lband": "METERED_ACTIVE",
  "radio:res-hf-net": "ONLINE",
  "mcc:res-mobile-command-center": "RESERVED",
  "xmpp:res-xmpp-core": "ONLINE"
}
```

## Phases

### Phase 1, source format alignment

Blocked by Commlink-Directory.

- Wait for XML v1.1 fields for contacts, resources, contracts, comm links, and reservations.
- Define how contact IDs map to `platformId`.
- Define how comm link resource IDs map to subsystem names.

### Phase 2, schedule-validated fixture

Blocked by Commlink-Schedule.

- Consume a fixture that Schedule has already validated for conflicts and missing references.
- Upstream reference fixture: `Commlink-Schedule/app/static/fixtures/commlink-directory-v1.1.xml`
- Local copy: `fixtures/commlink-directory-v1.1.xml`
- Add test fixture mapping:
  - directory contact -> coalition platform
  - resource -> comm subsystem
  - reservation -> scenario availability window

### Phase 3, o-my status message bridge

Complete (o-my `commlink-status` publishes on shared Redis).

### Phase 4, PlatformStatusReport enrichment

Complete in o-my-sim:

- `platform_comm_state.py` ingests `uci.commlink.*` topics
- `platform_status()` merges comm subsystems from `fixtures/commlink_platform_mapping.json`
- `docker-compose.gulfwar.yml` includes `commlink-status`

### Phase 5, scenario behavior

Complete in o-my-sim:

- `task_readiness` / `task_allocator` comm gates (`comm_unavailable`, `satcom_degraded`)
- Platform readiness elevated to `YELLOW` when comm subsystems are unavailable
- Battlespace Tasking panel styles comm subsystem badges

## Proposed status vocabulary

Use these subsystem values consistently:

| Value | Meaning |
|-------|---------|
| `ONLINE` | available, no scheduling constraint active |
| `RESERVED` | approved for this platform/window |
| `REQUESTED` | requested, not yet approved |
| `METERED_ACTIVE` | active and accruing usage cost |
| `DEGRADED` | available with reduced quality |
| `UNAVAILABLE` | not available in current window |
| `CONFLICTED` | over capacity or preempted |

## Acceptance criteria for o-my-sim

- A fixture derived from Commlink-Directory can drive platform subsystem state.
- `PlatformStatusReport` includes comm subsystem statuses.
- Tests cover status transitions from reservation windows and commlink status messages.
- Lifecycle spec documents the new commlink topics and platform status enrichment.
- Beads Phase 4–5 issues closed (`o-my-sim-vvu`, `o-my-sim-dna`, `o-my-sim-6xs`, `o-my-sim-1cd`, `o-my-sim-dai`).
