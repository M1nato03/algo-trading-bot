# Price Action Breakout Strategy Research Report
**Generated on:** 2026-05-12 15:58:20
**Universe Scanned:** 169 symbols from NIFTY 200
**Backtest Period:** 5Y historical evaluation window
**Friction Applied:** Costs = 20.0 bps | Slippage = 10.0 bps

## Strategy Overview & Assumptions
Evaluates horizontal price-action breakout models coupled with strict volume confirmation overlays. Designed to benchmark whether traditional consolidation breakouts exhibit superior edge compared to continuous channel systems like Supertrend.
- **Entry Execution:** Next Day Open following signal bar Close.
- **Global Exit Management:** Standardizes Hard Stops (2× ATR), Trailing Stops (3× ATR), and Time Stops (exit after 30 bars if no progress > 1× ATR achieved) across all configurations.

## Variant Mechanics
- **Variant A (52W High Breakout):** Entry when `Close >= 0.98 × 252d_High`, `Close > SMA200`, and `Volume > 1.5× AvgVol20`. Trend exit on `Close < SMA50`.
- **Variant B (Resistance Breakout):** Entry when `Close` breaks above `Prior_60d_High` cleanly (`Close[1] <= High60`), `Close > SMA200`, and `Volume > 1.5× AvgVol20`. Trend exit on `Close < SMA50`.
- **Variant C (Tight Consolidation Breakout):** Entry when pre-breakout 20-day high/low range is compressed (`<= 12%`), price breaks above `Prior_20d_High`, `Close > SMA200`, and `Volume > 1.5× AvgVol20`. Trend exit on `Close < SMA50`.
- **Variant D (Breakout + Market Regime):** Incorporates a structural macro gate to Variant B: requires benchmark NIFTY 50 Index `Close > SMA200`.
- **Variant E (Breakout + RSI Control):** Rejects overextended moves by gating Variant B entries to bars where `50 <= RSI14 <= 75`.
- **Variant F (Breakout + Retest Entry):** Tracks Variant B breakout thrusts. Sets a 10-day retest window. Enters on structural retest confirmation (`Low <= level × 1.03`, `Close >= level × 0.97`, and positive daily close). Dedicated breakdown exit on `Close < breakout_level` labeled as `Breakout_Failure`.

## Performance Metrics Synthesis
| Variant   |   Trades |   Avg_Trades_Per_Symbol |   Win_Rate_Pct |   Avg_Return_Pct |   Median_Return_Pct |   Total_Approx_Return_Pct |   Profit_Factor |   Max_Drawdown_Pct |   DD_Adjusted_Return |   Whipsaw_Trades_Count |   Whipsaw_Trades_Pct |   Avg_Holding_Days |   Max_Holding_Days |   Stop_Exits |   Trend_Exits |   Time_Stop_Exits |   Breakout_Failure_Exits |   Buy_Hold_Return_Pct |
|:----------|---------:|------------------------:|---------------:|-----------------:|--------------------:|--------------------------:|----------------:|-------------------:|---------------------:|-----------------------:|---------------------:|-------------------:|-------------------:|-------------:|--------------:|------------------:|-------------------------:|----------------------:|
| Variant_A |     1301 |                    7.7  |          35.74 |             2.51 |               -2.95 |                   3269.78 |            1.73 |              85.18 |                 0.03 |                    385 |                29.59 |               44.4 |                263 |          619 |           622 |                33 |                        0 |                173.16 |
| Variant_B |     1657 |                    9.8  |          34.88 |             1.89 |               -3.6  |                   3127.63 |            1.52 |              94.84 |                 0.02 |                    541 |                32.65 |               42.3 |                322 |          914 |           662 |                43 |                        0 |                173.16 |
| Variant_C |     1551 |                    9.18 |          32.17 |             1.84 |               -3.07 |                   2846.7  |            1.6  |              78.97 |                 0.02 |                    573 |                36.94 |               40.2 |                322 |          611 |           905 |                21 |                        0 |                173.16 |
| Variant_D |     1554 |                    9.2  |          33.85 |             1.87 |               -3.72 |                   2910.78 |            1.51 |              91.65 |                 0.02 |                    500 |                32.18 |               42.6 |                322 |          881 |           626 |                43 |                        0 |                173.16 |
| Variant_E |     1391 |                    8.23 |          33.86 |             1.61 |               -3.61 |                   2242.12 |            1.44 |              93.52 |                 0.02 |                    444 |                31.92 |               42.1 |                322 |          723 |           605 |                38 |                        0 |                173.16 |
| Variant_F |     1772 |                   10.49 |          24.49 |             1.32 |               -1.87 |                   2331.26 |            1.58 |              91.02 |                 0.01 |                   1155 |                65.18 |               26   |                462 |          425 |             0 |                12 |                     1313 |                173.16 |

## Key Findings & Benchmarking
- **Best Strategy Variant:** `Variant_A` (Profit Factor: **1.73**)
- **Comparative Edge vs Supertrend:** **NO**
  *(Context: Supertrend champion Variant D demonstrated PF ~1.85, Avg Ret ~3.28%)*
- **Whipsaw & Failure Diagnostics:** Horizontal breakout models typically capture stronger immediate momentum thrusts, lowering rapid 10-day whipsaw probabilities when volume surge and RSI quality boundaries are rigorously enforced.

## Transparent Skipped Tickers Log
| Symbol   | Reason                       |
|:---------|:-----------------------------|
| LTIM     | Download Failed / Empty Data |

## Recommendation
**Strategic Status:** `IMPROVE VIA VOLUME EXPANSION QUALITY OR FUNDAMENTAL OVERLAYS`
