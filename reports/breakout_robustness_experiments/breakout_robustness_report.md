# Price Action Breakout Robustness Experiment
**Generated on:** 2026-05-12 16:51:51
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
- **Profit Factor:** 1.87
- **Win Rate:** 35.77%
- **Median Return:** -3.40%
- **Whipsaw Rate:** 27.82%
- **DD-Adjusted Return:** 0.0385
- **Trades:** 1258

## 4. Top 10 Configurations
|   Config_ID |   Lookback |   Vol_Mult | Trend_Filter     | RSI_Filter   | Exit_Variant   |   Profit_Factor |   Median_Return_Pct |   Whipsaw_Rate_Pct |   DD_Adjusted_Return |   Trades |
|------------:|-----------:|-----------:|:-----------------|:-------------|:---------------|----------------:|--------------------:|-------------------:|---------------------:|---------:|
|         466 |        252 |        1.5 | SMA50_AND_SMA200 | None         | B              |            1.87 |               -3.4  |              27.82 |               0.0385 |     1258 |
|         468 |        252 |        1.5 | SMA50_AND_SMA200 | None         | D              |            1.87 |               -3.4  |              27.82 |               0.0385 |     1258 |
|         453 |        252 |        1.5 | SMA200           | None         | D              |            1.87 |               -3.48 |              28.08 |               0.0389 |     1289 |
|         451 |        252 |        1.5 | SMA200           | None         | B              |            1.87 |               -3.48 |              28.08 |               0.0389 |     1289 |
|         526 |        252 |        2   | NIFTY_SMA200     | None         | B              |            1.98 |               -3.56 |              27.9  |               0.044  |     1036 |
|         528 |        252 |        2   | NIFTY_SMA200     | None         | D              |            1.98 |               -3.56 |              27.9  |               0.044  |     1036 |
|         481 |        252 |        1.5 | NIFTY_SMA200     | None         | B              |            1.88 |               -3.51 |              27.55 |               0.0384 |     1227 |
|         483 |        252 |        1.5 | NIFTY_SMA200     | None         | D              |            1.88 |               -3.51 |              27.55 |               0.0384 |     1227 |
|         511 |        252 |        2   | SMA50_AND_SMA200 | None         | B              |            1.93 |               -3.49 |              28.25 |               0.0406 |     1062 |
|         513 |        252 |        2   | SMA50_AND_SMA200 | None         | D              |            1.93 |               -3.49 |              28.25 |               0.0406 |     1062 |

## 5. Worst 10 Configurations
|   Config_ID |   Lookback |   Vol_Mult | Trend_Filter   | RSI_Filter   | Exit_Variant   |   Profit_Factor |   Median_Return_Pct |   Whipsaw_Rate_Pct |   DD_Adjusted_Return |   Trades |
|------------:|-----------:|-----------:|:---------------|:-------------|:---------------|----------------:|--------------------:|-------------------:|---------------------:|---------:|
|         182 |         60 |        1.5 | SMA200         | None         | C              |            1.53 |               -3.75 |              32.68 |               0.0205 |     1640 |
|         217 |         60 |        1.5 | NIFTY_SMA200   | 50_TO_75     | C              |            1.46 |               -3.82 |              31.28 |               0.0195 |     1282 |
|         187 |         60 |        1.5 | SMA200         | 50_TO_75     | C              |            1.46 |               -3.74 |              31.81 |               0.0187 |     1377 |
|         167 |         60 |        1.3 | NIFTY_SMA200   | None         | C              |            1.52 |               -3.82 |              31.79 |               0.0212 |     1620 |
|         192 |         60 |        1.5 | SMA200         | REJECT_GT_80 | C              |            1.52 |               -3.76 |              32.93 |               0.0204 |     1588 |
|         215 |         60 |        1.5 | NIFTY_SMA200   | 50_TO_75     | A              |            1.52 |               -3.96 |              31.32 |               0.0228 |     1242 |
|         185 |         60 |        1.5 | SMA200         | 50_TO_75     | A              |            1.52 |               -3.89 |              31.78 |               0.0214 |     1334 |
|         177 |         60 |        1.3 | NIFTY_SMA200   | REJECT_GT_80 | C              |            1.52 |               -3.86 |              32    |               0.021  |     1578 |
|         212 |         60 |        1.5 | NIFTY_SMA200   | None         | C              |            1.51 |               -3.84 |              32.29 |               0.0211 |     1539 |
|         222 |         60 |        1.5 | NIFTY_SMA200   | REJECT_GT_80 | C              |            1.51 |               -3.85 |              32.53 |               0.0213 |     1485 |

## 6. Year-Wise Stability (Approximate)
*Note: Approx yearly trade return grouped by entry year, not synchronized portfolio equity curve.*

|   Entry_Year |   Sum_PnL_Pct |
|-------------:|--------------:|
|         2021 |        764.06 |
|         2022 |       -184.34 |
|         2023 |       3270.59 |
|         2024 |        137.44 |
|         2025 |        136.59 |
|         2026 |       -137.93 |

> [!TIP]
> **TODO:** Run full time-synchronized portfolio equity curve only for top 10 configurations after grid ranking.

## 7. Recommendation
Based on the grid ranking, is the breakout configuration better than previous standalone/multifactor results?
**Verdict:** Eligible for paper shadow tracking

## 8. Skipped Symbols (Data Errors / Low History)
| Symbol   | Reason                       |
|:---------|:-----------------------------|
| LTIM     | Download Failed / Empty Data |
