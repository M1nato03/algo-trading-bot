# MACD + SMA200 Arena Registration Recertification

## Verdict

`MACD_SMA200_REGISTERED_STANDALONE_SHADOW_CANDIDATE_WATCH`

MACD + SMA200 is registered as an eligible, currently unranked standalone
shadow candidate. It is not promoted and receives no tiny-paper, production,
or live authorization.

## Selected candidate

| strategy_id | candidate_status | best_variant | best_fill_scenario | net_return_fees_slippage_pct | max_drawdown_pct | OOS_status | WF_status | stress_status | concentration_status | fill_realism_status | best_role | best_role_status | arena_rank_eligible | currently_arena_ranked | promotion_eligible | tiny_paper_allowed | production_allowed | live_router_allowed | final_label | exact_next_task | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MACD_SMA200_TREND | STANDALONE_SHADOW_CANDIDATE | E3_HIST_POSITIVE_STOCK_SMA200__X4_ATR_TRAILING_STOP | NEXT_CLOSE | 166.6085 | -11.3618 | WATCH | WATCH | PASS | PASS | PASS | STANDALONE_ALPHA | PROMISING | True | False | False | False | False | False | MACD_SMA200_REGISTERED_STANDALONE_SHADOW_CANDIDATE_WATCH | BUILD_ARENA_CANDIDATE_REGISTRY_REFRESH | 2026-06-21T17:41:20 |

## Why registration is supported

| evidence_id | status | evidence | source_path | governance_effect |
| --- | --- | --- | --- | --- |
| ADAPTER_VERDICT | PASS_REGISTER | label=MACD_SMA200_STANDALONE_SHADOW_CANDIDATE; rank_eligible=True. | reports/strategy_arena/macd_sma200_adapter/macd_sma200_arena_readiness.csv | Register standalone shadow candidate. |
| SELECTED_PERFORMANCE | PASS | net=166.6085%; DD=-11.3618%; CAGR=16.4038%; trades=691; score=14.6639. | reports/strategy_arena/macd_sma200_adapter/macd_sma200_performance_summary.csv | Supports research ranking eligibility. |
| SYMBOL_LEVEL_COST_RECONCILIATION | PASS | 691 trades reconcile to 1382 child orders; two orders per trade; verified fees plus 10 bps slippage. | reports/strategy_arena/macd_sma200_adapter/macd_sma200_trade_ledger.csv;reports/strategy_arena/macd_sma200_adapter/macd_sma200_child_order_ledger.csv | Closes prior ledger and cost-proof blocker. |
| OOS_WINDOWS | WATCH | OOS_2022=-2.4075%/WATCH; OOS_2023=60.527%/PASS; OOS_2024=17.9547%/PASS; OOS_2025=10.6429%/PASS; OOS_2026=3.0237%/PASS | reports/strategy_arena/macd_sma200_adapter/macd_sma200_oos_performance.csv | Allow shadow registration; block promotion. |
| WALKFORWARD | WATCH | Five fixed-rule annual windows; aggregate status WATCH and none BLOCK. | reports/strategy_arena/macd_sma200_adapter/macd_sma200_walkforward_summary.csv | Allow shadow registration; retain stability caveat. |
| STRESS_AND_CONCENTRATION | PASS | SLIPPAGE_50BPS=138.2422%/PASS; REMOVE_TOP_5_WINNING_TRADES=112.2645%/PASS; REMOVE_BEST_YEAR=104.9511%/PASS; SYMBOL_CONCENTRATION=166.6085%/PASS | reports/strategy_arena/macd_sma200_adapter/macd_sma200_stress_summary.csv | Supports standalone shadow eligibility. |
| ROLE_PROFILE | PROMISING | best_role=STANDALONE_ALPHA; score=87.41; role evidence is hypothesis-only. | reports/strategy_arena/macd_sma200_adapter/macd_sma200_role_profile.csv | Register standalone role only; do not enable interactions. |
| ARENA_BENCHMARK | REFERENCE_ONLY | PA52 remains Arena rank 1; MACD registration does not alter existing ranks. | reports/strategy_arena/strategy_arena_baseline_rankings.csv | MACD is eligible but remains unranked pending registry/ranker refresh. |

## Caveats and blockers

| blocker_id | scope | severity | blocks | detail | required_resolution |
| --- | --- | --- | --- | --- | --- |
| OOS_WATCH | MACD_STANDALONE | WATCH | PROMOTION | Aggregate OOS is WATCH; 2022 returned -2.4075%. | Additional untouched OOS evidence without rule changes. |
| WALKFORWARD_WATCH | MACD_STANDALONE | WATCH | PROMOTION | Fixed-rule walk-forward aggregate remains WATCH. | More stable forward windows without parameter tuning. |
| CURRENT_UNIVERSE_PIT_CAVEAT | DATA_GOVERNANCE | WATCH | PROMOTION | Available-universe OHLCV is validated but membership is not PIT-certified. | Point-in-time universe and corporate-action certification. |
| REGISTRY_REFRESH_PENDING | ARENA_REGISTRATION | WATCH | CURRENT_ARENA_RANK | The existing registry still records the pre-adapter NEEDS_LEDGER_ADAPTER state. | BUILD_ARENA_CANDIDATE_REGISTRY_REFRESH |
| RANKER_REGISTRATION_PENDING | ARENA_RANKER | WATCH | CURRENT_ARENA_RANK | MACD/SMA200 is not yet represented in baseline ranker outputs. | Consume the refreshed registry through a governed ranker update. |
| ROLE_INTERACTION_UNPROVEN | NON_STANDALONE_ROLES | BLOCK | CONFIRMATION_VETO_EXIT_REGIME_USE | Role profile scores are hypotheses, not causal combination tests. | Separate role-test contract if prioritized. |
| DEPLOYMENT_AUTHORIZATION_ABSENT | ALL_MACD_USES | BLOCK | PROMOTION_TINY_PAPER_PRODUCTION_LIVE | No evidence grants deployment authority. | Separate governed authorization after all blockers clear. |

The principal research caveats are OOS WATCH, walk-forward WATCH, the
current-universe PIT limitation, and pending registry/ranker integration.

## Exact next task

`BUILD_ARENA_CANDIDATE_REGISTRY_REFRESH`

## Hard warning

**Research-only. This registration does not authorize live trading, broker execution, tiny paper, production routing, or runtime mutation.**
