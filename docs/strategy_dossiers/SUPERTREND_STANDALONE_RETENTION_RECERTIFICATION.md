# Supertrend Standalone Retention Recertification

## Verdict

Retain Supertrend as `STANDALONE_SHADOW_ONLY`. The standalone family remains
Arena rank eligible, but it is not currently assigned an Arena rank.

Final label: `SUPERTREND_RETAINED_STANDALONE_SHADOW_CANDIDATE_NO_PA52_ROLE`

## Retained evidence

- ST_7_3 / NEXT_CLOSE: 187.7167% net return, -8.6276% max drawdown,
  OOS/WF WATCH/WATCH, stress/fill realism PASS/PASS.
- ST_14_3 at ₹20L and 40 positions: 163.5789% net return, -9.2015% max
  drawdown, OOS/WF/stress PASS/PASS/PASS.
- The leveraged capacity result remains diagnostic-only and non-deployable.

## PA52 role decision

`pa52_helper_allowed=False`.

- EXIT_OVERLAY / ST_14_3 was harmful: 35.6681% return, -5.705% drawdown,
  18.5223% return preservation, and OOS/WF BLOCK/BLOCK.
- Confirmation, veto, and sizing-helper variants were no-ops.
- No role candidate is eligible.

## Arena governance

The expanded registry marks ST_14_3 unlevered capacity `RANK_READY_SHADOW`.
The baseline ranker still contains a legacy Supertrend needs-adapter row, so
this dossier records rank eligibility without claiming or manufacturing a
current rank. A later ranker integration may reconcile that state.

## Candidate status

| candidate_id | current_status | retained_role | primary_standalone_variant | primary_net_return_pct | primary_max_drawdown_pct | primary_oos_status | primary_walkforward_status | capacity_reference_variant | capacity_reference_net_return_pct | capacity_reference_max_drawdown_pct | capacity_reference_oos_status | capacity_reference_walkforward_status | standalone_retained | role_candidate_eligible | pa52_helper_allowed | arena_rank_eligible | currently_arena_ranked | promotion_eligible | tiny_paper_allowed | production_allowed | live_router_allowed | final_label | exact_next_task | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SUPERTREND_V2_STANDALONE_FAMILY | RANK_READY_SHADOW | STANDALONE_SHADOW_ONLY | ST_7_3 / NEXT_CLOSE | 187.7167 | -8.6276 | WATCH | WATCH | ST_14_3__C_CAP20L_MAX40_50K | 163.5789 | -9.2015 | PASS | PASS | True | False | False | True | False | False | False | False | False | SUPERTREND_RETAINED_STANDALONE_SHADOW_CANDIDATE_NO_PA52_ROLE | BUILD_NEXT_STRATEGY_ADAPTER_MACD_SMA200 | 2026-06-21T16:51:52 |

## Active blockers

| blocker_id | scope | severity | blocks | detail | required_resolution |
| --- | --- | --- | --- | --- | --- |
| ST7_OOS_WATCH | STANDALONE_ST7 | WATCH | PROMOTION | ST_7_3 standalone OOS status remains WATCH. | Fresh untouched OOS evidence. |
| ST7_WALKFORWARD_WATCH | STANDALONE_ST7 | WATCH | PROMOTION | ST_7_3 standalone walk-forward status remains WATCH. | Additional stable walk-forward windows without parameter tuning. |
| CURRENT_UNIVERSE_PIT_CAVEAT | STANDALONE_FAMILY | WATCH | PROMOTION | Capacity evidence carries a current-universe point-in-time caveat. | Point-in-time universe certification. |
| PA52_EXIT_OVERLAY_HARMFUL | PA52_HELPER | BLOCK | ROLE_CANDIDATE | ST_14_3 exit overlay preserved only 18.5223% of base return and failed OOS/WF. | None in this contract; tested role is rejected. |
| PA52_OTHER_ROLES_NO_OP | PA52_HELPER | BLOCK | ROLE_CANDIDATE | Confirmation, veto, and sizing roles made no causal trade changes. | None in this contract; no role evidence exists. |
| BASELINE_RANKER_REGISTRATION_PENDING | ARENA_REGISTRATION | WATCH | CURRENT_ARENA_RANK | Expanded registry is rank-ready, but the baseline ranker retains a legacy needs-adapter row. | Future ranker integration task; this recertification does not mutate the ranker. |
| DEPLOYMENT_AUTHORIZATION_ABSENT | ALL_SUPERTREND_USES | BLOCK | PROMOTION_TINY_PAPER_PRODUCTION_LIVE | No evidence source authorizes deployment. | Separate governed authorization after all evidence gates pass. |

## Exact next task

`BUILD_NEXT_STRATEGY_ADAPTER_MACD_SMA200`

## Hard warning

**Research-only. This does not authorize live trading, broker execution, tiny paper, production routing, or runtime mutation.**
