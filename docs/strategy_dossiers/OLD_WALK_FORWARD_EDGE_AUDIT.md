# Old Quant Sniper v8 Walk-Forward Edge Audit

## Executive Answer
The old walk-forward system is still worth preserving as a reference engine. Its edge appears to come less from one magic signal and more from the combination of walk-forward discipline, probability selectivity, SMA200-aware dynamic thresholds, ATR risk sizing, hard exits, volume vetoes, and max-position exposure control.

## Full-Period Metrics
- Date range: **2017-01-02 to 2026-04-30**
- Strategy CAGR: **14.43%**
- NIFTY CAGR: **12.24%**
- Strategy max drawdown: **-25.62%**
- NIFTY max drawdown: **-38.44%**
- Best strategy year: **2023**
- Worst strategy year: **2018**

## 1. Data Inventory
| file | exists | bytes | role | notes |
| --- | --- | --- | --- | --- |
| archive\walk_forward_equity.csv | True | 168395 | walk-forward equity curve | Daily cash/open positions/total equity/drawdown. |
| archive\walk_forward_trades.csv | True | 221812 | walk-forward trade log | Closed trade ledger from event-driven simulator. |
| archive\realistic_ledger.csv | True | 199839 | threshold realistic ledger | Phase 12 threshold-sweep OOS ledger, mainly threshold 0.60 context. |
| archive\walk_forward_engine.py | True | 15340 | old signal engine | Generates OOS XGBoost probabilities by rolling yearly folds. |
| archive\walk_forward_portfolio_sim.py | True | 20644 | old portfolio simulator | Dynamic threshold, ATR risk sizing, volume veto, TP/SL/time exit. |
| archive\realistic_backtester.py | True | 25569 | threshold sweeper | Bull threshold sweep including 0.60; different OOS-only experiment. |
| archive\plot_benchmark.py | True | 6898 | benchmark plotter | Strategy vs NIFTY benchmark calculation script. |
| archive\plot_equity_curve.py | True | 5394 | threshold equity plotter | Step-wise realized equity for sweep_threshold 0.60. |
| reports\full_system_replay\nifty_benchmark_cache.csv | True | 121217 | NIFTY benchmark cache | Local benchmark cache used to avoid live downloads in this audit. |

## 2. Yearly Performance Breakdown
| year | strategy_return_pct | nifty_return_pct | excess_return_pct | strategy_max_drawdown_pct | nifty_max_drawdown_pct | avg_open_positions |
| --- | --- | --- | --- | --- | --- | --- |
| 2017.00 | 17.02 | 28.75 | -11.72 | -5.51 | -4.11 | 3.08 |
| 2018.00 | -10.80 | 3.15 | -13.95 | -15.23 | -14.55 | 2.80 |
| 2019.00 | -3.84 | 12.02 | -15.87 | -18.71 | -11.45 | 2.78 |
| 2020.00 | 30.37 | 14.77 | 15.60 | -23.93 | -38.44 | 2.92 |
| 2021.00 | 58.31 | 23.79 | 34.52 | -5.68 | -10.08 | 5.74 |
| 2022.00 | -10.47 | 2.72 | -13.19 | -25.62 | -17.23 | 4.21 |
| 2023.00 | 64.14 | 19.42 | 44.72 | -24.01 | -9.93 | 5.46 |
| 2024.00 | 8.46 | 8.75 | -0.29 | -9.74 | -10.93 | 6.66 |
| 2025.00 | 6.74 | 10.05 | -3.31 | -9.69 | -15.77 | 5.05 |
| 2026.00 | -2.27 | -8.22 | 5.95 | -7.13 | -15.18 | 2.08 |

## 3. Drawdown Periods
| drawdown_start | trough_date | recovery_date | max_drawdown_pct | days_to_trough | days_to_recovery | peak_equity | open_days_so_far |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2022-01-17 | 2022-07-26 | 2023-08-22 | -25.62 | 190 | 582 | 2253257.26 |  |
| 2018-01-25 | 2020-05-05 | 2020-08-25 | -23.93 | 831 | 943 | 1211907.21 |  |
| 2024-09-30 | 2024-11-13 | 2025-11-20 | -9.74 | 44 | 416 | 3586551.25 |  |
| 2024-07-08 | 2024-08-05 | 2024-09-24 | -8.79 | 28 | 78 | 3520891.78 |  |
| 2024-02-09 | 2024-05-09 | 2024-05-23 | -8.30 | 90 | 104 | 3446275.03 |  |
| 2024-05-24 | 2024-06-04 | 2024-07-04 | -8.07 | 11 | 41 | 3498510.10 |  |
| 2026-01-06 | 2026-01-21 |  | -7.13 | 15 |  | 3645114.85 | 114.00 |
| 2021-03-24 | 2021-03-25 | 2021-04-07 | -5.68 | 1 | 14 | 1482441.00 |  |
| 2017-09-21 | 2017-11-15 | 2018-01-05 | -5.51 | 55 | 106 | 1188606.21 |  |
| 2021-10-21 | 2021-12-20 | 2022-01-10 | -5.49 | 60 | 81 | 2144401.80 |  |
| 2021-04-12 | 2021-04-13 | 2021-04-27 | -5.27 | 1 | 15 | 1506099.78 |  |
| 2021-01-21 | 2021-01-29 | 2021-02-08 | -5.26 | 8 | 18 | 1373206.82 |  |

## 4. Trade Summary
| source | total_trades | completed_trades | win_rate_pct | avg_return_pct | median_return_pct | avg_holding_days | avg_entry_probability | avg_entry_threshold | total_net_pnl | total_friction_cost | take_profit_count | stop_loss_count | time_exit_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| walk_forward_trades | 965 | 965 | 50.67 | 0.90 | 0.26 | 10.08 | 0.56 | 0.52 | 2514023.86 | 436281.47 | 391 | 426 | 148 |
| realistic_ledger | 935 | 935 | 46.84 | 0.44 | -1.05 |  | 0.84 | 0.72 | 369293.89 | 402560.18 | 303 | 374 | 0 |

## 5. Trade Frequency By Year
| year | trades | win_rate_pct | avg_return_pct | avg_probability | avg_threshold | total_net_pnl |
| --- | --- | --- | --- | --- | --- | --- |
| 2017.00 | 78.00 | 60.26 | 1.34 | 0.55 | 0.51 | 182491.95 |
| 2018.00 | 71.00 | 38.03 | -1.14 | 0.57 | 0.53 | -151481.91 |
| 2019.00 | 65.00 | 38.46 | -0.52 | 0.55 | 0.51 | -44372.57 |
| 2020.00 | 69.00 | 57.97 | 3.27 | 0.59 | 0.55 | 333924.83 |
| 2021.00 | 140.00 | 59.29 | 1.63 | 0.56 | 0.50 | 730279.60 |
| 2022.00 | 109.00 | 42.20 | -0.18 | 0.59 | 0.55 | -189372.04 |
| 2023.00 | 136.00 | 69.12 | 2.82 | 0.55 | 0.51 | 1239367.43 |
| 2024.00 | 176.00 | 42.61 | 0.43 | 0.56 | 0.51 | 234410.04 |
| 2025.00 | 101.00 | 47.52 | 0.07 | 0.57 | 0.53 | 241194.06 |
| 2026.00 | 20.00 | 20.00 | -1.20 | 0.55 | 0.51 | -62417.53 |

## 6. Biggest Winners
| entry_date | exit_date | ticker | entry_probability | entry_threshold | entry_regime | exit_reason | holding_days | return_pct | net_pnl |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2024-09-02 00:00:00 | 2024-09-16 00:00:00 | GODFRYPHLP | 0.58 | 0.50 | BULL | TAKE_PROFIT | 10 | 17.46 | 99306.27 |
| 2024-06-18 00:00:00 | 2024-07-04 00:00:00 | MAZDOCK | 0.55 | 0.50 | BULL | TAKE_PROFIT | 12 | 22.16 | 97971.39 |
| 2024-08-08 00:00:00 | 2024-08-13 00:00:00 | SUZLON | 0.52 | 0.50 | BULL | TAKE_PROFIT | 3 | 13.86 | 89768.23 |
| 2023-12-20 00:00:00 | 2024-01-08 00:00:00 | SUZLON | 0.57 | 0.50 | BULL | TAKE_PROFIT | 12 | 13.83 | 80248.57 |
| 2024-02-13 00:00:00 | 2024-03-01 00:00:00 | ETERNAL | 0.51 | 0.50 | BULL | TAKE_PROFIT | 13 | 11.79 | 78146.55 |
| 2023-11-07 00:00:00 | 2023-11-17 00:00:00 | SUZLON | 0.54 | 0.50 | BULL | TAKE_PROFIT | 7 | 14.85 | 76661.55 |
| 2024-05-07 00:00:00 | 2024-05-21 00:00:00 | NATIONALUM | 0.53 | 0.50 | BULL | TAKE_PROFIT | 9 | 11.32 | 73660.23 |
| 2024-01-01 00:00:00 | 2024-01-12 00:00:00 | ETERNAL | 0.56 | 0.50 | BULL | TAKE_PROFIT | 9 | 11.84 | 72541.65 |
| 2024-05-21 00:00:00 | 2024-06-03 00:00:00 | BEL | 0.56 | 0.50 | BULL | TAKE_PROFIT | 9 | 10.71 | 72444.65 |
| 2026-01-21 00:00:00 | 2026-01-28 00:00:00 | MCX | 0.51 | 0.50 | BULL | TAKE_PROFIT | 4 | 10.65 | 70647.72 |

## 7. Biggest Losers
| entry_date | exit_date | ticker | entry_probability | entry_threshold | entry_regime | exit_reason | holding_days | return_pct | net_pnl |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2024-07-05 00:00:00 | 2024-07-22 00:00:00 | MAZDOCK | 0.70 | 0.50 | BULL | STOP_LOSS | 10 | -12.39 | -71068.64 |
| 2024-08-13 00:00:00 | 2024-09-02 00:00:00 | SUZLON | 0.59 | 0.50 | BULL | STOP_LOSS | 13 | -9.75 | -64570.78 |
| 2024-06-03 00:00:00 | 2024-06-04 00:00:00 | BEL | 0.60 | 0.50 | BULL | STOP_LOSS | 1 | -8.81 | -60255.80 |
| 2024-02-01 00:00:00 | 2024-02-13 00:00:00 | SUZLON | 0.59 | 0.50 | BULL | STOP_LOSS | 8 | -9.09 | -59963.33 |
| 2024-07-03 00:00:00 | 2024-07-10 00:00:00 | UNOMINDA | 0.60 | 0.50 | BULL | STOP_LOSS | 5 | -8.72 | -59535.40 |
| 2024-02-16 00:00:00 | 2024-02-21 00:00:00 | COALINDIA | 0.59 | 0.50 | BULL | STOP_LOSS | 3 | -7.82 | -53492.54 |
| 2023-11-17 00:00:00 | 2023-11-22 00:00:00 | SUZLON | 0.58 | 0.50 | BULL | STOP_LOSS | 3 | -8.88 | -48508.95 |
| 2024-10-23 00:00:00 | 2024-10-30 00:00:00 | MCX | 0.50 | 0.50 | BULL | STOP_LOSS | 5 | -6.89 | -46188.04 |
| 2024-06-03 00:00:00 | 2024-06-04 00:00:00 | M&M | 0.56 | 0.50 | BULL | STOP_LOSS | 1 | -6.35 | -43339.56 |
| 2025-03-20 00:00:00 | 2025-04-02 00:00:00 | BEL | 0.54 | 0.50 | BULL | STOP_LOSS | 8 | -6.38 | -42814.18 |

## 8. Threshold 60 Audit
Threshold `0.60` is clearly present in the later `realistic_backtester.py` bull-threshold sweep and `plot_equity_curve.py` filters `realistic_ledger.csv` to `sweep_threshold == 0.60`. It should **not** be blindly treated as the entire old walk-forward engine. The walk-forward portfolio simulator currently uses a dynamic threshold: `0.50` when the stock is above SMA200 and `0.65` when below SMA200. The older realistic ledger also uses `0.60` as the bull sweep threshold but a stricter `0.75` bear threshold. So the correct preservation principle is not the literal number 0.60; it is **regime-aware probability selectivity**.

## 9. Behavior By Regime
| year | strategy_return_pct | nifty_return_pct | excess_return_pct | strategy_max_drawdown_pct | nifty_max_drawdown_pct | avg_open_positions | regime_label | behavior_read | risk_posture_inferred |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2017 | 17.02 | 28.75 | -11.72 | -5.51 | -4.11 | 3.08 | bull phase | underperformed | more_or_equal_drawdown |
| 2018 | -10.80 | 3.15 | -13.95 | -15.23 | -14.55 | 2.80 | correction/chop | underperformed | more_or_equal_drawdown |
| 2019 | -3.84 | 12.02 | -15.87 | -18.71 | -11.45 | 2.78 | pre-COVID trend | underperformed | more_or_equal_drawdown |
| 2020 | 30.37 | 14.77 | 15.60 | -23.93 | -38.44 | 2.92 | COVID crash/recovery | outperformed | defensive_vs_nifty |
| 2021 | 58.31 | 23.79 | 34.52 | -5.68 | -10.08 | 5.74 | bull | outperformed | defensive_vs_nifty |
| 2022 | -10.47 | 2.72 | -13.19 | -25.62 | -17.23 | 4.21 | weak-bull/chop | underperformed | more_or_equal_drawdown |
| 2023 | 64.14 | 19.42 | 44.72 | -24.01 | -9.93 | 5.46 | trend/sector rotation | outperformed | more_or_equal_drawdown |
| 2024 | 8.46 | 8.75 | -0.29 | -9.74 | -10.93 | 6.66 | trend/sector rotation | underperformed | defensive_vs_nifty |
| 2025 | 6.74 | 10.05 | -3.31 | -9.69 | -15.77 | 5.05 | current/defensive strength | underperformed | defensive_vs_nifty |
| 2026 | -2.27 | -8.22 | 5.95 | -7.13 | -15.18 | 2.08 | current/defensive strength | outperformed | defensive_vs_nifty |

## 10. Edge Diagnosis
| edge_source | classification | evidence |
| --- | --- | --- |
| ENTRY_ALPHA | supported | Walk-forward OOS probabilities generated by archive/walk_forward_engine.py; trades have positive full-period CAGR and positive aggregate net PnL. |
| REGIME_FILTER | supported | archive/walk_forward_portfolio_sim.py uses Dist_SMA_200 to set bull/bear dynamic thresholds. |
| SELECTIVITY_THRESHOLD | supported | Dynamic probability gates of 0.50 in bull and 0.65 in bear reduce buys to ranked candidates; threshold 0.60 belongs mainly to later realistic_backtester sweep. |
| EXPOSURE_CONTROL | supported | Max 10 positions, 2% ATR risk sizing, 20% single-position cap, and volume veto are explicit in walk_forward_portfolio_sim.py. |
| EXIT_LOGIC | supported | Hard +3 ATR take-profit, -2 ATR stop, 20-day time exit, and conservative same-day stop-first logic. |
| POSITION_SIZING | supported | ATR risk parity sizes positions by account risk and caps capital concentration. |
| DEFENSIVE_ASSET_ROTATION | not_present_in_old_walk_forward | Old walk-forward equity/trade files do not include Gold/Bharat Bond sleeve allocation. |
| POOL_B_DIP_BUYING | not_present_in_old_walk_forward | Old walk-forward simulator is one long-equity ML strategy, not the newer Pool B dip engine. |
| UNKNOWN | partial | Some signal quality may come from feature engineering/model tuning; full attribution requires fold-level feature importance/SHAP not present in the equity file. |

## 11. Old System vs Current Architecture
| Old behavior | Current component mapping | Preserve/upgrade note |
| --- | --- | --- |
| Bull participation through XGBoost probability ranking | Pool A / C466 / momentum sleeve | Preserve walk-forward validation and ranked candidate selection. |
| SMA200-aware dynamic thresholds | Defensive Cash Classifier / router selectivity | Upgrade into explicit regime state, but keep selectivity. |
| ATR stop, ATR take-profit, 20-day time exit | C466 exits / Pool B exit experiments | Preserve hard risk exits; test changes in shadow first. |
| ATR risk parity + max position cap | Portfolio risk engine | Preserve sizing discipline; avoid naive always-fully-invested routing. |
| Volume veto | Data Quality / Liquidity Guard | Preserve. This is boring but likely important. |
| No explicit defensive assets | Defensive Sleeve | Upgrade, but benchmark it against the old risk profile. |
| No Pool B dip system | Pool B | Add only if it proves robustness over the same battlefield. |

## 12. What We Must Not Break
- Preserve the old system's selectivity and ranked entry discipline.
- Preserve drawdown control through max slots, ATR sizing, and hard exits.
- Preserve walk-forward testing as the gold standard.
- Avoid always-100%-invested routers if the old system's restraint was part of the edge.
- Do not replace proven old behavior with newer modules until they beat it on return, drawdown, or robustness.

## 13. What Can Be Upgraded
- Replace vague threshold language with explicit regime-aware gates.
- Route defensive states to the 70% Gold / 30% Bharat Bond sleeve.
- Use Pool B for bear/correction environments only after production-faithful replay is certified.
- Add Data Quality and Corporate Action Guards around the old features and price inputs.
- Add explainability/agent annotations without letting current-data agents change historical returns.

## 14. Final Verdict
The old system should be preserved as the champion benchmark. The likely core edge is the combination of walk-forward OOS modeling, regime-aware probability thresholds, ATR risk parity, limited slots, volume vetoes, and hard exits. Outdated pieces include unclear threshold naming, lack of explicit defensive sleeve, and limited explainability. The new architecture should copy the old system's selectivity and risk discipline, not bulldoze it with a permanently invested router.

## 15. Next Recommended Task
Run the new multi-model system and the old walk-forward engine over the same 2017-2026 battlefield with identical benchmark, costs, and reporting. The upgrade earns promotion only if it beats the old champion on CAGR/drawdown consistency, not just narrative elegance.

## 16. Preservation Plan
The migration rules for preserving this edge are defined in:

`docs/strategy_dossiers/POOL_A_CHAMPION_PRESERVATION_PLAN.md`

The core policy is that `POOL_A_CHAMPION` is the best proven bull/momentum engine. It is not automatically C466. As of this audit, the old walk-forward engine remains champion until a newer Pool A candidate beats it on the same 2017-2026 battlefield.

> Research-only audit. No live trading, broker routing, production JSON mutation, or universe mutation.
