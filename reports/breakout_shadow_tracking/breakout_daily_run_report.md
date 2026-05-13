# Breakout Daily Run Report
**Generated on:** 2026-05-13 15:57:57

> [!WARNING]
> **RESEARCH ONLY:** This runner executes the breakout shadow tracking workflow. It does NOT mutate the live portfolio or dispatch real orders.

## Pipeline Status
- `research\breakout_shadow_tracker.py`: **PASS**
- `research\breakout_trade_plan_generator.py`: **PASS**
- `research\fundamental_scorecard.py --max-symbols 200`: **PASS**
- `research\breakout_shadow_position_tracker.py`: **PASS**

## Summary Metrics
- **Candidates Found:** 5
- **Trade Plan Actions:**
  - READY_IF_TRIGGERED: 2
  - WATCH: 2
  - AVOID_HIGH_RISK: 1

- **New Shadow Positions Opened:** 0
- **Currently Open Shadow Positions:** 0
- **Shadow Positions Closed Today:** 0

## Top Candidates / Plans
| ticker    | breakout_status          | action             |   final_fundamental_score | grade   | recommendation         |
|:----------|:-------------------------|:-------------------|--------------------------:|:--------|:-----------------------|
| SAIL      | CLEAN_BREAKOUT           | READY_IF_TRIGGERED |                   29.3396 | D       | AVOID_FUNDAMENTAL_RISK |
| IDEA      | CLEAN_BREAKOUT           | AVOID_HIGH_RISK    |                    0      | D       | AVOID_FUNDAMENTAL_RISK |
| TATASTEEL | CLEAN_BREAKOUT           | READY_IF_TRIGGERED |                   31.0587 | D       | AVOID_FUNDAMENTAL_RISK |
| NMDC      | NEAR_BREAKOUT            | WATCH              |                   56.6758 | C       | WATCH_WITH_CAUTION     |
| MCX       | FAILED_INTRADAY_BREAKOUT | WATCH              |                   75.4551 | A       | FUNDAMENTALLY_OK       |

### MCX Status
- **Technical Status:** FAILED_INTRADAY_BREAKOUT (WATCH)
- **Fundamental Score:** 75.5
- **Grade:** A
- **Recommendation:** FUNDAMENTALLY_OK
