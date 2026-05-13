# Pool B Historical Exit Rule Experiment

Mode implemented: Historical sample backtest.

This is a read-only research approximation. It does not mutate `dip_buyer_trades.json`, `dip_buyer_status.json`, dashboard state, dummy broker logs, or production scanner logic.

## Historical Entry Assumptions

- Universe source: `approved_universe.json`, limited to first 50 symbols.
- Price history period: `5y` from yfinance with adjusted daily candles.
- Fill model: **next_open** (signal-day close or next-session open).
- Transaction cost: 20.0 bps per side. Slippage: 10.0 bps per fill.
- T1: close <= SMA200 * 0.95.
- T2: close <= SMA200 * 0.90 and RSI14 < 40, only after T1 exists.
- T3: close <= SMA200 * 0.85 and RSI14 < 35, only after T2 exists.
- Approximate T1/T2/T3 notionals: INR 28,125, INR 28,125, INR 25,000.
- Emergency vault accounting intentionally ignored; this test compares exit rules, not capital routing.
- One position lifecycle per ticker per variant at a time; overlapping positions avoided.

## Exit Variants

- **A_BASELINE**: 28% close-based stop-loss, then 2 consecutive closes above SMA200.
- **B_RECOVERY_TREND**: after first close above SMA200, exit on SMA200 breakdown or 3x ATR trail.
- **C_HYBRID_PARTIAL**: sell 50% on first SMA200 recovery when quantity allows, then trail remainder.

## All-Trades Summary

| variant | trades | closed_trades | open_mtm_trades | win_rate_pct | average_return_pct | median_return_pct | total_return_approx_pct | profit_factor | average_holding_days | average_return_recovered_pct | max_giveback_after_recovery_pct | recovered_trades | hybrid_partial_exits | exits_stop_loss | exits_sma_recovery_exit | exits_sma_breakdown_after_recovery | exits_atr_trail | exits_end_of_data_mtm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A_BASELINE | 230 | 203 | 27 | 87.39 | 7.94 | 8.32 | 7.6 | 4.41 | 83.9 | 0.0 | 0.0 | 0 | 0 | 7 | 196 | 0 | 0 | 27 |
| B_RECOVERY_TREND | 247 | 216 | 31 | 85.02 | 10.31 | 6.84 | 10.74 | 5.84 | 95.0 | 13.05 | 22.5352 | 215 | 0 | 7 | 0 | 128 | 81 | 31 |
| C_HYBRID_PARTIAL | 247 | 216 | 31 | 86.64 | 8.91 | 7.44 | 9.04 | 5.25 | 95.0 | 11.43 | 22.5352 | 215 | 214 | 7 | 0 | 128 | 81 | 31 |

## Year Breakdown

| year | variant | trades | symbols | win_rate_pct | avg_return_pct | total_return_approx_pct | profit_factor | avg_holding_days |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2022 | A_BASELINE | 65 | 40 | 98.46 | 11.36 | 11.32 | 215.87 | 76.8 |
| 2022 | B_RECOVERY_TREND | 72 | 40 | 94.44 | 13.43 | 13.63 | 143.6 | 88.8 |
| 2022 | C_HYBRID_PARTIAL | 72 | 40 | 97.22 | 11.99 | 12.32 | 763.22 | 88.8 |
| 2023 | A_BASELINE | 36 | 26 | 91.67 | 8.99 | 9.72 | 3.87 | 90.8 |
| 2023 | B_RECOVERY_TREND | 37 | 26 | 89.19 | 21.5 | 27.92 | 9.41 | 116.4 |
| 2023 | C_HYBRID_PARTIAL | 37 | 26 | 89.19 | 14.65 | 18.18 | 6.45 | 116.4 |
| 2024 | A_BASELINE | 21 | 14 | 100.0 | 8.41 | 8.73 | inf | 54.8 |
| 2024 | B_RECOVERY_TREND | 22 | 13 | 95.45 | 8.34 | 8.73 | 88.76 | 73.8 |
| 2024 | C_HYBRID_PARTIAL | 22 | 13 | 100.0 | 7.98 | 8.38 | inf | 73.8 |
| 2025 | A_BASELINE | 58 | 39 | 86.21 | 8.54 | 8.74 | 4.94 | 96.5 |
| 2025 | B_RECOVERY_TREND | 64 | 40 | 85.94 | 7.61 | 7.17 | 4.0 | 101.8 |
| 2025 | C_HYBRID_PARTIAL | 64 | 40 | 85.94 | 8.04 | 7.92 | 4.65 | 101.8 |
| 2026 | A_BASELINE | 50 | 39 | 66.0 | 1.85 | 0.13 | 1.03 | 85.8 |
| 2026 | B_RECOVERY_TREND | 52 | 39 | 63.46 | 2.21 | 0.28 | 1.06 | 89.2 |
| 2026 | C_HYBRID_PARTIAL | 52 | 39 | 65.38 | 2.01 | 0.27 | 1.06 | 89.2 |

## Recovered-Trade-Only Summary

| variant | recovered_trades | win_rate_pct | avg_return_pct | median_return_pct | profit_factor | avg_holding_days_after_recovery | avg_giveback_pct | max_giveback_pct | exit_reasons |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B_RECOVERY_TREND | 215 | 92.56 | 14.83 | 8.0 | 34.65 | 23.1 | 4.9 | 22.54 | {'SMA_BREAKDOWN_AFTER_RECOVERY': 128, 'ATR_TRAIL': 81, 'END_OF_DATA_MTM': 6} |
| C_HYBRID_PARTIAL | 215 | 94.42 | 12.77 | 8.37 | 39.84 | 23.1 | 4.9 | 22.54 | {'SMA_BREAKDOWN_AFTER_RECOVERY': 128, 'ATR_TRAIL': 81, 'END_OF_DATA_MTM': 6} |

## Portfolio-Sim-Lite

| variant | entries_taken | entries_skipped_slots_full | final_equity | approx_total_return_pct | max_drawdown_pct | avg_concurrent_positions | time_in_market_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B_RECOVERY_TREND | 92 | 155 | 956583.93 | 112.57 | 4.1 | 6.4 | 79.6 |
| C_HYBRID_PARTIAL | 92 | 155 | 838935.25 | 86.43 | 4.57 | 6.4 | 79.6 |
| A_BASELINE | 81 | 149 | 718913.53 | 59.76 | 5.37 | 5.6 | 70.3 |

## Limitations

- This is not the full production Pool B capital model.
- Fill model: next_open. next_open fills may overfit to gap behaviour.
- Emergency vault constraints and portfolio-level slot/cash contention are not fully modelled.
- Portfolio-sim-lite is a first approximation: fixed notional, no T2/T3 staggering, no vault.
- It is meant to compare exit behavior on similar entry patterns, not certify deployable PnL.

## Warnings

- HYUNDAI.NS: insufficient historical OHLCV after indicators
