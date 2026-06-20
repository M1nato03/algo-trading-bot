# Arena Candidate Registry Expansion

## Verdict

The research-only Strategy Arena registry is established as the control table for
future tournament work. It contains 28 candidates across
15 families and carries final label `ARENA_CANDIDATE_REGISTRY_EXPANDED_RESEARCH_CONTROL_READY`.

The current Arena leader remains `PRICE_ACTION_BREAKOUT_52W`. Router C remains a
WATCH alternate because the post-freeze true-OOS sample is still empty. Supertrend
v2 has a rank-ready unlevered capacity candidate but has not been adopted as an
Arena-ranked baseline. V0.8 candidates remain shadow-only. Old Pool A is retained
only as an archive reference.

## Governance rules

- Every candidate has promotion, tiny-paper, production, and live-router permission set to false.
- Missing reports and adapters are visible blockers, not inferred evidence.
- Newer recertifications override stale candidate-registry labels.
- Oracle and leverage diagnostics remain non-deployable.
- Source reports are consumed read-only.

## Highest-priority work

| queue_rank | strategy_id | priority | current_status | exact_next_task |
| --- | --- | --- | --- | --- |
| 1 | PRICE_ACTION_BREAKOUT_52W | P0 | RANK_READY_SHADOW | BUILD_PRICE_ACTION_52W_OOS_DEEP_DIVE |
| 2 | V0_8_CORE_PLUS_LOWVOL_5 | P0 | RANK_READY_SHADOW | RECONSTRUCT_LOWVOL_POINT_IN_TIME_SECTOR_MEMBERSHIP |
| 3 | V0_8_SIMPLE_CORE | P0 | RANK_READY_SHADOW | BUILD_DASHBOARD_ARENA_REGISTRY_PANEL |
| 4 | PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | P0 | WATCH_ALTERNATE | ACCUMULATE_POST_FREEZE_ROUTER_C_TRUE_OOS_SAMPLE |
| 5 | SUPERTREND_V2_ST14_CAPACITY_UNLEVERED | P1 | RANK_READY_SHADOW | BUILD_STRATEGY_ADAPTER_SUPERTREND_ROLE_TESTS |
| 6 | PRICE_ACTION_BREAKOUT_52W_ATR2_LOW_DD | P1 | WATCH_ALTERNATE | BUILD_NEXT_PRICE_ACTION_VARIANT_ADAPTER |
| 7 | PRICE_ACTION_BREAKOUT_52W_COMBO_ATR3_PARTIAL25 | P1 | WATCH_ALTERNATE | BUILD_NEXT_PRICE_ACTION_VARIANT_ADAPTER |
| 8 | SUPERTREND_V2_ST7_STANDALONE | P1 | WATCH_ALTERNATE | BUILD_STRATEGY_ADAPTER_SUPERTREND_ROLE_TESTS |
| 9 | SECTOR_RELATIVE_STRENGTH_MOMENTUM | P1 | NEEDS_OOS_VALIDATION | BUILD_SECTOR_MOMENTUM_OOS_ADAPTER |
| 10 | SUPERTREND_V2_PA_FILTER_INTERACTION | P1 | NEEDS_OOS_VALIDATION | TEST_SUPERTREND_AS_PRICE_ACTION_FILTER_DEEP_DIVE |

## Recommended next task

`BUILD_DASHBOARD_ARENA_REGISTRY_PANEL`

This is the appropriate registry-level next step because it exposes the control
table without altering any strategy, router, scanner, executor, broker, or runtime
state.

## Registry readiness

| registry_created | candidate_count | rank_ready_count | watch_count | adapter_needed_count | governance_blocked_count | p0_count | p1_count | recommended_next_task | final_registry_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| True | 28 | 4 | 4 | 2 | 4 | 4 | 12 | BUILD_DASHBOARD_ARENA_REGISTRY_PANEL | ARENA_CANDIDATE_REGISTRY_EXPANDED_RESEARCH_CONTROL_READY |

## Hard no-live warning

Nothing in this registry authorizes live trading, broker execution, tiny paper, production routing, or mutation of runtime state.
