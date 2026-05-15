# Defensive Cash Allocation Experiment Spec

**Status:** Implementation Spec for Research Only

---

## 1. Objective
Build a research-only model that controls portfolio exposure during choppy, weak-bull, and high-churn regimes (like 2022). The goal is to provide a "stand-down" mechanism when multiple alpha models (Breakout, Sector Rotation) are simultaneously failing due to lack of stable market leadership.

## 2. Market States
The experiment will classify every trading day into one of the following states:

- **NORMAL_RISK_ON**: The default state for constructive bull markets.
- **REDUCED_EXPOSURE**: Cautionary state where leadership is rotating and short-term trends are weak.
- **DEFENSIVE_CASH**: Defensive state where risk is elevated, churn is high, and alpha models are underperforming.
- **NO_NEW_ENTRIES**: Critical risk/data failure state; freeze all new capital deployment.

## 3. Inputs
The experiment script `research/defensive_cash_allocation_experiment.py` should utilize:

- **NIFTY close vs SMA50 / SMA200**: Trend alignment indicators.
- **NIFTY 20D / 60D return**: Short and medium-term momentum.
- **vol20 / vol60 ratio**: Zumbach-style path-dependent volatility ratio.
- **Sector leadership rotation count**: Number of top-sector changes in a rolling 30-day window.
- **Sector Breadth**: Percentage of sectors with positive 60D return and percentage above their respective SMAs.
- **Failed Breakout Rate**: (Optional) Cluster failure rate from Config 466 logs if available.
- **Data Quality State**: Current grade from the Data Quality Agent (must be OK for active states).

## 4. State Rules (Initial Draft)

### NORMAL_RISK_ON
- NIFTY > SMA50 AND NIFTY > SMA200.
- vol20 / vol60 < 1.1 (Low or cooling volatility).
- Sector breadth healthy (> 60% sectors positive 60D).

### REDUCED_EXPOSURE
- NIFTY > SMA200 BUT NIFTY < SMA50.
- Sector leadership rotation count > 2 per month.
- Mixed breadth (40% - 60% sectors positive).

### DEFENSIVE_CASH
- NIFTY trend unclear (repeatedly crossing SMA50).
- Weak sector persistence (leaders change weekly).
- vol20 / vol60 > 1.0 (Volatility accelerating or stable at high levels).
- (Optional) > 50% breakout signals failed in the trailing 10 days.

### NO_NEW_ENTRIES
- vol20 / vol60 > 1.3 (High volatility / panic).
- Data Quality Agent state = FAIL or WARN.
- Unstable crash regime (NIFTY < SMA200 and falling sharply).
- Major corporate action/data guard issues.

## 5. Exposure Caps
- **NORMAL_RISK_ON**: 80% – 100% of baseline sizing.
- **REDUCED_EXPOSURE**: 40% – 60% of baseline sizing.
- **DEFENSIVE_CASH**: 0% – 30% of baseline sizing.
- **NO_NEW_ENTRIES**: 0% (Stop all new trades).

## 6. Backtest Methodology
The backtest will use a daily regime classification to apply overlays to existing research results.

**Comparison Cases**:
1. Config 466 (Baseline).
2. LOW_VOL_SECTOR_FILTER (Baseline).
3. Config 466 + Defensive Cash Overlay.
4. Sector Rotation + Defensive Cash Overlay.
5. Combined Alpha Model + Defensive Cash Overlay.

## 7. Metrics
- **Total Return / CAGR**
- **Max Drawdown %**
- **Return / Drawdown Score** (Mar Ratio)
- **2022 Return %** (The target failure window)
- **2022 Excess vs NIFTY**
- **Win Rate %** across all states.
- **Exposure Days** by state.
- **Avoided Loss Estimate**: Profit saved by avoiding trades in DEFENSIVE_CASH.
- **Missed Upside Estimate**: Potential gains missed in REDUCED_EXPOSURE.

## 8. Outputs
The script must generate:
- `reports/defensive_cash/defensive_cash_state_history.csv`
- `reports/defensive_cash/defensive_cash_overlay_results.csv`
- `reports/defensive_cash/defensive_cash_yearly.csv`
- `reports/defensive_cash/defensive_cash_report.md`

## 9. Success Criteria
- Significant improvement in 2022 return or drawdown compared to alpha models alone.
- Preservation of at least 80% of 2023 bull-market upside.
- Reduction in overall portfolio maximum drawdown.
- Improvement in the Return/Drawdown (Mar) ratio.

## 10. Failure Criteria
- Model performs well in 2022 only through extreme parameter overfitting.
- Model misses the majority of clean bull market gains due to excessive caution.
- "State Churn": The model switches states too frequently (multiple times per week).
- Lookahead bias detected in any regime indicator.

## 11. Lookahead Safety
**Critical Rule**: All signals must be computed using only data available up to the close of the previous day (T-1). No future prices, breadth metrics, or regime tags from day T may be used to determine the exposure cap for day T.

## 12. Relationship to Other Models
- **Config 466**: Remains the high-confidence breakout engine for CLEAN_BULL.
- **Low-vol Sector Rotation**: Remains the tactical leadership model for rotation environments.
- **Defensive Cash Allocation**: Acts as the "Governor" or "Circuit Breaker" that controls the capital flow to both models.
- **Pool B**: Continues to handle the BEAR/DIP regimes (NIFTY < SMA200).

## 13. Next Task
**research/defensive_cash_allocation_experiment.py** — Implementation of the scoring and state-transition engine defined in this spec.

---
*Research only. No production changes.*
