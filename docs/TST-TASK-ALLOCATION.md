# Time-sensitive target (TST) task allocation

## Overview

TST workflow connects target-type policy → operator alerts → capability/weapon-matched OMS platform assignment.

```text
SCUD_LAUNCH / POPUP_THREAT / TST_ALERT (scenario events)
        │
        ▼
tst_policy.promote_tst  →  entity_meta.time_sensitive + expiry window
        │
        ├── attention queue (kind=TST, urgency=-1)
        ├── tasking grid (TST badge, countdown, weapon requirement)
        │
        ▼
TASK_REQUEST  →  resolve_role_for_target (HVT type / preferredRoles)
        │
        ▼
task_allocation_core.select_best_platform
  · capability tags (SEAD, STRIKE, CAS, …)
  · weapons_remaining + subsystem (harm, weapons)
  · TST cost boost (faster assignment)
        │
        ▼
uci.task + uci.task.status  →  platform-status-sim / kill-chain
```

## Target-type policy

| HVT type | Default roles | Weapon subsystem |
|----------|---------------|------------------|
| SCUD_LAUNCHER | STRIKE, ISR | weapons |
| SAM_SITE | SEAD | harm |
| ARMOR_COLUMN | CAS | weapons |
| AIR_THREAT | CAP | weapons |
| FAST_ATTACK_CRAFT | MARITIME_STRIKE | weapons |

Configure per-HVT `timeSensitive.windowMinutes` in scenario JSON.

## Key modules

| Module | Path |
|--------|------|
| TST policy | `packages/uci_common/src/uci_common/tst_policy.py` |
| Platform selection | `packages/uci_common/src/uci_common/task_allocation_core.py` |
| Task allocator | `packages/uci_common/src/uci_common/task_allocator.py` |
| Attention queue | `packages/uci_common/src/uci_common/mission_ui.py` |
| Tasking UI | `services/battlespace-display/web/src/TaskingPanel.svelte` |

## Tests

```bash
python3 -m unittest tests.test_tst_task_allocation -v
./scripts/run-tests.sh
```

## Sim compatibility follow-ups

Tracked as GitHub issues (labels: `tst`, `sim-compat`):

- Platform-status-sim: decrement weapons on task COMPLETE
- Scenario-director: emit `TST_ALERT` timeline events
- Mission-advisor: TST-priority strike suggestions
- Feed-fusion / correlator: propagate `target_type` into entity_meta for tasking
