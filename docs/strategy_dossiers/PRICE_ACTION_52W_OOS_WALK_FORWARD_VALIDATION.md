# Price Action 52W OOS / Walk-Forward Validation

Research-only validation task. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final validation label: `PRICE_ACTION_52W_OOS_WATCH_SHADOW_RESEARCH`
- OOS status: `PASS`
- Walk-forward status: `PASS`
- Concentration status: `WATCH`
- Drawdown status: `WATCH`
- Leakage check status: `PASS`
- Arena rank eligible after validation: `True`
- Promotion eligible: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `BUILD_PRICE_ACTION_52W_ROBUSTNESS_STRESS_TESTS`

## Fixed Rules Used
| rule_name | rule_value | source | tunable | leakage_control |
| --- | --- | --- | --- | --- |
| strategy_id | PRICE_ACTION_BREAKOUT_52W | strategy_adapter_price_action_breakout_52w.py | False | Identifier only. |
| lookback | 252 trading days | adapter.LOOKBACK_DAYS | False | Threshold uses High.shift(1), excluding current day. |
| breakout_signal | Close > prior 252-day high | adapter.build_symbol_trades | False | No same-day threshold lookahead. |
| volume_filter | Volume >= 2.0x rolling 20-day average | adapter.VOLUME_MULT | False | Uses current bar only for signal, next row for entry. |
| trend_filter | Close > SMA50 and Close > SMA200 | adapter.build_symbol_trades | False | No parameter selection. |
| entry_rule | Next available close after signal | adapter.build_symbol_trades | False | Entry occurs on next row after signal. |
| exit_rule | 2x ATR hard stop or 30 bars without +1 ATR progress; force close at final bar | adapter.build_symbol_trades | False | No optimized exit selection. |
| sizing_rule | Fixed 5% of Rs 1,000,000 per trade | adapter.TRADE_NOTIONAL | False | No compounding or capital-routing mutation. |
| cost_model | Verified Zerodha equity-delivery fees plus 10 bps slippage assumption | adapter.apply_order_costs | False | Same fee model as adapter. |
| promotion_allowed | False | governance | False | Research validation cannot authorize promotion. |

## OOS Split Performance
| split_id | is_oos | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REFERENCE_2020 | False | 2020-01-01 | 2020-12-31 | 219.098 | 218.2884 | 217.6093 | 217.8608 | -10.5515 | 46 | 92 | 41.3043 | 95.26 | -17.3288 | 1.4887 | 6790979.81 | 20.6235 |
| REFERENCE_2021 | False | 2021-01-01 | 2021-12-31 | 604.7184 | 603.4582 | 602.3534 | 607.0707 | -13.171 | 50 | 100 | 34.0 | 241.8874 | -26.3321 | 2.365 | 11047183.54 | 45.7332 |
| OOS_2022 | True | 2022-01-01 | 2022-12-31 | 71.2473 | 70.9708 | 70.7396 | 71.0535 | -4.8921 | 16 | 32 | 18.75 | 89.0591 | -10.8903 | 0.5077 | 2312472.91 | 14.4598 |
| OOS_2023 | True | 2023-01-01 | 2023-12-31 | 91.8789 | 91.3405 | 90.8986 | 91.323 | -6.4029 | 35 | 70 | 40.0 | 52.5022 | -14.4858 | 0.9802 | 4418788.55 | 14.1965 |
| OOS_2024 | True | 2024-01-01 | 2024-12-31 | 6.023 | 5.8902 | 5.7842 | 5.7882 | -1.7381 | 10 | 20 | 30.0 | 12.0461 | -5.9037 | 0.2389 | 1060230.24 | 3.3279 |
| OOS_2025 | True | 2025-01-01 | 2025-12-31 | 1.1014 | 1.0116 | 0.9405 | 0.9438 | -1.015 | 7 | 14 | 28.5714 | 3.1468 | -6.7911 | 0.1609 | 711013.69 | 0.9266 |
| OOS_2026 | True | 2026-01-01 | 2026-06-12 | -0.144 | -0.1691 | -0.189 | -0.4256 | -0.1781 | 2 | 4 | 0.0 | -1.4398 | -1.44 | 0.045 | 198560.23 | -1.0613 |

## Walk-Forward Performance
| window_id | is_oos | start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF_2022 | True | 2022-01-01 | 2022-12-31 | 71.2473 | 70.9708 | 70.7396 | 71.0535 | -4.8921 | 16 | 32 | 18.75 | 89.0591 | -10.8903 | 0.5077 | 2312472.91 | 14.4598 |
| WF_2023 | True | 2023-01-01 | 2023-12-31 | 91.8789 | 91.3405 | 90.8986 | 91.323 | -6.4029 | 35 | 70 | 40.0 | 52.5022 | -14.4858 | 0.9802 | 4418788.55 | 14.1965 |
| WF_2024 | True | 2024-01-01 | 2024-12-31 | 6.023 | 5.8902 | 5.7842 | 5.7882 | -1.7381 | 10 | 20 | 30.0 | 12.0461 | -5.9037 | 0.2389 | 1060230.24 | 3.3279 |
| WF_2025 | True | 2025-01-01 | 2025-12-31 | 1.1014 | 1.0116 | 0.9405 | 0.9438 | -1.015 | 7 | 14 | 28.5714 | 3.1468 | -6.7911 | 0.1609 | 711013.69 | 0.9266 |
| WF_2026 | True | 2026-01-01 | 2026-06-12 | -0.144 | -0.1691 | -0.189 | -0.4256 | -0.1781 | 2 | 4 | 0.0 | -1.4398 | -1.44 | 0.045 | 198560.23 | -1.0613 |

## Yearly Performance
| start_date | end_date | gross_return_pct | net_return_fees_only_pct | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | win_rate | average_trade_return | worst_trade_return | cost_drag_pct | turnover | return_drawdown_score | year |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2020-01-01 | 2020-12-31 | 219.098 | 218.2884 | 217.6093 | 217.8608 | -10.5515 | 46 | 92 | 41.3043 | 95.26 | -17.3288 | 1.4887 | 6790979.81 | 20.6235 | 2020 |
| 2021-01-01 | 2021-12-31 | 604.7184 | 603.4582 | 602.3534 | 607.0707 | -13.171 | 50 | 100 | 34.0 | 241.8874 | -26.3321 | 2.365 | 11047183.54 | 45.7332 | 2021 |
| 2022-01-01 | 2022-12-31 | 71.2473 | 70.9708 | 70.7396 | 71.0535 | -4.8921 | 16 | 32 | 18.75 | 89.0591 | -10.8903 | 0.5077 | 2312472.91 | 14.4598 | 2022 |
| 2023-01-01 | 2023-12-31 | 91.8789 | 91.3405 | 90.8986 | 91.323 | -6.4029 | 35 | 70 | 40.0 | 52.5022 | -14.4858 | 0.9802 | 4418788.55 | 14.1965 | 2023 |
| 2024-01-01 | 2024-12-31 | 6.023 | 5.8902 | 5.7842 | 5.7882 | -1.7381 | 10 | 20 | 30.0 | 12.0461 | -5.9037 | 0.2389 | 1060230.24 | 3.3279 | 2024 |
| 2025-01-01 | 2025-12-31 | 1.1014 | 1.0116 | 0.9405 | 0.9438 | -1.015 | 7 | 14 | 28.5714 | 3.1468 | -6.7911 | 0.1609 | 711013.69 | 0.9266 | 2025 |
| 2026-01-01 | 2026-12-31 | -0.144 | -0.1691 | -0.189 | -0.1896 | -0.1781 | 2 | 4 | 0.0 | -1.4398 | -1.44 | 0.045 | 198560.23 | -1.0613 | 2026 |

## Robustness Flags
| flag_name | status | evidence |
| --- | --- | --- |
| OOS_STATUS | PASS | 4/5 OOS windows profitable; total net OOS return 168.1739%. |
| WALK_FORWARD_STATUS | PASS | 4/5 walk-forward windows profitable. |
| CONCENTRATION_STATUS | WATCH | Top positive year share 60.95%; top five winning-trade share 55.52%. |
| DRAWDOWN_STATUS | WATCH | Worst OOS max drawdown -6.4029%; full adapter max drawdown -37.9308%. |
| SAMPLE_SIZE_STATUS | PASS | OOS trade count 70. |

## Why Promotion Remains Disabled
The candidate can remain a research arena candidate only. It still needs robustness stress testing, PIT/corporate-action promotion evidence, execution-realism review, and governance clearance. This validation does not authorize live trading, tiny paper, production routing, or broker execution.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-17T20:57:06

## Price Action 52W Robustness Stress Update
- Final stress label: `PRICE_ACTION_52W_STRESS_BLOCKED`
- Arena rank eligible after stress: `False`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT`

## Price Action 52W Risk Overlay Update
- Final overlay label: `PRICE_ACTION_52W_VALIDATION_FIRST_FRONTIER_SHADOW_CANDIDATE`
- Previous conservative selected candidate: `COMBO_ATR3_PARTIAL25`
- Selected frontier candidate variant: `VOL_TOP25_SKIP`
- Selected frontier return/DD: `976.632%` / `-31.7092%`
- Selected frontier OOS/WF status: `PASS`
- Arena rank eligible: `True`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE`
