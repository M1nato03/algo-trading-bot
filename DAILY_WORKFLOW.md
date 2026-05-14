# Daily Research Workflow
**Automation Guide for Breakout Strategy Research**

This document outlines the procedure for running the breakout research pipeline daily to maintain shadow tracking and candidate journals.

## 1. Manual Execution
To run the pipeline manually from the terminal:
```powershell
# Navigate to project root
cd E:\Python\python_youtube\project

# Run the research daily runner
python research\run_breakout_research_daily.py
```

### Research Pipeline Chain (9 steps)
The runner executes these scripts in order:
```
1. research/corporate_action_data_guard.py --max-symbols 200   ← Pre-flight safety guard
2. research/breakout_shadow_tracker.py
3. research/breakout_trade_plan_generator.py
4. research/fundamental_scorecard_v2.py --max-symbols 200
5. research/valuation_reverse_dcf_mvp.py --max-symbols 200
6. research/breakout_shadow_position_tracker.py
7. research/breakout_review_agent.py
8. research/market_regime_critic_agent.py
9. research/data_quality_agent.py                              ← Validates all prior output
```

> [!NOTE]
> Step 1 (Corporate Action Guard) runs as a non-mutating pre-flight audit only.
> It does NOT affect Pool A or Pool B execution logic in any way.

## 2. Automated Execution (Batch File)
The script `run_breakout_daily.bat` is configured to run the pipeline with all safety gates armed (`TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false`).

To execute via batch file:
```cmd
run_breakout_daily.bat
```

## 3. Health Check Runner
Ensures all dependencies and system states are healthy.
- **Batch file:** `run_health_check.bat`
- **Log:** `logs\health_check_runner.log`
- **Safety:** Read-only. Safe to run anytime.

## 4. Pool B Dry-Run Preview
Previews Pool B candidate detection and ranking without placing trades or modifying state.
- **Batch file:** `run_pool_b_dry_run.bat`
- **Log:** `logs\pool_b_dry_run.log`
- **Safety:** Read-only. Safe to run anytime.

## 5. Main Paper Daily Runner
Executes the full paper-mode execution pipeline (Pool A + Pool B).
- **Batch file:** `run_main_paper_daily.bat`
- **Log:** `logs\main_paper_daily.log`
- **Safety:** 🔴 **CRITICAL RISK - MUTATES STATE.** Modifies `paper_trades.json` and `dip_buyer_trades.json`.
- **Note:** **MANUAL ONLY.** Do NOT schedule until at least 3–5 successful manual runs are verified. If automated in the future, it MUST be scheduled after 16:15 IST (Post-Market) to avoid mid-market volatility.

## 6. System Support Tasks
These tasks maintain data freshness and portfolio history.

### A. Sentiment Engine (3:30 PM IST)
- Updates risk scores and pump blacklists.
- **Run:** `python sentiment_engine.py` (via Task Scheduler)

### B. Portfolio Updater (3:45 PM IST)
- Records closing prices and daily P&L snapshots.
- **Run:** `python daily_updater.py` (via Task Scheduler)

## 7. Recommended Daily Schedule (IST)

| Time | Task Name | Runner / Script | Safety | Status |
| :--- | :--- | :--- | :--- | :--- |
| **15:00** | System Health Check | `run_health_check.bat` | ✅ Safe | **Scheduled** |
| **15:30** | Sentiment & Social | `sentiment_engine.py` | ✅ Safe | **Scheduled** |
| **15:45** | Portfolio Updater | `daily_updater.py` | ✅ Safe | **Scheduled** |
| **16:00** | Breakout Research | `run_breakout_daily.bat` | ✅ Safe | **Scheduled** |
| **16:15** | Main Paper Execution | `run_main_paper_daily.bat` | 🔴 Mutative | **MANUAL ONLY** |
| **16:30** | Accuracy Tracker | `model_accuracy_tracker.py` | ✅ Safe | **Scheduled** |

## 8. Pre-Flight Dependency (Robustness)
Before running `run_main_paper_daily.bat`, it is recommended to verify `logs\health_check_runner.log` shows `[SUCCESS]` for the current date.

## 9. Post-Run Verification
After the scheduled runs complete, use the [DAILY_REVIEW_CHECKLIST.md](file:///e:/Python/python_youtube/project/DAILY_REVIEW_CHECKLIST.md) for a structured audit of the following artifacts:

- **Primary Report:** [breakout_daily_run_report.md](file:///E:/Python/python_youtube/project/reports/breakout_shadow_tracking/breakout_daily_run_report.md)
- **Candidate Journal:** [breakout_candidate_journal.csv](file:///E:/Python/python_youtube/project/reports/breakout_reviews/breakout_candidate_journal.csv)
- **Scorecard v2:** [fundamental_scorecard_v2.csv](file:///E:/Python/python_youtube/project/reports/fundamental_scorecard/fundamental_scorecard_v2.csv)
- **Data Integrity Guard:** [corporate_action_data_guard_report.md](file:///E:/Python/python_youtube/project/reports/data_integrity/corporate_action_data_guard_report.md)
- **Manual Review Queue:** [symbol_manual_review_queue.csv](file:///E:/Python/python_youtube/project/reports/data_integrity/symbol_manual_review_queue.csv)
- **Data Health:** [data_quality_report.md](file:///E:/Python/python_youtube/project/reports/data_quality/data_quality_report.md)
- **Sentiment Scores:** `sentiment_scores.json`
- **Portfolio History:** `daily_prices.json`

## 10. Safety & Constraints
> [!CAUTION]
> **PAPER STATE MUTATION:**
> Any execution that modifies `paper_trades.json` or `dip_buyer_trades.json` must be intentional. Automated mutation carries the risk of stale data propagation. Always review `reports/data_quality/data_quality_report.md` before committing to a manual run.

> [!IMPORTANT]
> **RESEARCH VS PAPER:** 
> - `run_breakout_daily.bat` and `run_pool_b_dry_run.bat` are research-only and do not place trades.
> - `run_main_paper_daily.bat` **will place paper trades** and update JSON ledgers. It must remain manual for the stabilization phase.
