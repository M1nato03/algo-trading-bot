# Price Action 52W Delayed-Close Validation

Research-only focused validation for `VOL_TOP25_SKIP` with `NEXT_CLOSE_DELAYED` fills. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final delayed-close label: `PRICE_ACTION_52W_DELAYED_CLOSE_WATCH_CANDIDATE`
- Delayed close main candidate allowed: `True`
- Full-sample net return: `1004.338%`
- Full-sample max drawdown: `-30.6668%`
- OOS status: `WATCH`
- Walk-forward status: `WATCH`
- Concentration status: `WATCH`
- Stress status: `WATCH`
- Leakage status: `PASS`
- Arena rank eligible: `True`
- Promotion eligible: `False`
- Exact next task: `UPDATE_ARENA_RANKER_WITH_DELAYED_CLOSE_PRICE_ACTION`

## Why Delayed Close Was Tested
The delayed-close scenario produced the strongest return/drawdown profile after the report-local OHLC horizon extension resolved all 52 end-of-sample missing fills. This validation changes only the fill assumption; alpha, volatility filter, event dates, exits, sizing, universe, fees, and slippage remain fixed.

## Full-Sample Performance
| strategy_id | variant_id | fill_scenario | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | missing_fill_count | leakage_status | promotion_eligible |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W_DELAYED_CLOSE | VOL_TOP25_SKIP | NEXT_CLOSE_DELAYED | 2020-01-07 | 2026-06-15 | 1009.6579 | 1006.7877 | 1004.338 | 45.2298 | -30.6668 | 144 | 288 | 41.6667 | 140.2303 | -27.6923 | 5.3198 | 24496579.02 | 32.75 | 0 | PASS | False |

## Fill Comparison
| start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | fill_scenario | status | fill_slippage_or_gap_drag_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2020-01-06 | 2026-06-12 | 981.8953 | 979.0539 | 976.632 | 44.7031 | -31.7092 | 144 | 288 | 37.5 | 136.3743 | -26.3321 | 5.2633 | 24218952.64 | 30.7996 | CLOSE_BASELINE | PASS | 0.0 |
| 2020-01-06 | 2026-06-12 | 974.9334 | 972.0992 | 969.6843 | 44.5575 | -32.219 | 144 | 288 | 38.1944 | 135.4074 | -17.4691 | 5.2491 | 24149333.78 | 30.0967 | NEXT_OPEN | PASS | -0.1683 |
| 2020-01-06 | 2026-06-12 | 974.9334 | 972.0992 | 969.6843 | 44.5575 | -32.219 | 144 | 288 | 38.1944 | 135.4074 | -17.4691 | 5.2491 | 24149333.78 | 30.0967 | GAP_RISK_PROXY | PASS | -0.1683 |
| 2020-01-06 | 2026-06-12 | 945.0646 | 942.2615 | 939.8764 | 43.9237 | -38.6165 | 144 | 288 | 37.5 | 131.259 | -26.3321 | 5.1882 | 23850646.02 | 24.3387 | WORSE_OF_OPEN_CLOSE | WATCH | 0.0 |
| 2020-01-07 | 2026-06-15 | 1009.6579 | 1006.7877 | 1004.338 | 45.2298 | -30.6668 | 144 | 288 | 41.6667 | 140.2303 | -27.6923 | 5.3198 | 24496579.02 | 32.75 | NEXT_CLOSE_DELAYED | PASS | 0.0 |

## OOS Performance
| window_id | is_oos | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | profitable_window | status | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OOS_2022 | True | 2022-01-01 | 2022-12-31 | 73.6615 | 73.4079 | 73.1943 | 73.5212 | -3.4552 | 14 | 28 | 21.4286 | 105.2308 | -16.8729 | 0.4673 | 2136615.59 | 21.1839 | True | PASS | Fixed-rule annual OOS window; no parameter selection. |
| OOS_2023 | True | 2023-01-01 | 2023-12-31 | 97.888 | 97.4067 | 97.0088 | 97.4681 | -3.454 | 30 | 60 | 56.6667 | 65.2587 | -8.3644 | 0.8792 | 3978880.02 | 28.0858 | True | PASS | Fixed-rule annual OOS window; no parameter selection. |
| OOS_2024 | True | 2024-01-01 | 2024-12-31 | 4.0859 | 4.0057 | 3.9416 | 3.9444 | -0.8271 | 6 | 12 | 33.3333 | 13.6197 | -7.0538 | 0.1443 | 640859.02 | 4.7656 | True | PASS | Fixed-rule annual OOS window; no parameter selection. |
| OOS_2025 | True | 2025-01-01 | 2025-12-31 | 0.0098 | -0.0661 | -0.1262 | -0.1266 | -0.9911 | 6 | 12 | 33.3333 | 0.0327 | -5.5748 | 0.136 | 600098.18 | -0.1273 | False | BLOCK | Fixed-rule annual OOS window; no parameter selection. |
| OOS_2026 | True | 2026-01-01 | 2026-06-16 | -0.138 | -0.1506 | -0.1604 | -0.3526 | -0.1495 | 1 | 2 | 0.0 | -2.7609 | -2.7609 | 0.0224 | 98619.56 | -1.073 | False | BLOCK | Fixed-rule annual OOS window; no parameter selection. |

## Walk-Forward Performance
| window_id | train_context_start | train_context_end | test_start | test_end | net_return_fees_slippage_pct | max_drawdown_pct | trade_count | status | rule_changed | parameters_optimized | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF_2022 | 2020-01-01 | 2021-12-31 | 2022-01-01 | 2022-12-31 | 73.1943 | -3.4552 | 14 | PASS | False | False | Training context is informational only; rules and parameters remain fixed. |
| WF_2023 | 2020-01-01 | 2022-12-31 | 2023-01-01 | 2023-12-31 | 97.0088 | -3.454 | 30 | PASS | False | False | Training context is informational only; rules and parameters remain fixed. |
| WF_2024 | 2020-01-01 | 2023-12-31 | 2024-01-01 | 2024-12-31 | 3.9416 | -0.8271 | 6 | PASS | False | False | Training context is informational only; rules and parameters remain fixed. |
| WF_2025 | 2020-01-01 | 2024-12-31 | 2025-01-01 | 2025-12-31 | -0.1262 | -0.9911 | 6 | BLOCK | False | False | Training context is informational only; rules and parameters remain fixed. |
| WF_2026 | 2020-01-01 | 2025-12-31 | 2026-01-01 | 2026-06-16 | -0.1604 | -0.1495 | 1 | BLOCK | False | False | Training context is informational only; rules and parameters remain fixed. |

## Stress Summary
| stress_category | stress_case | net_return_pct | max_drawdown_pct | status | caveat |
| --- | --- | --- | --- | --- | --- |
| TOP_TRADE_REMOVAL | REMOVE_TOP_1_WINNING_TRADES | 744.1176 | -30.6559 | PASS | Winning trades removed without retuning. |
| TOP_TRADE_REMOVAL | REMOVE_TOP_3_WINNING_TRADES | 511.2982 | -30.634 | PASS | Winning trades removed without retuning. |
| TOP_TRADE_REMOVAL | REMOVE_TOP_5_WINNING_TRADES | 410.5223 | -30.6121 | PASS | Winning trades removed without retuning. |
| TOP_TRADE_REMOVAL | REMOVE_TOP_10_WINNING_TRADES | 269.9108 | -30.5574 | WATCH | Winning trades removed without retuning. |
| TOP_YEAR_REMOVAL | REMOVE_BEST_YEAR | 392.2457 | -19.738 | WATCH | Removed calendar year 2021. |
| TOP_YEAR_REMOVAL | REMOVE_2020 | 785.9505 | -19.8494 | PASS | Removed calendar year 2020. |
| TOP_YEAR_REMOVAL | REMOVE_2021 | 392.2457 | -19.738 | WATCH | Removed calendar year 2021. |
| TOP_YEAR_REMOVAL | REMOVE_2022 | 931.1438 | -27.2007 | PASS | Removed calendar year 2022. |
| TOP_YEAR_REMOVAL | REMOVE_2023 | 907.3292 | -27.2018 | PASS | Removed calendar year 2023. |
| TOP_YEAR_REMOVAL | REMOVE_2024 | 1000.3964 | -29.8288 | PASS | Removed calendar year 2024. |
| TOP_YEAR_REMOVAL | REMOVE_2025 | 1004.4642 | -29.6648 | PASS | Removed calendar year 2025. |
| TOP_YEAR_REMOVAL | REMOVE_2026 | 1004.4985 | -30.5064 | PASS | Removed calendar year 2026. |
| SLIPPAGE_SENSITIVITY | SLIPPAGE_10BPS | 1004.338 | -30.6668 | PASS | Verified fees retained; slippage assumption changed only. |
| SLIPPAGE_SENSITIVITY | SLIPPAGE_20BPS | 1001.8884 | -31.8154 | PASS | Verified fees retained; slippage assumption changed only. |
| SLIPPAGE_SENSITIVITY | SLIPPAGE_30BPS | 999.4387 | -32.9642 | PASS | Verified fees retained; slippage assumption changed only. |
| SLIPPAGE_SENSITIVITY | SLIPPAGE_50BPS | 994.5394 | -35.262 | PASS | Verified fees retained; slippage assumption changed only. |
| FILL_COMPARISON | CLOSE_BASELINE | 976.632 | -31.7092 | PASS | Same selected candidate under fixed alternate fill assumption. |
| FILL_COMPARISON | NEXT_OPEN | 969.6843 | -32.219 | PASS | Same selected candidate under fixed alternate fill assumption. |
| FILL_COMPARISON | WORSE_OF_OPEN_CLOSE | 939.8764 | -38.6165 | WATCH | Same selected candidate under fixed alternate fill assumption. |
| FILL_COMPARISON | NEXT_CLOSE_DELAYED | 1004.338 | -30.6668 | PASS | Same selected candidate under fixed alternate fill assumption. |

## Concentration Summary
| stress_case | removed_symbol_count | removed_symbols | top_5_symbols_profit_share | top_10_symbols_profit_share | net_return_after_removal | max_drawdown_pct | concentration_case_status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SYMBOL_PROFIT_SHARE | 0 |  | 0.582 | 0.7188 | 1004.338 | -30.6668 | WATCH |
| REMOVE_TOP_1_SYMBOLS_BY_GROSS_PNL | 1 | BSE | 0.582 | 0.7188 | 744.2456 | -30.5279 | PASS |
| REMOVE_TOP_3_SYMBOLS_BY_GROSS_PNL | 3 | BSE;APARINDS;MAZDOCK | 0.582 | 0.7188 | 512.2908 | -29.6413 | PASS |
| REMOVE_TOP_5_SYMBOLS_BY_GROSS_PNL | 5 | BSE;APARINDS;MAZDOCK;DIXON;ADANIENT | 0.582 | 0.7188 | 413.0956 | -28.0386 | WATCH |

## Rule Contract
| rule_name | rule_value | tunable | leakage_control |
| --- | --- | --- | --- |
| strategy_id | PRICE_ACTION_BREAKOUT_52W_DELAYED_CLOSE | False | Research-only identifier. |
| variant_id | VOL_TOP25_SKIP | False | Fixed selected frontier variant. |
| entry_rule | Close breaks prior 252-trading-day high; threshold excludes current day. | False | No current-day threshold leakage. |
| volatility_filter | Skip entries when NIFTY 20-day realized volatility is above the rolling top-25% threshold. | False | Fixed VOL_TOP25_SKIP filter; no retuning. |
| fill_assumption | Execute entry and exit on next available close after the recorded event date. | False | Uses strictly later symbol row. |
| exit_rule | Same exit event dates/reasons as selected VOL_TOP25_SKIP overlay ledger. | False | No exit optimization. |
| sizing_rule | Fixed trade notional 50000.00. | False | No compounding or sizing search. |
| cost_model | Verified Zerodha equity-delivery fee model. | False | Uses existing child-order cost implementation. |
| slippage_bps | 10 | False | Assumption-only slippage retained. |
| universe | Same selected Price Action 52W snapshot universe. | False | No universe optimization. |
| leakage_control | Fixed rule, strictly next-row close, no parameter search, report-local extended OHLCV only. | False | Future bars determine fills only after event dates. |

## Source Inventory
| source_name | path | exists | row_count | latest_data_date | usable | caveat |
| --- | --- | --- | --- | --- | --- | --- |
| fill_realism_after_data_upgrade | reports/strategy_arena/price_action_breakout_52w_data_upgrade/price_action_52w_fill_realism_after_data_upgrade.csv | True | 5 | 2026-06-15 | True |  |
| delayed_close_after_data_upgrade | reports/strategy_arena/price_action_breakout_52w_data_upgrade/price_action_52w_delayed_close_after_data_upgrade.csv | True | 1 |  | True |  |
| overlay_trade_ledger | reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_trade_ledger.csv | True | 3246 | 2026-04-22 | True |  |
| overlay_readiness | reports/strategy_arena/price_action_breakout_52w_risk_overlay/price_action_52w_overlay_readiness.csv | True | 1 |  | True |  |
| arena_recertification_status | reports/strategy_arena/price_action_breakout_52w_recertification/price_action_52w_arena_candidate_status.csv | True | 1 |  | True |  |
| validated_snapshot_cache | reports/research_snapshots/v0_8_market_data_refresh/data_cache | True | 72 | 2026-06-12 | True | Validated snapshot plus report-local extension only; root data_cache not used. |
| report_local_extended_ohlcv | reports/strategy_arena/price_action_breakout_52w_data_upgrade/extended_ohlcv | True | 52 | 2026-06-16 | True | Validated snapshot plus report-local extension only; root data_cache not used. |
| data_vendor_upgrade_script | research/price_action_52w_data_vendor_ohlc_upgrade.py | True | 0 |  | True |  |
| fill_realism_script | research/price_action_52w_fill_realism_data_upgrade.py | True | 0 |  | True |  |
| risk_overlay_script | research/price_action_52w_risk_overlay_experiment.py | True | 0 |  | True |  |
| universal_child_order_ledger | research/universal_child_order_execution_ledger.py | True | 0 |  | True |  |

## Interpretation
Delayed close becomes the main shadow research fill scenario only when OOS, walk-forward, stress, concentration, leakage, full-sample return, and the `-32%` drawdown threshold all remain acceptable. Promotion remains disabled because this is a research fill proxy using report-local extended market data, not live execution proof or production governance approval.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-18T16:24:59

## Post-Sizing Arena Recertification
- Main shadow candidate: `PRICE_ACTION_BREAKOUT_52W / VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED / D_NIFTY_HALF_BELOW200`
- Return / max DD: `975.1628%` / `-30.4032%`
- OOS / WF / stress / concentration: `WATCH / PASS / PASS / WATCH`
- Final label: `PRICE_ACTION_52W_POST_SIZING_SHADOW_ARENA_CHAMPION_WATCH`
- Promotion, tiny paper, production, and live routing remain blocked.
- Next task: `UPDATE_ARENA_RANKER_WITH_POST_SIZING_PRICE_ACTION`

## Price Action 52W Variant Family Router
- Best low-risk variant: `RISK::ATR2`.
- Best causal router: `ROUTER_C_RISK_ON_OFF`.
- Final label: `PRICE_ACTION_52W_VARIANT_ROUTER_WATCH`.
- Next task: `RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS_AFTER_VARIANT_ROUTER`.
- Promotion, tiny paper, production, and live routing remain disabled.
