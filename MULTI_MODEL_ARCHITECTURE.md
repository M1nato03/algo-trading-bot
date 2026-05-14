# Multi-Model Architecture

This document defines the various model families within the algorithmic trading system, their interactions, data requirements, and current implementation status.

## System Interaction Flow
```text
Data (Price, Fundamentals, Sentiment) 
  → Research Models (Regime, Sector, Breadth) 
  → Execution Strategies (Pool B, Breakout) 
  → Quality Gates (Fundamental Scorecard, Volatility Check) 
  → Shadow Tracking (Hypothetical Positions) 
  → Review (AI Review Agent, Data Quality Agent) 
  → Human Decision (Review Checklist) 
  → Future Production Candidate
```

---

## Model Families

### 1. Pool B Dip-Buying Model
**Role:** Accumulate fundamentally strong, oversold stocks during broad market or sector-specific weakness.
- **Inputs:** Broad market regime, sector breadth, stock-level distance from SMA200, RSI.
- **Outputs:** T1/T2/T3 entry signals, candidate ranking.
- **Current Status:** Whole-market BEAR activation operational. Ranking and Emergency Vault rules implemented.
- **Risks:** Over-concentration in a collapsing sector; "falling knife" risk.
- **Can affect execution:** **Paper/Production** (Current whole-market version).
- **Future:** Sector-level activation via `sector_breadth_diagnostics.py`, volatility-aware tranche sizing, and exposure caps.

### 2. Breakout Momentum Model
**Role:** Identify stocks hitting 52-week (252D) highs with volume confirmation and trend support.
- **Inputs:** 252D High, Volume Multiplier, Trend (SMA alignment).
- **Outputs:** Breakout entry signals, exit target plans.
- **Current Status:** Config 466 optimized. Shadow tracking and trade plan generator operational.
- **Risks:** Whipsaws in choppy markets; chasing late-stage momentum.
- **Can affect execution:** **Shadow-only** (Requires forward-test evidence).
- **Future:** Multi-day forward testing and automated production migration criteria.

### 3. Fundamental Quality Model
**Role:** Provide a defensive gate to exclude technically attractive but fundamentally deteriorating stocks.
- **Inputs:** Quarterly reports, profit margins, debt ratios, revenue growth (Sector-Relative).
- **Outputs:** Quality grades (A-F), Fundamentally OK/Avoid status.
- **Current Status:** `Fundamental Scorecard v2` operational with sector-relative scoring.
- **Risks:** Stale quarterly data; sector-wide fundamental shifts.
- **Can affect execution:** **Research/Paper Gate**.
- **Future:** Sector-specific threshold refinement and integration with Valuation models.

### 4. Valuation / DCF / Reverse DCF Model
**Role:** Determine if a stock's current price implies realistic or over-optimistic future growth.
- **Inputs:** FCF, growth rates, discount rates, current market cap.
- **Outputs:** Implied Growth rate, Fair Value estimate.
- **Current Status:** **Not Built**. See `VALUATION_MODEL_DESIGN.md` for MVP design.
- **Risks:** Garbage-in/Garbage-out (GIGO) based on growth assumptions.
- **Can affect execution:** **Research Only** (Planned filter).
- **Future:** Build MVP for DCF and Reverse DCF to compare implied vs. historical growth.

### 5. Market Regime & Volatility Model
**Role:** provide high-level environmental awareness and risk-on/risk-off filters.
- **Inputs:** NIFTY breadth, India VIX, Zumbach path-dependent volatility metrics.
- **Outputs:** Market Regime (BULL/BEAR/NEUTRAL), Volatility State.
- **Current Status:** `Market Regime Critic Agent` and `Sector Breadth Diagnostics` operational.
- **Risks:** Lagging indicators in rapid V-shaped reversals.
- **Can affect execution:** **Research/Paper Gate**.
- **Future:** Sector-specific volatility states and regime contradiction warnings.

### 6. Sentiment / News Model
**Role:** Augment technical data with sentiment from news, social media, and broader market chatter.
- **Inputs:** News headlines, Social Media sentiment scores.
- **Outputs:** Sentiment polarity and intensity.
- **Current Status:** `sentiment_engine.py` and `social_sentiment.py` exist.
- **Risks:** High noise-to-signal ratio; manipulation of social data.
- **Can affect execution:** **Research Only**.
- **Future:** Verification of alpha-contribution; weight adjustment for noise reduction.

### 7. AI Review / Journal Model
**Role:** Post-hoc analysis of candidate performance and failure patterns.
- **Inputs:** Trade results, candidate lists, entry/exit logs.
- **Outputs:** Performance journal, failure pattern identification.
- **Current Status:** Deterministic `Breakout Review Agent` built.
- **Risks:** Over-analysis of random noise.
- **Can affect execution:** **Research Only** (Post-run analysis).
- **Future:** LLM-assisted failure mode analysis and post-trade journaling.

### 8. Data Quality / Infrastructure Model
**Role:** Ensure the integrity and freshness of the underlying data pipeline.
- **Inputs:** File timestamps, data completeness checks, error logs.
- **Outputs:** Data Quality Grade, Fail-safe alerts, Data Guard states.
- **Current Status:** `Data Quality Agent` and automated diagnostic runners operational.
- **Risks:** Silent failures if threshold-based checks are too loose; unadjusted corporate actions causing fake signals.
- **Can affect execution:** **Infrastructure Guardrail** (Planned for execution blocking).
- **Future:** `corporate_action_data_guard.py` for automated split/action detection, stale data detection improvements, and real-time fail-safe alerts.

---

## Golden Rule
> [!IMPORTANT]
> **No model family can directly place live trades.**
> All execution requires explicit human review against the `DAILY_REVIEW_CHECKLIST.md` and integration via the separate, hardened production router.

---

## Near-Term Roadmap
1. **Observation (Ongoing):** Monitor Breakout Shadow and Sector Breadth diagnostics for a minimum of 7-10 trading sessions.
2. **Data Integrity Guard:** Implement `research/corporate_action_data_guard.py` as an audit script.
3. **Valuation MVP:** Build a Valuation/Reverse DCF tool to identify "implied growth" on top-ranked candidates.
3. **Sector Refinement:** Optimize the `SECTOR_DIP_ACTIVE` thresholds based on historical sector-drawdown behavior.
4. **Journaling:** Implement the post-trade journaling agent once shadow positions provide sufficient sample data.
5. **Dashboard Integration:** Surface path-dependent volatility and sector activation states in `dashboard_v2.py`.
