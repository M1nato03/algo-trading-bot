# Supertrend Arena Adapter v2

Research-only Supertrend adapter and role profiler. No live trading, broker call, order placement, production-state mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
- Final label: `SUPERTREND_V2_STANDALONE_SHADOW_CANDIDATE`
- Best standalone: `ST_7_3 / NEXT_CLOSE`
- Net return / max DD: `187.7167%` / `-8.6276%`
- OOS / WF / stress / fill realism: `WATCH / WATCH / PASS / PASS`
- Standalone Arena rank eligible: `True`

## Why Supertrend Was Retested
Legacy Supertrend evidence used simplified aggregate returns and sequence drawdown. V2 rebuilds fixed parameter variants on report-local daily OHLCV with next-bar fills, synchronized portfolio accounting, verified delivery costs, and 10 bps slippage.

The v2 portfolio is capital-constrained to at most 20 simultaneous INR 50,000 positions. Same-day capacity ties are resolved deterministically by symbol; rejected signals are not redeployed later.

## Best Standalone Result
| variant_id | fill_scenario | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | top_5_symbol_positive_pnl_share | top_5_trade_positive_pnl_share | best_year_positive_pnl_share | whipsaw_trade_pct | promotion_eligible | oos_status | walkforward_status | stress_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ST_7_3 | NEXT_CLOSE | 2020-01-01 | 2026-06-11 | 202.7056 | 194.6794 | 187.7167 | 17.8268 | -8.6276 | 676 | 1352 | 43.4911 | 5.9972 | -27.8634 | 14.9889 | 69627056.14 | 21.7577 | 32.2316 | 26.3259 | 36.2658 | 10.6509 | False | WATCH | WATCH | PASS |

## Full Standalone Grid
| variant_id | fill_scenario | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | top_5_symbol_positive_pnl_share | top_5_trade_positive_pnl_share | best_year_positive_pnl_share | whipsaw_trade_pct | promotion_eligible | oos_status | walkforward_status | stress_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ST_7_3 | NEXT_CLOSE | 2020-01-01 | 2026-06-11 | 202.7056 | 194.6794 | 187.7167 | 17.8268 | -8.6276 | 676 | 1352 | 43.4911 | 5.9972 | -27.8634 | 14.9889 | 69627056.14 | 21.7577 | 32.2316 | 26.3259 | 36.2658 | 10.6509 | False | WATCH | WATCH | PASS |
| ST_7_3 | NEXT_OPEN | 2020-01-01 | 2026-06-11 | 187.0074 | 179.2935 | 172.3465 | 16.8269 | -9.9996 | 676 | 1352 | 43.0473 | 5.5328 | -27.5862 | 14.6609 | 69470073.8 | 17.2353 | 31.7204 | 25.5689 | 36.0801 | 10.6509 | False | WATCH | WATCH | PASS |
| ST_14_3 | NEXT_CLOSE | 2020-01-01 | 2026-06-11 | 163.5055 | 155.5422 | 148.7187 | 15.1927 | -13.7647 | 666 | 1332 | 42.1922 | 4.9101 | -27.8634 | 14.7868 | 68235058.72 | 10.8044 | 27.082 | 23.1321 | 41.2019 | 12.4625 | False | WATCH | WATCH | PASS |
| ST_14_3 | NEXT_OPEN | 2020-01-01 | 2026-06-11 | 158.6788 | 151.1056 | 144.2869 | 14.8716 | -14.1215 | 666 | 1332 | 42.1922 | 4.7651 | -31.0016 | 14.3919 | 68186789.68 | 10.2176 | 27.1419 | 23.217 | 42.0559 | 12.4625 | False | WATCH | WATCH | PASS |
| ST_10_4 | NEXT_CLOSE | 2020-01-01 | 2026-06-12 | 147.8036 | 142.3672 | 137.9694 | 14.3988 | -10.6227 | 425 | 850 | 39.0588 | 6.9555 | -26.7857 | 9.8342 | 43978035.93 | 12.9882 | 30.8517 | 22.6726 | 36.1349 | 4.9412 | False | WATCH | WATCH | PASS |
| ST_10_4 | NEXT_OPEN | 2020-01-01 | 2026-06-12 | 146.3372 | 141.4577 | 137.0614 | 14.331 | -10.0865 | 425 | 850 | 38.5882 | 6.8865 | -29.3104 | 9.2759 | 43963371.24 | 13.5886 | 31.157 | 23.3694 | 37.0562 | 4.9412 | False | WATCH | WATCH | PASS |
| ST_10_3 | NEXT_CLOSE | 2020-01-01 | 2026-06-12 | 148.1955 | 139.6107 | 132.7025 | 14.0022 | -10.0486 | 676 | 1352 | 42.1598 | 4.3845 | -27.8634 | 15.493 | 69081957.05 | 13.2061 | 18.373 | 13.0106 | 31.3482 | 11.9822 | False | WATCH | WATCH | PASS |
| ST_21_3 | NEXT_CLOSE | 2020-01-01 | 2026-06-12 | 142.1816 | 134.2949 | 127.4727 | 13.6009 | -10.4386 | 668 | 1336 | 40.5689 | 4.2569 | -29.1764 | 14.7089 | 68221817.56 | 12.2117 | 20.2595 | 12.4789 | 26.5947 | 13.3234 | False | WATCH | WATCH | PASS |
| ST_10_2 | NEXT_CLOSE | 2020-01-01 | 2026-06-12 | 150.9803 | 135.1783 | 122.6674 | 13.2251 | -14.7278 | 1236 | 2472 | 42.7994 | 2.443 | -24.4041 | 28.313 | 125109803.8 | 8.329 | 23.9882 | 10.6172 | 20.4781 | 28.9644 | False | WATCH | WATCH | PASS |
| ST_10_3 | NEXT_OPEN | 2020-01-01 | 2026-06-12 | 134.9462 | 127.2863 | 120.3913 | 13.0448 | -10.8772 | 676 | 1352 | 41.4201 | 3.9925 | -31.0016 | 14.5548 | 68949463.44 | 11.0682 | 18.3207 | 13.3603 | 31.9374 | 11.9822 | False | WATCH | WATCH | PASS |
| ST_10_2 | NEXT_OPEN | 2020-01-01 | 2026-06-12 | 141.4771 | 127.581 | 115.0796 | 12.6177 | -14.8022 | 1236 | 2472 | 41.9903 | 2.2893 | -29.2092 | 26.3976 | 125014771.3 | 7.7745 | 24.0384 | 10.4664 | 21.1079 | 28.9644 | False | WATCH | WATCH | PASS |
| ST_21_3 | NEXT_OPEN | 2020-01-01 | 2026-06-12 | 125.4477 | 117.8867 | 111.0812 | 12.2903 | -10.6591 | 668 | 1336 | 41.1677 | 3.7559 | -47.1863 | 14.3665 | 68054477.4 | 10.4213 | 20.238 | 12.4831 | 27.1208 | 13.3234 | False | WATCH | WATCH | PASS |

## Role Profile
| role_id | role_hypothesis | evidence_from_standalone_result | evidence_from_OOS_WF | evidence_from_stress | expected_best_use | role_score_0_to_100 | role_status | exact_next_test | validation_scope |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EXIT_OVERLAY | Bearish flip may cap downside or truncate weak runners. | Best ST_7_3 NEXT_CLOSE: net 187.7167%, DD -8.6276%, whipsaw 10.65%. | OOS WATCH; walk-forward WATCH. | Stress PASS. | Test as Price Action exit overlay with unchanged entries. | 73.8 | PROMISING | Test as Price Action exit overlay with unchanged entries. | HYPOTHESIS_FROM_STANDALONE_DIAGNOSTICS_NOT_COMBINATION_PROOF |
| VETO_FILTER | Bearish/choppy state may veto low-quality long entries. | Best ST_7_3 NEXT_CLOSE: net 187.7167%, DD -8.6276%, whipsaw 10.65%. | OOS WATCH; walk-forward WATCH. | Stress PASS. | Test whether bearish state avoids Price Action losses. | 73.74 | PROMISING | Test whether bearish state avoids Price Action losses. | HYPOTHESIS_FROM_STANDALONE_DIAGNOSTICS_NOT_COMBINATION_PROOF |
| CONFIRMATION_FILTER | Bullish Supertrend state may confirm persistent breakouts. | Best ST_7_3 NEXT_CLOSE: net 187.7167%, DD -8.6276%, whipsaw 10.65%. | OOS WATCH; walk-forward WATCH. | Stress PASS. | Test as a causal Price Action entry confirmation. | 71.56 | PROMISING | Test as a causal Price Action entry confirmation. | HYPOTHESIS_FROM_STANDALONE_DIAGNOSTICS_NOT_COMBINATION_PROOF |
| SIZING_OR_REGIME_HELPER | Trend state may scale exposure without changing alpha. | Best ST_7_3 NEXT_CLOSE: net 187.7167%, DD -8.6276%, whipsaw 10.65%. | OOS WATCH; walk-forward WATCH. | Stress PASS. | Test full/half size by Supertrend state. | 70.0 | PROMISING | Test full/half size by Supertrend state. | HYPOTHESIS_FROM_STANDALONE_DIAGNOSTICS_NOT_COMBINATION_PROOF |
| STANDALONE_ALPHA | Standalone flip-to-flip trend strategy. | Best ST_7_3 NEXT_CLOSE: net 187.7167%, DD -8.6276%, whipsaw 10.65%. | OOS WATCH; walk-forward WATCH. | Stress PASS. | Arena standalone ranking if net/DD and OOS/WF survive. | 65.8 | WATCH | Arena standalone ranking if net/DD and OOS/WF survive. | HYPOTHESIS_FROM_STANDALONE_DIAGNOSTICS_NOT_COMBINATION_PROOF |

## Best-Suited Role
The leading role hypothesis is `EXIT_OVERLAY` with status `PROMISING`. This is an inferred interaction hypothesis, not proof that combining Supertrend with Price Action improves results.

## Arena and Interaction Decision
Standalone Supertrend earns Arena ranking only if its net return is positive, drawdown acceptable, and OOS/WF/stress are not BLOCK. Interaction testing is appropriate when a filter, veto, exit, or sizing role is at least WATCH even if standalone alpha is weak.

## Why Promotion, Tiny Paper, and Live Remain Blocked
The universe is current-available rather than PIT-certified; role hypotheses have not been tested in combination; and no live execution proof exists. All permissions remain false.

## Source Inventory
| source_name | path | exists | row_count | usable | caveat |
| --- | --- | --- | --- | --- | --- |
| prior_supertrend_script | research/supertrend_strategy_experiment.py | True | 1 | True | SIMPLIFIED_LEGACY_METRICS_CONTEXT_ONLY |
| prior_supertrend_summary | reports/supertrend_experiments/supertrend_summary.csv | True | 10 | True | SIMPLIFIED_LEGACY_METRICS_CONTEXT_ONLY |
| prior_supertrend_trades | reports/supertrend_experiments/supertrend_trades.csv | True | 14909 | True | SIMPLIFIED_LEGACY_METRICS_CONTEXT_ONLY |
| snapshot_ohlcv | reports/research_snapshots/v0_8_market_data_refresh/data_cache | True | 72 | True | REPORT_LOCAL_VALIDATED_SNAPSHOT_PRIMARY; CURRENT_AVAILABLE_UNIVERSE_NOT_PIT_CERTIFIED |
| extended_ohlcv | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv | True | 52 | True | REPORT_LOCAL_EXTENSION_ONLY; NOT_ROOT_DATA_CACHE |
| universal_cost_model | research/universal_child_order_execution_ledger.py | True | 1 | True |  |
| arena_registry | reports/strategy_arena/strategy_arena_candidate_registry.csv | True | 8 | True |  |
| arena_rankings | reports/strategy_arena/strategy_arena_baseline_rankings.csv | True | 11 | True |  |

## Exact Next Task
`BUILD_STRATEGY_INTERACTION_ARENA_V0_1`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-19T04:11:21

## Supertrend v2 Capacity Frontier
- Best unlevered: `ST_14_3__C_CAP20L_MAX40_50K` at `163.5789%` net / `-9.2015%` DD
- Best leverage diagnostic: `ST_10_4__D_CAP10L_LEV3_0_MAX60` at `449.9117%` net; not deployable.
- Old Pool A common-period verdict: `OLD_POOL_A_HIGHER_RETURN_SUPERTREND_BETTER_DRAWDOWN_EFFICIENCY`
- Final label: `SUPERTREND_V2_CAPACITY_FRONTIER_UNLEVERED_SHADOW_CANDIDATE`
- Promotion, tiny paper, production, and live routing remain blocked.
- Next task: `BUILD_STRATEGY_INTERACTION_ARENA_V0_1`

## Strategy Interaction Arena v0.1
- Top individual: `SUPERTREND_ST_7_3`
- Top pair: `PAIR_ST50_OLD50`
- Top causal router: `ROUTER_RISK_ON_OFF`
- Top overall: `SUPERTREND_ST_7_3` at `65.2672`
- Final label: `STRATEGY_INTERACTION_ARENA_V0_1_WATCH`
- Promotion, tiny paper, production, and live routing remain blocked.
- Next task: `TEST_SUPERTREND_AS_PRICE_ACTION_FILTER_DEEP_DIVE`
