# Breakout Shadow Tracker Report
**Generated on:** 2026-05-13 15:56:44
**Target Configuration:** Config ID 466 (252-day high break, 1.5x Vol, SMA50/200, ATR Exits)

> [!WARNING]  
> **SHADOW TRACKING ONLY:** This script operates exclusively in research mode. It evaluates structural conditions and identifies hypothetical entry signals. It does **NOT** mutate the production portfolio, update JSON state, or route execution orders.

## Scan Summary
- **Symbols Scanned:** 169
- **Skipped Symbols (Data Errors):** 1
- **Candidates Found Today:** 5

## Top 10 Breakout Candidates Today
|   candidate_rank | ticker    |   day_high |   close |   high_252d | failed_intraday_breakout   |   distance_to_252d_high_pct |   volume_ratio |   stop_distance_pct | risk_bucket   |
|-----------------:|:----------|-----------:|--------:|------------:|:---------------------------|----------------------------:|---------------:|--------------------:|:--------------|
|                1 | SAIL      |     202.35 |  201.31 |      190.5  | False                      |                        5.67 |           5.94 |                6.06 | medium        |
|                2 | IDEA      |      12.96 |   12.83 |       12.8  | False                      |                        0.23 |           2.74 |                8.51 | high          |
|                3 | TATASTEEL |     220.91 |  219.62 |      219.2  | False                      |                        0.19 |           1.93 |                4    | low           |
|                4 | NMDC      |      91.8  |   91.11 |       92.77 | False                      |                       -1.79 |           1.74 |                5.1  | medium        |
|                5 | MCX       |    3265    | 3204.2  |     3256    | True                       |                       -1.59 |           1.57 |                5.98 | medium        |

## Configuration 466 Recap
- **Breakout Level:** Close >= 98% of 252-day rolling high
- **Volume Filter:** Breakout day volume > 1.5x of the 20-day moving average
- **Trend Filter:** Close > SMA50 AND SMA50 > SMA200
- **Risk Parameters:** 
  - Capital Protection (Hard Stop): Entry - 2x ATR
  - Dynamic Exit (Trailing Stop): Entry - 3x ATR (activated when trend climbs)
  
## Limitations
- Signal generation relies on EOD (End of Day) data approximation via yfinance. The report includes the daily high/low/open/close context, but it is not a live intraday feed.
- The 1.5x volume trigger requires full daily volume; running this mid-day may yield false negatives.
