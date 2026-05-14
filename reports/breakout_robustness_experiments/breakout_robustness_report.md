# Price Action Breakout Robustness Experiment
**Generated on:** 2026-05-14 02:30:43
**Universe Scanned:** 169 symbols from NIFTY 200
**Backtest Period:** 5Y historical evaluation window
**Friction Applied:** Costs = 20.0 bps | Slippage = 10.0 bps

## 1. Context & Rationale
Previous research showed that standalone Supertrend configurations were whipsaw-prone, and multi-factor kitchen-sink models suffered from severe edge dilution (delayed entries reducing profit potential). The cleanest predictive edge observed so far lies in horizontal price action breakouts confirmed by volume. This experiment grid-searches 540 configurations of pure horizontal breakouts to determine robust baseline parameters.

## 2. Parameter Grid Tested (540 Configurations)
- **Lookback (High):** 20D, 60D, 120D, 252D
- **Volume Mult (vs 20D Avg):** 1.3x, 1.5x, 2.0x
- **Trend Filter:** SMA200, SMA50_AND_SMA200, NIFTY_SMA200
- **RSI Filter:** None, 50_TO_75, REJECT_GT_80
- **Exit Variant:** A (SMA50), B (Trail 3x ATR), C (SMA50 or Trail), D (Hard 2x + Trail 3x), E (Time Stop 30d)

*Note: A Global Disaster Hard Stop (Entry - 2x ATR) was strictly applied across all configurations for absolute capital protection.*

## 3. Best Configuration (Composite Rank)

- **Config ID:** 466
- **Lookback:** 252
- **Volume Multiplier:** 1.5
- **Trend Filter:** SMA50_AND_SMA200
- **RSI Filter:** None
- **Exit Variant:** B

**Performance Metrics:**
- **Profit Factor:** 1.84
- **Win Rate:** 35.53%
- **Median Return:** -3.46%
- **Whipsaw Rate:** 27.98%
- **DD-Adjusted Return:** 0.0372
- **Trades:** 1258

## 4. Top 10 Configurations
|   Config_ID |   Lookback |   Vol_Mult | Trend_Filter     | RSI_Filter   | Exit_Variant   |   Profit_Factor |   Median_Return_Pct |   Whipsaw_Rate_Pct |   DD_Adjusted_Return |   Trades |
|------------:|-----------:|-----------:|:-----------------|:-------------|:---------------|----------------:|--------------------:|-------------------:|---------------------:|---------:|
|         466 |        252 |        1.5 | SMA50_AND_SMA200 | None         | B              |            1.84 |               -3.46 |              27.98 |               0.0372 |     1258 |
|         468 |        252 |        1.5 | SMA50_AND_SMA200 | None         | D              |            1.84 |               -3.46 |              27.98 |               0.0372 |     1258 |
|         527 |        252 |        2   | NIFTY_SMA200     | None         | C              |            1.85 |               -3.2  |              28.7  |               0.0363 |     1094 |
|         481 |        252 |        1.5 | NIFTY_SMA200     | None         | B              |            1.87 |               -3.51 |              27.59 |               0.038  |     1225 |
|         483 |        252 |        1.5 | NIFTY_SMA200     | None         | D              |            1.87 |               -3.51 |              27.59 |               0.038  |     1225 |
|         526 |        252 |        2   | NIFTY_SMA200     | None         | B              |            1.98 |               -3.54 |              27.76 |               0.0436 |     1034 |
|         528 |        252 |        2   | NIFTY_SMA200     | None         | D              |            1.98 |               -3.54 |              27.76 |               0.0436 |     1034 |
|         511 |        252 |        2   | SMA50_AND_SMA200 | None         | B              |            1.91 |               -3.5  |              28.18 |               0.0395 |     1061 |
|         513 |        252 |        2   | SMA50_AND_SMA200 | None         | D              |            1.91 |               -3.5  |              28.18 |               0.0395 |     1061 |
|         498 |        252 |        2   | SMA200           | None         | D              |            1.92 |               -3.52 |              28.11 |               0.0397 |     1092 |

## 5. Worst 10 Configurations
|   Config_ID |   Lookback |   Vol_Mult | Trend_Filter   | RSI_Filter   | Exit_Variant   |   Profit_Factor |   Median_Return_Pct |   Whipsaw_Rate_Pct |   DD_Adjusted_Return |   Trades |
|------------:|-----------:|-----------:|:---------------|:-------------|:---------------|----------------:|--------------------:|-------------------:|---------------------:|---------:|
|         186 |         60 |        1.5 | SMA200         | 50_TO_75     | B              |            1.54 |               -3.95 |              31.79 |               0.0222 |     1321 |
|         188 |         60 |        1.5 | SMA200         | 50_TO_75     | D              |            1.54 |               -3.95 |              31.79 |               0.0222 |     1321 |
|         182 |         60 |        1.5 | SMA200         | None         | C              |            1.5  |               -3.76 |              32.93 |               0.0197 |     1643 |
|         217 |         60 |        1.5 | NIFTY_SMA200   | 50_TO_75     | C              |            1.45 |               -3.82 |              31.38 |               0.0192 |     1281 |
|         187 |         60 |        1.5 | SMA200         | 50_TO_75     | C              |            1.44 |               -3.77 |              31.95 |               0.0179 |     1377 |
|         212 |         60 |        1.5 | NIFTY_SMA200   | None         | C              |            1.51 |               -3.83 |              32.38 |               0.0209 |     1538 |
|         192 |         60 |        1.5 | SMA200         | REJECT_GT_80 | C              |            1.49 |               -3.77 |              33.12 |               0.0194 |     1591 |
|         177 |         60 |        1.3 | NIFTY_SMA200   | REJECT_GT_80 | C              |            1.51 |               -3.86 |              32.07 |               0.0204 |     1578 |
|         222 |         60 |        1.5 | NIFTY_SMA200   | REJECT_GT_80 | C              |            1.5  |               -3.85 |              32.59 |               0.0209 |     1485 |
|         185 |         60 |        1.5 | SMA200         | 50_TO_75     | A              |            1.5  |               -3.9  |              31.93 |               0.0207 |     1334 |

## 6. Year-Wise Stability (Approximate)
*Note: Approx yearly trade return grouped by entry year, not synchronized portfolio equity curve.*

|   Entry_Year |   Sum_PnL_Pct |
|-------------:|--------------:|
|         2021 |        713.77 |
|         2022 |       -184.34 |
|         2023 |       3270.59 |
|         2024 |        137.44 |
|         2025 |        136.59 |
|         2026 |       -192    |

> [!TIP]
> **TODO:** Run full time-synchronized portfolio equity curve only for top 10 configurations after grid ranking.

## 7. Recommendation
Based on the grid ranking, is the breakout configuration better than previous standalone/multifactor results?
**Verdict:** Eligible for paper shadow tracking

## 8. Skipped Symbols (Data Errors / Low History)
| Symbol   | Reason                       |
|:---------|:-----------------------------|
| LTIM     | Download Failed / Empty Data |
