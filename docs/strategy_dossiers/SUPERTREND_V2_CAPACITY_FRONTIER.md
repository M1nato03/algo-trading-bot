# Supertrend v2 Capital-Capacity Frontier

Research-only capacity study. No live trading, broker call, order placement, production-state mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
- Final label: `SUPERTREND_V2_CAPACITY_FRONTIER_UNLEVERED_SHADOW_CANDIDATE`
- Best unlevered: `ST_14_3__C_CAP20L_MAX40_50K` at `163.5789%` net / `-9.2015%` DD
- Best leverage diagnostic: `ST_10_4__D_CAP10L_LEV3_0_MAX60` at `449.9117%` net
- Old Pool A verdict: `OLD_POOL_A_HIGHER_RETURN_SUPERTREND_BETTER_DRAWDOWN_EFFICIENCY`

## Why 400% Appeared
The original unconstrained diagnostic measured roughly 31L-33.5L exposure against 10L capital. Its return percentage therefore embedded approximately 3x exposure. The frontier separates position count, position notional, capital, and leverage explicitly.

## Was 400% Pure Leverage Artifact?
The 400% percentage return is not deployable at 10L without leverage. Higher unlevered capital can accept more signals and scale absolute profit, but return is divided by the larger capital base. Persistent positive unlevered returns indicate genuine trend edge; retaining approximately 400% on a 10L denominator requires leverage and remains non-deployable.

## Best Deployable Unlevered Candidate
| candidate_type | capacity_variant_id | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | turnover | cost_drag_pct | average_exposure_pct | max_exposure_pct | max_concurrent_positions | return_drawdown_score | supertrend_variant | capacity_group | research_capital | position_notional | max_positions_rule | exposure_multiple_cap | deployable_unlevered | leverage_diagnostic | drawdown_budget_band | promotion_eligible | oos_status | walkforward_status | selection_score | stress_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BEST_DEPLOYABLE_UNLEVERED | ST_14_3__C_CAP20L_MAX40_50K | 2020-01-01 | 2026-06-12 | 176.7357 | 169.4039 | 163.5789 | 16.2276 | -9.2015 | 1133 | 2266 | 43.8658 | 6.2396 | -31.3996 | 116834713.07 | 13.1567 | 75.2556 | 100.0 | 40 | 17.7775 | ST_14_3 | HIGHER_CAPITAL_UNLEVERED | 2000000.0 | 50000.0 | 40 | 1.0 | True | False | DD_LT_10 | False | PASS | PASS | 19.413289 | PASS |

## Best Higher-Capital Candidate
| capacity_variant_id | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | turnover | cost_drag_pct | average_exposure_pct | max_exposure_pct | max_concurrent_positions | return_drawdown_score | supertrend_variant | capacity_group | research_capital | position_notional | max_positions_rule | exposure_multiple_cap | deployable_unlevered | leverage_diagnostic | drawdown_budget_band | promotion_eligible | oos_status | walkforward_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ST_7_3__C_CAP15L_MAX30_50K | 2020-01-01 | 2026-06-11 | 196.5898 | 188.5551 | 182.1712 | 17.4713 | -11.5256 | 931 | 1862 | 44.4683 | 6.3348 | -27.8634 | 96048846.48 | 14.4186 | 79.5062 | 100.0 | 30 | 15.8058 | ST_7_3 | HIGHER_CAPITAL_UNLEVERED | 1500000.0 | 50000.0 | 30 | 1.0 | True | False | DD_10_TO_15 | False | PASS | PASS |

## Research-Only Leverage Diagnostic
| candidate_type | capacity_variant_id | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | turnover | cost_drag_pct | average_exposure_pct | max_exposure_pct | max_concurrent_positions | return_drawdown_score | supertrend_variant | capacity_group | research_capital | position_notional | max_positions_rule | exposure_multiple_cap | deployable_unlevered | leverage_diagnostic | drawdown_budget_band | promotion_eligible | oos_status | walkforward_status | selection_score | stress_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BEST_LEVERAGE_DIAGNOSTIC | ST_10_4__D_CAP10L_LEV3_0_MAX60 | 2020-01-01 | 2026-06-12 | 471.208 | 459.358 | 449.9117 | 30.2761 | -16.7453 | 899 | 1798 | 45.3838 | 10.4829 | -26.7857 | 94612080.05 | 21.2963 | 188.2309 | 300.0 | 60 | 26.8679 | ST_10_4 | LEVERAGE_DIAGNOSTIC | 1000000.0 | 50000.0 | 60 | 3.0 | False | True | DD_15_TO_20 | False | PASS | PASS |  | PASS |

## Exposure Audit
| capacity_variant_id | average_exposure_pct | max_exposure_pct | max_concurrent_positions | exposure_pass | max_exposure_exceeded | implied_leverage | capital_required | research_capital | reason_if_invalid | caveat | candidate_signal_count | accepted_trade_count | rejected_position_cap_count | rejected_exposure_cap_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ST_10_4__D_CAP10L_LEV3_0_MAX60 | 188.2309 | 300.0 | 60 | True | True | 3.0 | 3000000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 909 | 899 | 10 | 0 |
| ST_14_3__D_CAP10L_LEV3_0_MAX60 | 184.5954 | 300.0 | 60 | True | True | 3.0 | 3000000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 1386 | 1381 | 5 | 0 |
| ST_10_3__D_CAP10L_LEV3_0_MAX60 | 184.335 | 300.0 | 60 | True | True | 3.0 | 3000000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 1403 | 1401 | 2 | 0 |
| ST_7_3__D_CAP10L_LEV3_0_MAX60 | 182.8294 | 300.0 | 60 | True | True | 3.0 | 3000000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 1438 | 1432 | 6 | 0 |
| ST_7_3__D_CAP10L_LEV2_0_MAX40 | 147.7478 | 200.0 | 40 | True | True | 2.0 | 2000000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 1438 | 1159 | 279 | 0 |
| ST_10_3__D_CAP10L_LEV2_0_MAX40 | 148.5351 | 200.0 | 40 | True | True | 2.0 | 2000000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 1403 | 1146 | 257 | 0 |
| ST_14_3__D_CAP10L_LEV2_0_MAX40 | 150.5113 | 200.0 | 40 | True | True | 2.0 | 2000000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 1386 | 1133 | 253 | 0 |
| ST_10_4__D_CAP10L_LEV2_0_MAX40 | 147.4937 | 200.0 | 40 | True | True | 2.0 | 2000000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 909 | 720 | 189 | 0 |
| ST_10_3__D_CAP10L_LEV1_5_MAX30 | 119.2252 | 150.0 | 30 | True | True | 1.5 | 1500000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 1403 | 929 | 474 | 0 |
| ST_10_4__D_CAP10L_LEV1_5_MAX30 | 117.4216 | 150.0 | 30 | True | True | 1.5 | 1500000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 909 | 580 | 329 | 0 |
| ST_14_3__D_CAP10L_LEV1_5_MAX30 | 119.495 | 150.0 | 30 | True | True | 1.5 | 1500000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 1386 | 923 | 463 | 0 |
| ST_7_3__D_CAP10L_LEV1_5_MAX30 | 119.2593 | 150.0 | 30 | True | True | 1.5 | 1500000.0 | 1000000.0 | EXCEEDS_CASH_CAPITAL_LEVERAGE_DIAGNOSTIC_ONLY | RESEARCH_ONLY_LEVERAGE_DIAGNOSTIC_NOT_DEPLOYABLE | 1438 | 931 | 507 | 0 |
| ST_7_3__B_CAP10L_MAX30_EQUAL | 79.5062 | 100.0 | 30 | True | False | 1.0 | 1000000.0 | 1000000.0 |  |  | 1438 | 931 | 507 | 0 |
| ST_7_3__B_CAP10L_MAX40_EQUAL | 73.8739 | 100.0 | 40 | True | False | 1.0 | 1000000.0 | 1000000.0 |  |  | 1438 | 1159 | 279 | 0 |
| ST_7_3__A_CAP10L_MAX20_50K | 84.7615 | 100.0 | 20 | True | False | 1.0 | 1000000.0 | 1000000.0 |  |  | 1438 | 676 | 762 | 0 |
| ST_7_3__B_CAP10L_MAX60_EQUAL | 60.9431 | 100.0 | 60 | True | False | 1.0 | 1000000.0 | 1000000.0 |  |  | 1438 | 1432 | 6 | 0 |
| ST_7_3__C_CAP30L_MAX60_50K | 60.9431 | 100.0 | 60 | True | False | 1.0 | 3000000.0 | 3000000.0 |  |  | 1438 | 1432 | 6 | 0 |
| ST_7_3__C_CAP20L_MAX40_50K | 73.8739 | 100.0 | 40 | True | False | 1.0 | 2000000.0 | 2000000.0 |  |  | 1438 | 1159 | 279 | 0 |
| ST_7_3__C_CAP15L_MAX30_50K | 79.5062 | 100.0 | 30 | True | False | 1.0 | 1500000.0 | 1500000.0 |  |  | 1438 | 931 | 507 | 0 |
| ST_10_3__C_CAP15L_MAX30_50K | 79.4835 | 100.0 | 30 | True | False | 1.0 | 1500000.0 | 1500000.0 |  |  | 1403 | 929 | 474 | 0 |
| ST_10_3__C_CAP20L_MAX40_50K | 74.2676 | 100.0 | 40 | True | False | 1.0 | 2000000.0 | 2000000.0 |  |  | 1403 | 1146 | 257 | 0 |
| ST_10_3__B_CAP10L_MAX40_EQUAL | 74.2676 | 100.0 | 40 | True | False | 1.0 | 1000000.0 | 1000000.0 |  |  | 1403 | 1146 | 257 | 0 |
| ST_10_3__A_CAP10L_MAX20_50K | 84.5859 | 100.0 | 20 | True | False | 1.0 | 1000000.0 | 1000000.0 |  |  | 1403 | 676 | 727 | 0 |
| ST_10_3__B_CAP10L_MAX30_EQUAL | 79.4835 | 100.0 | 30 | True | False | 1.0 | 1000000.0 | 1000000.0 |  |  | 1403 | 929 | 474 | 0 |
| ST_10_4__B_CAP10L_MAX60_EQUAL | 62.7436 | 100.0 | 60 | True | False | 1.0 | 1000000.0 | 1000000.0 |  |  | 909 | 899 | 10 | 0 |

## Old Pool A Common-Period Comparison
| strategy_id | period_start | period_end | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | return_drawdown_score | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SUPERTREND_V2 | 2020-01-01 | 2026-04-30 | 167.8891 | 16.8524 | -9.2015 | 1084 | 18.2459 | Current verified delivery fees plus 10 bps; daily MTM; current-available universe. |
| OLD_POOL_A_CERTIFIED_ARCHIVE | 2020-01-01 | 2026-04-30 | 250.9821 | 21.9499 | -25.6246 | 751 | 9.7946 | Exact certified archived daily MTM replay; archived 0.15% friction, not current verified fee model; reference only. |

The comparison uses the exact overlapping dates and daily MTM curves. Old Pool A uses its certified archived 0.15% friction model, while Supertrend uses current verified delivery fees plus 10 bps, so it is fair on time and drawdown but not perfectly cost-model-identical.

## Can Drawdown Be Relaxed Safely?
Drawdown bands are descriptive, not permission. A higher-capital or resized unlevered configuration may accept more signals without leverage, but any relaxation still requires OOS/WF and stress not BLOCK. Leverage diagnostics cannot become deployable candidates.

## Standalone Arena and Future Role
The best unlevered candidate may remain standalone Arena-eligible if exposure, OOS/WF, and stress gates pass. The strongest interaction hypothesis remains Supertrend as a Price Action exit overlay.

## Why Promotion, Tiny Paper, and Live Remain Blocked
PIT universe membership, common cost-model parity, interaction proof, and live execution proof remain incomplete. All permissions remain false.

## Exact Next Task
`BUILD_STRATEGY_INTERACTION_ARENA_V0_1`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-19T04:46:06

## Strategy Interaction Arena v0.1
- Top individual: `SUPERTREND_ST_7_3`
- Top pair: `PAIR_ST50_OLD50`
- Top causal router: `ROUTER_RISK_ON_OFF`
- Top overall: `SUPERTREND_ST_7_3` at `65.2672`
- Final label: `STRATEGY_INTERACTION_ARENA_V0_1_WATCH`
- Promotion, tiny paper, production, and live routing remain blocked.
- Next task: `TEST_SUPERTREND_AS_PRICE_ACTION_FILTER_DEEP_DIVE`
