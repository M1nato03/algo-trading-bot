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

### 0. Pool A Champion / Bull-Momentum Engine
**Role:** Allocate Pool A risk capital to the best proven bull/momentum engine.
- **Current Champion:** Old Quant Sniper v8 walk-forward engine.
- **Current Challenger:** Config 466 breakout engine and any C466 variants.
- **Definition:** Pool A Champion is the best proven bull/momentum engine. It is **not automatically C466**.
- **Evidence Standard:** A challenger must beat the old walk-forward engine on the same 2017-2026 battlefield with identical costs, benchmark, drawdown, and trade reporting.
- **Strategy Dossier:** `docs/strategy_dossiers/POOL_A_CHAMPION_PRESERVATION_PLAN.md`
- **Integration Design:** `docs/strategy_dossiers/OLD_POOL_A_CHAMPION_INTEGRATION_DESIGN.md`
- **Preserve:** ranked probability entries, SMA200-aware probability gates, ATR risk sizing, max position/capital caps, volume veto, hard TP/SL/time exits, and walk-forward discipline.
- **Can affect execution:** **Paper/Champion Reference** until a challenger is promoted by evidence.
- **Future:** Build `research/old_pool_a_champion_adapter.py` so the old champion can emit a normalized research-only interface before any router integration.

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
- **Strategy Dossier:** `docs/strategy_dossiers/CONFIG_466_BREAKOUT_DOSSIER.md`
- **Complementary Design:** `docs/strategy_dossiers/CHOPPY_MARKET_COMPLEMENTARY_MODEL_DESIGN.md`
- **Risks:** Whipsaws in choppy markets; chasing late-stage momentum.
- **Can affect execution:** **Shadow-only** (Requires forward-test evidence).
- **Future:** Multi-day forward testing and automated production migration criteria.

### 2A. Sector Rotation / Relative Strength Complement
**Role:** Complement Config 466 during choppy weak-bull environments where benchmark leadership rotates and individual 52-week breakouts fail.
- **Inputs:** Sector breadth, sector 20D/60D/120D momentum, sector SMA distance, sector volatility state, liquidity/data guards.
- **Outputs:** Top ranked sectors, sector exposure suggestion, research-only sector watchlist.
- **Current Status:** Designed only. See `docs/strategy_dossiers/CHOPPY_MARKET_COMPLEMENTARY_MODEL_DESIGN.md`.
- **Risks:** Sector leadership whipsaw, overfitting to 2022, stale sector mappings.
- **Can affect execution:** **Research Only**.
- **Future:** Build `research/sector_rotation_relative_strength_experiment.py` and test 2022 first.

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

| # | Task | Status |
|---|------|--------|
| 1 | Monitor Breakout Shadow & Sector Breadth diagnostics for 7–10 sessions | 🔄 Ongoing |
| 2 | Data Integrity Guard (`research/corporate_action_data_guard.py`) | ✅ Complete — Step 1 of daily pre-flight chain |
| 3 | Valuation / Reverse DCF MVP (`research/valuation_reverse_dcf_mvp.py`) | ✅ Complete — integrated into pipeline |
| 4 | **Universe Expansion & Sector Coverage Review** | ✅ Designed — `UNIVERSE_EXPANSION_REVIEW_DESIGN.md`; next: `research/universe_coverage_audit.py` |
| 5 | Sector Refinement: `SECTOR_DIP_ACTIVE` threshold optimisation | 🔲 Requires expanded universe coverage first |
| 6 | Post-trade journaling agent | 🔲 Pending sufficient shadow position sample data |
| 7 | Dashboard: surface path-dependent volatility & sector activation states | 🔲 Planned |

> [!NOTE]
> Universe Expansion (item 4) is a **prerequisite** for Pool B sector-level activation (item 5).
> No sector activation can be safely enabled until the expanded universe has ≥ 5 Tier A/B verified symbols per sector.
**Decision Matrix:** `docs/strategy_dossiers/MULTI_MODEL_DECISION_MATRIX.md` – mapping market regimes to preferred research models.
