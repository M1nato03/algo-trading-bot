# Pool B Recovery Certification Audit

This dossier summarizes the research-only Pool B certification audit and points to the generated evidence under `reports/pool_b_certification/`.

Recommended status: **WATCH_CONTINUE**.

Performance is strong, but certification blockers remain around exit production status, point-in-time data, and universe/corporate-action assumptions.

No production trading behavior is changed by this dossier.

---
# Pool B Recovery Certification Audit

## 1. Executive Verdict
Recommended Pool B health status: **WATCH_CONTINUE**.
Performance is strong, but certification blockers remain around exit production status, point-in-time data, and universe/corporate-action assumptions.
Do not promote Pool B automatically. This audit is evidence for governance, not a production change.

## 2. Evidence Supporting Current WATCH Status
Pool B Recovery returned **134.53%** with max drawdown **-15.03%** over **2021-01-01 to 2026-04-30**.
Win rate: **83.78%**. Profit factor: **25.868**. Average holding days: **162.4**.
The evidence supports keeping Pool B as a serious candidate, but not yet ACTIVE.

## 3. What Would Be Required For ACTIVE
- Certify B_RECOVERY_TREND against the intended production exit behavior.
- Complete point-in-time data and corporate-action checks.
- Resolve current-universe/survivorship bias concerns.
- Decide swing-low guard policy after stale-data and forward-window evidence is clean.
- Re-run full-system router with Pool B ACTIVE after certification.

## 4. Pool B Standalone Performance
| variant | data_quality | source | start_date | end_date | rows | total_return_pct | cagr_pct | max_drawdown_pct | return_drawdown_score | win_rate_pct | profit_factor | avg_holding_days | buy_tranches | sell_events | skip_events | warning_count | recommended_health_status | certification_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| POOL_B_RECOVERY | DAILY_TRUE_RESEARCH_REPLAY | reports\pool_b_production_replay\pool_b_production_equity_curve.csv | 2021-01-01 | 2026-04-30 | 1316 | 134.53 | 17.36 | -15.03 | 8.95 | 83.78 | 25.87 | 162.40 | 86.00 | 37.00 | 6258.00 | 1.00 | WATCH_CONTINUE | ACTIVE_RESEARCH_CANDIDATE_BUT_NOT_ACTIVE_READY |
| OLD_POOL_A_CHAMPION | COMPARISON_CURVE | comparison input | 2021-01-01 | 2026-04-30 | 1316 | 170.19 | 20.52 | -25.62 | 6.64 |  |  |  |  |  |  |  |  |  |
| DEFENSIVE_SLEEVE_ONLY | COMPARISON_CURVE | comparison input | 2021-01-01 | 2026-04-30 | 1316 | 138.51 | 17.73 | -20.80 | 6.66 |  |  |  |  |  |  |  |  |  |
| NIFTY_BUY_HOLD | COMPARISON_CURVE | comparison input | 2021-01-01 | 2026-04-30 | 1316 | 71.18 | 10.62 | -17.23 | 4.13 |  |  |  |  |  |  |  |  |  |
| GOLD_BUY_HOLD | COMPARISON_CURVE | comparison input | 2021-01-01 | 2026-04-30 | 1316 | 181.74 | 21.47 | -24.44 | 7.44 |  |  |  |  |  |  |  |  |  |
| OLD_POOL_A_50_POOL_B_50 | COMPARISON_CURVE | comparison input | 2021-01-01 | 2026-04-30 | 1316 | 155.51 | 19.26 | -16.51 | 9.42 |  |  |  |  |  |  |  |  |  |
| OLD_POOL_A_70_POOL_B_30 | COMPARISON_CURVE | comparison input | 2021-01-01 | 2026-04-30 | 1316 | 162.22 | 19.85 | -19.37 | 8.37 |  |  |  |  |  |  |  |  |  |

## 5. Pool B Yearly Returns
| year | POOL_B_RECOVERY | OLD_POOL_A_CHAMPION | DEFENSIVE_SLEEVE_ONLY | NIFTY_BUY_HOLD | GOLD_BUY_HOLD | OLD_POOL_A_50_POOL_B_50 | OLD_POOL_A_70_POOL_B_30 | bear_regime_days | buys | full_exits | pool_b_year_max_drawdown_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2021.00 | 0.00 | 58.31 | -2.26 | 23.79 | -5.32 | 26.33 | 38.39 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2022.00 | 25.23 | -10.47 | 9.31 | 2.72 | 12.13 | 6.23 | -0.72 | 88.00 | 34.00 | 13.00 | -15.03 |
| 2023.00 | 63.97 | 64.14 | 11.80 | 19.42 | 13.76 | 64.44 | 64.41 | 18.00 | 12.00 | 11.00 | -6.20 |
| 2024.00 | -1.02 | 8.46 | 16.27 | 8.75 | 19.26 | 4.01 | 5.86 | 11.00 | 16.00 | 0.00 | -5.89 |
| 2025.00 | 9.19 | 6.74 | 54.14 | 10.05 | 71.11 | 8.08 | 7.57 | 73.00 | 8.00 | 11.00 | -7.35 |
| 2026.00 | 5.87 | -2.27 | 9.47 | -8.22 | 11.68 | 1.76 | 0.14 | 52.00 | 16.00 | 2.00 | -4.56 |

## 6. Pool B Regime Performance
| group_type | group_name | days | compounded_return_pct | avg_daily_return_pct | worst_daily_return_pct |
| --- | --- | --- | --- | --- | --- |
| NIFTY_SMA200 | NIFTY_BELOW_SMA200 | 242 | -2.35 | -0.01 | -3.42 |
| NIFTY_SMA200 | NIFTY_ABOVE_SMA200 | 1084 | 140.18 | 0.08 | -2.53 |
| VOLATILITY | HIGH_VOL_RATIO_GT_1_25 | 142 | 16.13 | 0.11 | -2.11 |
| VOLATILITY | LOW_VOL_COOLDOWN_LT_0_85 | 331 | 29.73 | 0.08 | -2.37 |
| VOLATILITY | NORMAL_VOL | 853 | 55.67 | 0.05 | -3.42 |
| DEFENSIVE_CASH_STATE | DEFENSIVE_CASH | 267 | 23.36 | 0.08 | -2.11 |
| DEFENSIVE_CASH_STATE | NORMAL_RISK_ON | 684 | 92.26 | 0.10 | -1.76 |
| DEFENSIVE_CASH_STATE | NO_NEW_ENTRIES | 59 | 13.69 | 0.22 | -2.11 |
| DEFENSIVE_CASH_STATE | REDUCED_EXPOSURE | 316 | -13.02 | -0.04 | -3.42 |

## 7. Pool B + Old Pool A Complementarity
Old Pool A standalone return: **170.19%**. 50/50 Old Pool A + Pool B return: **155.51%**.
Pool B is complementary primarily in bear/correction windows, not a replacement for Old Pool A.

## 8. Swing-Low Guard Findings
Swing-low stop experiment exists. Baseline rows: 1. Best available variant by sorted metric: D_HYBRID_N2_ATR0.50. Shadow review exists and should remain review-only until stale-data and forward-window evidence are clean.
| variant | family | pivot_n | atr_buffer | final_equity | total_return_pct | cagr_pct | max_drawdown_pct | closed_trade_count | open_mtm_count | avg_loss_per_losing_trade | avg_loss_pct_losing_trade | worst_trade_pct | worst_trade_ticker | avg_holding_days | recovery_rate_after_stop_trigger_pct | false_stop_rate_pct | swing_stop_trigger_count | swing_exit_count | capital_saved_vs_baseline | avoided_t2_t3_adds | event_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A_BASELINE_28PCT_CLOSE | A_BASELINE | 2 | 0.50 | 844251.68 | 68.85 | 10.34 | -10.98 | 61 | 8 | -8667.97 | -13.22 | -28.76 | LUPIN.NS | 113.13 |  |  | 0 | 0 | 0.00 | 0 | 7253 |
| B_SWING_EXIT_N2_ATR0.50 | B_SWING_EXIT | 2 | 0.50 | 775434.27 | 55.09 | 8.59 | -9.33 | 141 | 8 | -2100.38 | -6.07 | -27.46 | ETERNAL.NS | 48.14 | 6.67 | 71.13 | 105 | 97 | 46684.23 | 0 | 7648 |
| B_SWING_EXIT_N3_ATR0.50 | B_SWING_EXIT | 3 | 0.50 | 769442.99 | 53.89 | 8.43 | -8.81 | 127 | 8 | -2057.74 | -5.87 | -27.46 | ETERNAL.NS | 53.50 | 11.11 | 67.50 | 90 | 80 | 46815.91 | 0 | 7569 |
| B_SWING_EXIT_N2_ATR0.25 | B_SWING_EXIT_SENSITIVITY | 2 | 0.25 | 767201.84 | 53.44 | 8.37 | -9.19 | 150 | 8 | -1871.49 | -5.85 | -27.46 | ETERNAL.NS | 44.86 | 11.48 | 74.07 | 122 | 108 | 48285.29 | 0 | 7636 |
| B_SWING_EXIT_N2_ATR0.75 | B_SWING_EXIT_SENSITIVITY | 2 | 0.75 | 804882.48 | 60.98 | 9.35 | -5.81 | 132 | 8 | -2328.77 | -6.91 | -27.46 | ETERNAL.NS | 51.64 | 10.42 | 74.12 | 96 | 85 | 46520.70 | 0 | 7618 |
| C_STOP_ADD_GATE_N2_ATR0.50 | C_STOP_ADD_GATE | 2 | 0.50 | 845273.89 | 69.05 | 10.36 | -8.61 | 62 | 8 | -8465.32 | -16.43 | -30.29 | LODHA.NS | 111.35 | 84.78 |  | 46 | 0 | 43103.59 | 332 | 7328 |
| D_HYBRID_N2_ATR0.50 | D_HYBRID | 2 | 0.50 | 857941.76 | 71.59 | 10.67 | -8.49 | 67 | 8 | -8504.02 | -16.55 | -30.29 | LODHA.NS | 101.21 | 78.26 | 100.00 | 46 | 12 | 35762.33 | 352 | 7333 |

## 9. Trade Quality
| segment | count | win_rate_pct | profit_factor | avg_trade_return_pct | median_trade_return_pct | avg_holding_days | largest_win_pct | largest_loss_pct | avg_trade_value | vault_used_total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CLOSED_POSITIONS_OVERALL | 37 | 83.78 | 25.87 | 28.32 | 16.34 | 162.41 | 363.05 | -29.22 |  |  |
| EXIT_REASON::ATR_TRAILING_STOP 113.89 | 1 | 100.00 | inf | 111.86 | 111.86 | 273.00 | 111.86 | 111.86 |  |  |
| EXIT_REASON::ATR_TRAILING_STOP 1207.51 | 1 | 100.00 | inf | 19.80 | 19.80 | 221.00 | 19.80 | 19.80 |  |  |
| EXIT_REASON::ATR_TRAILING_STOP 1470.74 | 1 | 100.00 | inf | 16.34 | 16.34 | 245.00 | 16.34 | 16.34 |  |  |
| EXIT_REASON::ATR_TRAILING_STOP 197.66 | 1 | 100.00 | inf | 60.50 | 60.50 | 70.00 | 60.50 | 60.50 |  |  |
| EXIT_REASON::ATR_TRAILING_STOP 300.12 | 1 | 100.00 | inf | 20.69 | 20.69 | 312.00 | 20.69 | 20.69 |  |  |
| EXIT_REASON::ATR_TRAILING_STOP 4251.36 | 1 | 100.00 | inf | 46.04 | 46.04 | 132.00 | 46.04 | 46.04 |  |  |
| EXIT_REASON::ATR_TRAILING_STOP 666.78 | 1 | 100.00 | inf | 17.78 | 17.78 | 71.00 | 17.78 | 17.78 |  |  |
| EXIT_REASON::ATR_TRAILING_STOP 734.44 | 1 | 100.00 | inf | 363.05 | 363.05 | 444.00 | 363.05 | 363.05 |  |  |
| EXIT_REASON::ATR_TRAILING_STOP 8489.43 | 1 | 100.00 | inf | 57.18 | 57.18 | 161.00 | 57.18 | 57.18 |  |  |
| EXIT_REASON::SMA200_BREAKDOWN_AFTER_RECOVERY | 27 | 81.48 | 21.70 | 13.48 | 12.16 | 144.56 | 70.86 | -7.21 |  |  |
| EXIT_REASON::STOP_LOSS -29.0% | 1 | 0.00 | 0.00 | -29.22 | -29.22 | 177.00 | -29.22 | -29.22 |  |  |
| TRANCHE_STRUCTURE::T1_ONLY | 8 | 87.50 | 34.54 | 30.73 | 21.73 | 144.50 | 111.86 | -7.21 |  |  |
| TRANCHE_STRUCTURE::T1_T2 | 24 | 83.33 | 9.79 | 14.60 | 15.64 | 152.46 | 70.86 | -29.22 |  |  |
| TRANCHE_STRUCTURE::T1_T2_T3 | 5 | 80.00 | 401.89 | 90.35 | 19.80 | 238.80 | 363.05 | -1.12 |  |  |
| BUY_TRANCHE::T1 | 45 |  |  |  |  |  |  |  | 26807.44 | 0.00 |
| BUY_TRANCHE::T2 | 35 |  |  |  |  |  |  |  | 27649.53 | 10370.04 |
| BUY_TRANCHE::T3 | 6 |  |  |  |  |  |  |  | 21919.67 | 131781.04 |

## 10. Certification Checklist
| check | status | notes |
| --- | --- | --- |
| Historical replay exists | PASS | Production-faithful research replay files exist. |
| Daily MTM exists | PASS | pool_b_production_equity_curve.csv has daily equity/cash/open-position rows. |
| Trade ledger exists | PASS | pool_b_production_trades.csv and positions ledger exist. |
| No lookahead | PARTIAL | Replay is day-by-day, but full point-in-time data certification is not complete. |
| Costs/slippage included | PASS | Summary reports transaction cost and slippage assumptions. |
| Production rules mirrored | PARTIAL | Rules are mirrored in research script; live scanner is not imported to avoid side effects. |
| Current-universe bias documented | PARTIAL | Replay uses current universe/available local archive; survivorship remains a risk. |
| Corporate-action/data issues documented | PARTIAL | Adjusted/local OHLCV assumptions are documented but not independently certified. |
| Exit logic certified | PARTIAL | B_RECOVERY_TREND is researched and strong, but not yet certified as production behavior. |
| Swing-low guard status reviewed | PASS | Swing-low stop and shadow review artifacts were inspected. |
| Common-period comparison | PASS | Old Pool A, Defensive Sleeve, NIFTY/Gold comparisons are included when available. |

## 11. Key Risks
- B_RECOVERY_TREND is still research-grade, not automatically production-certified.
- Current-universe and adjusted/local OHLCV assumptions can overstate historical quality.
- Close-based execution may differ from real fills during gaps and stress.
- The replay has strong 2023 contribution, so regime concentration must be monitored.
- Swing-low guard evidence is not yet enough to enable blocking automatically.

## 12. Recommended Health Status
**WATCH_CONTINUE**. Pool B can remain WATCH and should not move to ACTIVE until the checklist partials are resolved.

## 13. Next Task
Run a Pool B certification follow-up that compares B_RECOVERY_TREND against the exact intended production exit mode and tests WATCH cap sensitivity at 5%, 10%, and 15% in the full-system router.

> Research-only disclaimer: no live trading is enabled, no orders are placed, no broker/execution modules are called, and no production JSON state is mutated.