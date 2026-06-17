# Price Action 52W Robustness Stress Tests

Research-only robustness stress-test task. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final stress label: `PRICE_ACTION_52W_STRESS_BLOCKED`
- Arena rank eligible after stress: `False`
- Promotion eligible: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `BUILD_PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT`

## Robustness Scorecard
| stress_category | status | key_metric | caveat | action_needed |
| --- | --- | --- | --- | --- |
| TOP_TRADE_REMOVAL | WATCH | Top-5 removal net 418.1103% | Tests lucky-trade dependence. | Review top-trade contribution. |
| TOP_YEAR_REMOVAL | WATCH | Best-year removal net 385.7832% | Tests year concentration. | Validate across more regimes. |
| COST_SENSITIVITY | PASS | 50 bps slippage net 977.5210% | Tests friction risk. | Keep costs conservative. |
| SLIPPAGE_SENSITIVITY | PASS | 50 bps slippage net 977.5210% | Assumption-only slippage check. | Retest with liquidity data. |
| FILL_TIMING | BLOCK | Worst fill net -36.5703% | Tests fill realism. | Investigate execution timing. |
| SYMBOL_CONCENTRATION | WATCH | Top-5 symbol profit share 56.56% | Tests symbol dependence. | Stress universe/PIT evidence. |
| DRAWDOWN | BLOCK | Worst stress drawdown -45.8615% | Tests drawdown tolerance. | Risk overlay required if WATCH/BLOCK. |

## Top-Trade Removal Stress
| stress_case | removed_trade_count | net_return_fees_slippage_pct_after_removal | return_drop_pct_points | CAGR | max_drawdown_pct | trade_count_remaining | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REMOVE_TOP_1_WINNING_TRADES | 1 | 734.5952 | 253.5415 | 39.0855 | -37.9199 | 165 | PASS |
| REMOVE_TOP_3_WINNING_TRADES | 3 | 514.7431 | 473.3936 | 32.628 | -37.898 | 163 | PASS |
| REMOVE_TOP_5_WINNING_TRADES | 5 | 418.1103 | 570.0264 | 29.1477 | -37.8761 | 161 | PASS |
| REMOVE_TOP_10_WINNING_TRADES | 10 | 277.2022 | 710.9345 | 22.9285 | -37.8214 | 156 | WATCH |

## Top-Year Removal Stress
| stress_case | removed_year | net_return_after_removing_year | return_drop_pct_points | max_drawdown_pct | remaining_profitable_years | status |
| --- | --- | --- | --- | --- | --- | --- |
| REMOVE_BEST_YEAR | 2021 | 385.7832 | 602.3535 | -24.7488 | 5 | WATCH |
| REMOVE_2020 | 2020 | 770.5273 | 217.6094 | -27.3683 | 5 | PASS |
| REMOVE_2021 | 2021 | 385.7832 | 602.3535 | -24.7488 | 5 | WATCH |
| REMOVE_2022 | 2022 | 917.3971 | 70.7396 | -33.0277 | 5 | PASS |
| REMOVE_2023 | 2023 | 897.238 | 90.8987 | -31.517 | 5 | PASS |
| REMOVE_2024 | 2024 | 982.3525 | 5.7842 | -36.1818 | 5 | PASS |
| REMOVE_2025 | 2025 | 987.1961 | 0.9406 | -36.9048 | 5 | PASS |
| REMOVE_2026 | 2026 | 988.3257 | -0.189 | -37.8254 | 6 | PASS |

## Cost Sensitivity Stress
| stress_case | slippage_bps | fee_multiplier | net_return_pct | CAGR | max_drawdown_pct | cost_drag_pct | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BASELINE_FEES_PLUS_10BPS | 10.0 | 1.0 | 988.1367 | 44.9425 | -37.9308 | 5.7863 | PASS |
| SLIPPAGE_20BPS | 20.0 | 1.0 | 985.4827 | 44.8874 | -39.268 | 8.4402 | PASS |
| SLIPPAGE_30BPS | 30.0 | 1.0 | 982.8288 | 44.8323 | -40.6053 | 11.0941 | PASS |
| SLIPPAGE_50BPS | 50.0 | 1.0 | 977.521 | 44.7217 | -43.2804 | 16.402 | PASS |
| DOUBLE_VERIFIED_FEES_10BPS | 10.0 | 2.0 | 985.0043 | 44.8775 | -39.6093 | 8.9186 | PASS |

## Slippage Sensitivity Stress
| stress_case | slippage_bps | net_return_pct | CAGR | max_drawdown_pct | cost_drag_pct | status |
| --- | --- | --- | --- | --- | --- | --- |
| SLIPPAGE_10BPS | 10.0 | 988.1367 | 44.9425 | -37.9308 | 5.7863 | PASS |
| SLIPPAGE_20BPS | 20.0 | 985.4827 | 44.8874 | -39.268 | 8.4402 | PASS |
| SLIPPAGE_30BPS | 30.0 | 982.8288 | 44.8323 | -40.6053 | 11.0941 | PASS |
| SLIPPAGE_50BPS | 50.0 | 977.521 | 44.7217 | -43.2804 | 16.402 | PASS |

## Fill Timing Stress
| stress_case | fill_status | net_return_pct | CAGR | max_drawdown_pct | trade_count | status |
| --- | --- | --- | --- | --- | --- | --- |
| EXISTING_NEXT_CLOSE | OK | 988.1367 | 44.9425 | -37.9308 | 166 | PASS |
| SAME_DATE_OPEN | OK | 981.5904 | 44.8065 | -38.1509 | 166 | PASS |
| ONE_BAR_DELAYED_CLOSE | BLOCKED_MISSING_OHLC_FIELDS | -36.5703 | -7.0421 | -36.5633 | 109 | BLOCK |
| WORSE_OF_OPEN_CLOSE | OK | 949.4906 | 44.1298 | -45.8615 | 166 | PASS |

## Symbol Concentration Stress
| stress_case | removed_symbol_count | removed_symbols | top_5_symbols_profit_share | top_10_symbols_profit_share | net_return_after_removal | max_drawdown_pct | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SYMBOL_PROFIT_SHARE | 0 |  | 0.5656 | 0.7043 | 988.1367 | -37.9308 | WATCH |
| REMOVE_TOP_1_SYMBOLS_BY_GROSS_PNL | 1 | BSE | 0.5656 | 0.7043 | 734.8566 | -37.6585 | PASS |
| REMOVE_TOP_3_SYMBOLS_BY_GROSS_PNL | 3 | BSE;APARINDS;MAZDOCK | 0.5656 | 0.7043 | 515.5565 | -37.0845 | PASS |
| REMOVE_TOP_5_SYMBOLS_BY_GROSS_PNL | 5 | BSE;APARINDS;MAZDOCK;DIXON;ADANIENT | 0.5656 | 0.7043 | 419.8973 | -36.0889 | WATCH |

## Drawdown Stress Summary
| original_max_dd | oos_worst_window_dd | worst_stress_dd | breaches_minus_35 | breaches_minus_40 | breaches_minus_45 | drawdown_status | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| -37.9308 | -13.171 | -45.8615 | True | True | True | BLOCK | Full adapter drawdown remains a risk even when annual OOS reset-window drawdowns are milder. |

## Interpretation
Price Action 52W remains a serious shadow research candidate if rank eligibility is retained, but promotion remains disabled. Concentration and drawdown stress results must be resolved before any tiny-paper or production discussion.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-17T21:07:43

## Price Action 52W Risk Overlay Update
- Final overlay label: `PRICE_ACTION_52W_VALIDATION_FIRST_FRONTIER_SHADOW_CANDIDATE`
- Previous conservative selected candidate: `COMBO_ATR3_PARTIAL25`
- Selected frontier candidate variant: `VOL_TOP25_SKIP`
- Selected frontier return/DD: `976.632%` / `-31.7092%`
- Selected frontier OOS/WF status: `PASS`
- Arena rank eligible: `True`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE`

## Price Action 52W Fill Realism Update
- Fill realism label: `PRICE_ACTION_52W_FILL_REALISM_BLOCKED`
- Fill realism status: `BLOCK`
- Selected candidate: `VOL_TOP25_SKIP`
- Next-open return/DD: `969.6843%` / `-32.219%`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE`
