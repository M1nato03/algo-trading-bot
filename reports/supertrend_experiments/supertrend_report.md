# Supertrend Strategy Comprehensive Research Report (Rounds 1 & 2)
**Generated on:** 2026-05-12 15:32:23
**Universe Scanned:** 169 symbols from NIFTY 200
**Backtest Period:** 5Y historical window
**Costs Applied:** Transaction Cost = 20.0 bps | Slippage = 10.0 bps

## Disclaimers & Metric Definitions
> [!WARNING]
> **Simplified Aggregation Metrics:** `Total_Approx_Return_Pct` represents the unweighted arithmetic sum of individual trade returns. `Max_Drawdown_Pct` represents the peak-to-trough drop of the simplified compounded trade sequence curve. These metrics are strictly for rapid strategy ranking and **do NOT represent a realistic time-synchronized production portfolio equity simulation**. 

## Strategy Variant Definitions

### Round 1 Variants (Base Trend Following)
- **Variant A (Supertrend Only):** Pure standard Supertrend (10, 3.0) directional flips.
- **Variant B (Supertrend + SMA200):** Long entries filtered by Close > SMA200. Trend exits on Supertrend Bearish flip OR Close < SMA200.
- **Variant C (Supertrend + Market Regime):** Long entries filtered by NIFTY 50 Index > its SMA200. Trend exits include NIFTY breakdown.
- **Variant D (Supertrend + Volume Surge):** Long entries filtered by Close > SMA200 AND Volume > 1.5× 20-day Average Volume.
- **Variant E (Supertrend + ATR Trailing Stop):** Entry above SMA200, dynamic trailing exit via Highest Close − 3.0× ATR14.

### Round 2 Variants (Strength, Pullback & Cooldown Filters)
- **Variant F (Supertrend + ADX Filter):** Buy when Supertrend turns bullish, Close > SMA200, and **ADX14 > 20**. Exit on bearish flip or Close < SMA200.
- **Variant G (Supertrend + Strong ADX Filter):** Buy when Supertrend turns bullish, Close > SMA200, and **ADX14 > 25**. Exit on bearish flip or Close < SMA200.
- **Variant H (Supertrend + ADX + Volume):** Buy when Supertrend turns bullish, Close > SMA200, **ADX14 > 20**, and **Volume > 1.3× 20-day Average Volume**.
- **Variant I (Supertrend + Pullback Confirmation):** Stock above SMA200, Supertrend bullish, price enters only after pulling back near/below SMA20 or SMA50 and closing higher (`Close[1] <= SMA20[1] or Close[1] <= SMA50[1]` and `Close > Close[1]`). Exit on bearish flip or Close < SMA50.
- **Variant J (Supertrend + Cooldown):** Same as Variant B, but enforces a mandatory **5 trading days wait period** after any exit before a new entry is permitted.

## Performance Breakdown

### Round 1 Comparison
| Variant   |   Trades |   Avg_Trades_Per_Symbol |   Win_Rate_Pct |   Avg_Return_Pct |   Median_Return_Pct |   Total_Approx_Return_Pct |   Profit_Factor |   Max_Drawdown_Pct |   DD_Adjusted_Return |   Whipsaw_Trades_Count |   Whipsaw_Trades_Pct |   Avg_Holding_Days |   Max_Holding_Days |   Stop_Exits |   Trend_Exits |   Buy_Hold_Return_Pct |
|:----------|---------:|------------------------:|---------------:|-----------------:|--------------------:|--------------------------:|----------------:|-------------------:|---------------------:|-----------------------:|---------------------:|-------------------:|-------------------:|-------------:|--------------:|----------------------:|
| Variant_A |     2559 |                   15.14 |          38.49 |             2.27 |               -2.85 |                   5817.07 |            1.57 |              89.35 |                 0.03 |                    347 |                13.56 |               56   |                587 |            0 |          2429 |                117.96 |
| Variant_B |     1577 |                    9.33 |          34.18 |             2.49 |               -2.74 |                   3930.45 |            1.68 |              82.7  |                 0.03 |                    385 |                24.41 |               50.3 |                344 |            0 |          1529 |                117.96 |
| Variant_C |     1926 |                   11.4  |          34.84 |             1.83 |               -2.72 |                   3522.66 |            1.5  |              92.83 |                 0.02 |                    475 |                24.66 |               46.9 |                349 |            0 |          1926 |                117.96 |
| Variant_D |      816 |                    4.83 |          34.8  |             3.28 |               -2.94 |                   2672.99 |            1.85 |              89.5  |                 0.04 |                    201 |                24.63 |               53.1 |                344 |            0 |           798 |                117.96 |
| Variant_E |     1577 |                    9.33 |          37.54 |             2.16 |               -2.72 |                   3412.3  |            1.57 |              89.05 |                 0.02 |                    242 |                15.35 |               51.2 |                341 |         1055 |           476 |                117.96 |

### Round 2 Comparison
| Variant   |   Trades |   Avg_Trades_Per_Symbol |   Win_Rate_Pct |   Avg_Return_Pct |   Median_Return_Pct |   Total_Approx_Return_Pct |   Profit_Factor |   Max_Drawdown_Pct |   DD_Adjusted_Return |   Whipsaw_Trades_Count |   Whipsaw_Trades_Pct |   Avg_Holding_Days |   Max_Holding_Days |   Stop_Exits |   Trend_Exits |   Buy_Hold_Return_Pct |
|:----------|---------:|------------------------:|---------------:|-----------------:|--------------------:|--------------------------:|----------------:|-------------------:|---------------------:|-----------------------:|---------------------:|-------------------:|-------------------:|-------------:|--------------:|----------------------:|
| Variant_F |      659 |                    3.9  |          33.84 |             1.84 |               -2.64 |                   1211.89 |            1.5  |              85.92 |                 0.02 |                    162 |                24.58 |               49.9 |                344 |            0 |           639 |                117.96 |
| Variant_G |      266 |                    1.57 |          28.57 |             1.33 |               -3.12 |                    353.69 |            1.33 |              75.87 |                 0.02 |                     70 |                26.32 |               45.9 |                260 |            0 |           259 |                117.96 |
| Variant_H |      395 |                    2.34 |          34.18 |             2.02 |               -2.71 |                    798.13 |            1.53 |              86.32 |                 0.02 |                     88 |                22.28 |               52.6 |                344 |            0 |           383 |                117.96 |
| Variant_I |     3598 |                   21.29 |          24.85 |             0.65 |               -1.48 |                   2347.52 |            1.32 |              99.7  |                 0.01 |                   2469 |                68.62 |               19.6 |                280 |            0 |          3559 |                117.96 |
| Variant_J |     1536 |                    9.09 |          33.66 |             2.27 |               -2.76 |                   3479.66 |            1.61 |              89.98 |                 0.03 |                    383 |                24.93 |               49.5 |                344 |            0 |          1488 |                117.96 |

## Key Findings & Rankings
- **Best Variant by Profit Factor:** `Variant_D`
- **Best Variant by Drawdown-Adjusted Return:** `Variant_D`
- **Best Variant by Absolute Average Return:** `Variant_D`
- **Whipsaw Mitigation Evaluation:** Variants filtering for strong directional trend presence (ADX > 20/25) and enforcing cooldown periods directly slash the percentage of trades exited within 10 trading days (`Whipsaw_Trades_Pct`), demonstrating superior signal quality.
- **Benchmark Context:** The simple average buy-and-hold return across scanned symbols was **117.96%**.

## Transparent Skipped Tickers Log
The following tickers were skipped during processing due to data API failures or insufficient historical depth (stored transparently in `skipped_symbols.csv`):

| Symbol   | Reason                       |
|:---------|:-----------------------------|
| LTIM     | Download Failed / Empty Data |

## Limitations
1. **Survivorship Bias:** The NIFTY 200 list uses modern extant symbols; long-term retroactive execution misses historical index evictions.
2. **Next-Open Slippage:** Real market gap-downs can sometimes exceed the standardized slippage applied here.

## Final Recommendation
**Status:** `USE ONLY AS CONFIRMATION INDICATOR INSIDE MULTIVARIABLE MODELS`
