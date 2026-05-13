# Breakout Trade Plan Report
**Generated on:** 2026-05-13 15:56:46

> [!WARNING]
> **SHADOW / RESEARCH ONLY:** This document represents hypothetical trade plans based on structural edge. It does NOT place real orders, alert Telegram, or modify production JSON states.

## Summary
- **Total Candidates Processed:** 5
- **Action Breakdown:**
  - READY_IF_TRIGGERED: 2
  - WATCH: 2
  - AVOID_HIGH_RISK: 1

### Special Note on MCX
MCX was processed and classified as **FAILED_INTRADAY_BREAKOUT**. 
- Day High: 3265.0
- 252D High: 3256.0
- Current Close: 3204.2
- Assigned Action: **WATCH**
- Entry Trigger: Reclaim and close above 252D high

## Top Trade Plans
| ticker    | breakout_status          | position_risk_note   | action             | entry_trigger                                                          |
|:----------|:-------------------------|:---------------------|:-------------------|:-----------------------------------------------------------------------|
| SAIL      | CLEAN_BREAKOUT           | MEDIUM               | READY_IF_TRIGGERED | Next-day continuation above current close or hold above breakout level |
| IDEA      | CLEAN_BREAKOUT           | HIGH                 | AVOID_HIGH_RISK    | Next-day continuation above current close or hold above breakout level |
| TATASTEEL | CLEAN_BREAKOUT           | LOW                  | READY_IF_TRIGGERED | Next-day continuation above current close or hold above breakout level |
| NMDC      | NEAR_BREAKOUT            | MEDIUM               | WATCH              | Close above 252D high                                                  |
| MCX       | FAILED_INTRADAY_BREAKOUT | MEDIUM               | WATCH              | Reclaim and close above 252D high                                      |