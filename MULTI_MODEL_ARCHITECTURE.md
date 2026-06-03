# Multi-Model Architecture

This document defines the model families inside the algorithmic trading system, their interactions, their data requirements, and their current implementation status.

Historical P0/P1 remaining work is tracked in `docs/strategy_dossiers/P0_P1_REMAINING_ROADMAP_AUDIT.md`. The current master remaining-tasks ledger is `docs/strategy_dossiers/MASTER_REMAINING_TASKS_LEDGER.md`. Benchmark governance is defined in `docs/ops/BENCHMARK_GOVERNANCE_POLICY.md`. The cleaner current shadow-baseline candidate is `V0_8_SIMPLE_CORE`, but it remains restricted to shadow/research until freshness, corporate-action, PIT/survivorship, source-of-truth accounting, shadow-output isolation, cost, HMM, and Pool B certification checks are complete.

## System Interaction Flow

```text
Data (Price, Fundamentals, Sentiment)
  -> Research Models (Regime, Sector, Breadth)
  -> Execution Strategies (Pool A Champion, Pool B, Breakout)
  -> Strategy Health Monitor (ACTIVE / REDUCED / WATCH / DISABLED / RESEARCH_ONLY)
  -> Quality Gates (Fundamental Scorecard, Volatility Check, Data Guard)
  -> Shadow Tracking (Hypothetical Positions)
  -> Review (AI Review Agent, Data Quality Agent)
  -> Human Decision (Review Checklist)
  -> Future Production Candidate
```

---

## Model Families

### 0. Pool A Champion / Bull-Momentum Engine
**Role:** Allocate Pool A risk capital to the best proven bull/momentum engine.
- **Current benchmark label:** `PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS` for the Old Quant Sniper v8 walk-forward engine.
- **Current Challenger:** Config 466 breakout engine and any C466 variants.
- **Definition:** Pool A Champion is now a governance role, not a clean production label. Old Pool A remains the provisional benchmark, not a production-ready champion.
- **Evidence Standard:** A challenger must beat the old walk-forward engine on the same 2017-2026 battlefield with identical costs, benchmark, drawdown, and trade reporting.
- **Strategy Dossier:** `docs/strategy_dossiers/POOL_A_CHAMPION_PRESERVATION_PLAN.md`
- **Integration Design:** `docs/strategy_dossiers/OLD_POOL_A_CHAMPION_INTEGRATION_DESIGN.md`
- **Health Governance:** `docs/strategy_dossiers/STRATEGY_HEALTH_MONITOR_DESIGN.md`
- **Preserve:** ranked probability entries, SMA200-aware probability gates, ATR risk sizing, max position/capital caps, volume veto, hard TP/SL/time exits, and walk-forward discipline.
- **Can affect execution:** **Historical/provisional benchmark reference only** until central data-integrity checklist blockers clear. New reports must compare against NIFTY, raw Old Pool A, Old Pool A with a 20-25% survivorship haircut, and top-winner-removal stress interpretation.
- **Future:** Build `research/old_pool_a_champion_adapter.py` so the old champion can emit a normalized research-only interface before any router integration.

### 1. Pool B Dip-Buying Model
**Role:** Accumulate fundamentally strong, oversold stocks during broad market or sector-specific weakness.
- **Inputs:** Broad market regime, sector breadth, stock-level distance from SMA200, RSI.
- **Outputs:** T1/T2/T3 entry signals, candidate ranking.
- **Current governance scope:** `B_RECOVERY_TREND` is canonical research replay but remains `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS` and `RESEARCH_ONLY_NOT_PROMOTABLE`. Research reports and shadow comparison are allowed; tiny paper, real paper, ACTIVE allocation, and V0.8 Simple Core inclusion are blocked until the central checklist clears freshness, PIT/survivorship, corporate-action, close-execution, and default-variant blockers.
- **Current Status:** Whole-market BEAR activation operational. Ranking and Emergency Vault rules implemented.
- **Risks:** Over-concentration in a collapsing sector and falling-knife risk.
- **Can affect execution:** **Runtime/reporting only under existing safe paper context; not ACTIVE promotion and not router substrate** until central checklist clearance.
- **Future:** Sector-level activation via `sector_breadth_diagnostics.py`, volatility-aware tranche sizing, and exposure caps.

### 2. Breakout Momentum Model
**Role:** Identify stocks hitting 52-week (252D) highs with volume confirmation and trend support.
- **Inputs:** 252D High, Volume Multiplier, Trend via SMA alignment.
- **Outputs:** Breakout entry signals and exit target plans.
- **Current Status:** Config 466 optimized. Shadow tracking and trade plan generator operational.
- **Strategy Dossier:** `docs/strategy_dossiers/CONFIG_466_BREAKOUT_DOSSIER.md`
- **Complementary Design:** `docs/strategy_dossiers/CHOPPY_MARKET_COMPLEMENTARY_MODEL_DESIGN.md`
- **Risks:** Whipsaws in choppy markets and chasing late-stage momentum.
- **Can affect execution:** **Shadow-only** until forward-test evidence is stronger.
- **Future:** Multi-day forward testing and automated production migration criteria.

### 2A. Sector Rotation / Relative Strength Complement
**Role:** Complement Config 466 during choppy weak-bull environments where benchmark leadership rotates and individual 52-week breakouts fail.
- **Inputs:** Sector breadth, sector 20D/60D/120D momentum, sector SMA distance, sector volatility state, liquidity and data guards.
- **Outputs:** Top ranked sectors, sector exposure suggestion, and research-only sector watchlist.
- **Current Status:** `WATCH` candidate after daily MTM reconstruction and rebalance-frequency audit. Monthly remains the default; plain weekly overtraded badly.
- **Risks:** Sector leadership whipsaw, overfitting to 2022, and stale sector mappings.
- **Can affect execution:** **Shadow / tiny paper only** through Strategy Health governance; not `ACTIVE`.
- **Future:** Certify point-in-time sector constituents, survivorship bias, and corporate-action guard coverage before any larger router allocation.

### 3. Fundamental Quality Model
**Role:** Provide a defensive gate to exclude technically attractive but fundamentally deteriorating stocks.
- **Inputs:** Quarterly reports, profit margins, debt ratios, and revenue growth on a sector-relative basis.
- **Outputs:** Quality grades (A-F) and Fundamentally OK or Avoid status.
- **Current Status:** `Fundamental Scorecard v2` operational with sector-relative scoring.
- **Risks:** Stale quarterly data and sector-wide fundamental shifts.
- **Can affect execution:** **Research/Paper Gate**.
- **Future:** Sector-specific threshold refinement and integration with valuation models.

### 4. Valuation / DCF / Reverse DCF Model
**Role:** Determine if a stock's current price implies realistic or over-optimistic future growth.
- **Inputs:** FCF, growth rates, discount rates, and current market cap.
- **Outputs:** Implied growth rate and fair value estimate.
- **Current Status:** Not built as a production-grade engine.
- **Risks:** Garbage-in and garbage-out from weak assumptions.
- **Can affect execution:** **Research Only**.
- **Future:** Build MVP DCF and Reverse DCF to compare implied versus historical growth.

### 5. Market Regime and Volatility Model
**Role:** Provide high-level environmental awareness and risk-on/risk-off filters.
- **Inputs:** NIFTY breadth, India VIX, and path-dependent volatility metrics.
- **Outputs:** Market regime (BULL/BEAR/NEUTRAL) and volatility state.
- **Current Status:** `Market Regime Critic Agent` and `Sector Breadth Diagnostics` operational.
- **Risks:** Lagging indicators during rapid reversals.
- **Can affect execution:** **Research/Paper Gate**.
- **Future:** Sector-specific volatility states and regime contradiction warnings.

### 5B. HMM Regime Detector Challenger
**Role:** Detect hidden market regimes as a shadow routing/risk-posture signal, not direct trade alpha.
- **Inputs:** NIFTY return, rolling volatility, vol20/vol60 ratio, SMA50/SMA200 distance, 252D drawdown, 20D/60D/120D momentum, optional sector leadership churn, and optional India VIX.
- **Outputs:** Shadow regime labels such as `BULL_TREND`, `WEAK_BULL_CHOP`, `BEAR_CORRECTION`, and `HIGH_VOL_STRESS`.
- **Current Status:** `SHADOW_ONLY` after `reports/hmm/hmm_regime_detector_validation_report.md`. HMM_3_TRAIN_EXPANDING is strong in research, but HMM freshness is stale, central data integrity is FAIL, leakage is WARN, and switching stability is WARN.
- **Risks:** Overfitting, unstable state labels, lagging detection, too many switches, and worse bull participation than simple SMA/trend rules.
- **Can affect execution:** **No live execution.** It cannot place trades, cannot bypass Strategy Health Monitor, cannot override health caps, cannot override freshness/pre-execution validators, and cannot hard-gate routing. Its current allowed role is shadow annotation/dashboard warning/shadow-router simulation only.
- **Future:** Refresh HMM through current data, rerun freshness/data-integrity checks, then rerun validation before reconsidering advisor/scaler candidacy. Hard-gate authority remains blocked.

### 5A. Strategy Health Monitor / Router Governance
**Role:** Decide whether each engine is allowed normal allocation, capped allocation, shadow-only treatment, or zero allocation.
- **Inputs:** Trailing returns, drawdown, benchmark-relative excess, regime-specific behavior, underperformance streak, turnover, friction drag, and data freshness or quality status.
- **Outputs:** `ACTIVE`, `REDUCED`, `WATCH`, `DISABLED`, `RESEARCH_ONLY`.
- **Current Status:** Research monitor implemented. `LOW_VOL_SECTOR_ROTATION` is now classified as `WATCH` when daily MTM and rebalance audit outputs are present.
- **Design Dossier:** `docs/strategy_dossiers/STRATEGY_HEALTH_MONITOR_DESIGN.md`
- **Can affect execution:** **Future Router Governance Only** after research-only implementation and validation.
- **Future:** Add rolling Strategy Health history and research-only router simulations that enforce `WATCH` caps without changing production routing.

### 6. Sentiment / News Model
**Role:** Augment technical data with sentiment from news, social media, and broader market chatter.
- **Inputs:** News headlines and social sentiment scores.
- **Outputs:** Sentiment polarity and intensity.
- **Current Status:** `sentiment_engine.py` and `social_sentiment.py` exist.
- **Risks:** High noise-to-signal ratio and manipulation risk.
- **Can affect execution:** **Research Only**.
- **Future:** Verify alpha contribution before any serious weighting.

### 7. AI Review / Journal Model
**Role:** Post-hoc analysis of candidate performance and failure patterns.
- **Inputs:** Trade results, candidate lists, and entry or exit logs.
- **Outputs:** Performance journal and failure-pattern identification.
- **Current Status:** Deterministic `Breakout Review Agent` built.
- **Risks:** Over-analysis of random noise.
- **Can affect execution:** **Research Only** as post-run analysis.
- **Future:** LLM-assisted failure mode analysis and post-trade journaling.

### 8. Data Quality / Infrastructure Model
**Role:** Ensure the integrity and freshness of the underlying data pipeline.
- **Inputs:** File timestamps, completeness checks, and error logs.
- **Outputs:** Data quality grade, fail-safe alerts, and Data Guard states.
- **Current Status:** `Data Quality Agent` and automated diagnostic runners operational.
- **Risks:** Silent failures if thresholds are too loose, and unadjusted corporate actions causing fake signals.
- **Can affect execution:** **Infrastructure Guardrail**.
- **Future:** `corporate_action_data_guard.py` for automated split and action detection, stale-data detection improvements, and real-time fail-safe alerts.

---

## Golden Rule

> [!IMPORTANT]
> No model family can directly place live trades.
> All execution requires explicit human review against the `DAILY_REVIEW_CHECKLIST.md` and integration via the separate, hardened production router.

---

## Near-Term Roadmap

| # | Task | Status |
|---|------|--------|
| 1 | Monitor Breakout Shadow and Sector Breadth diagnostics for 7-10 sessions | Ongoing |
| 2 | Data Integrity Guard (`research/corporate_action_data_guard.py`) | Complete - step 1 of daily pre-flight chain |
| 3 | Valuation / Reverse DCF MVP (`research/valuation_reverse_dcf_mvp.py`) | Complete - integrated into pipeline |
| 4 | Universe Expansion and Sector Coverage Review | Designed - `UNIVERSE_EXPANSION_REVIEW_DESIGN.md`; next: `research/universe_coverage_audit.py` |
| 5 | Sector Refinement: `SECTOR_DIP_ACTIVE` threshold optimization | Requires expanded universe coverage first |
| 6 | Post-trade journaling agent | Pending sufficient shadow position sample data |
| 7 | Dashboard: surface path-dependent volatility and sector activation states | Planned |
| 8 | Strategy Health Monitor / Router Governance | Implemented as research governance - `docs/strategy_dossiers/STRATEGY_HEALTH_MONITOR_DESIGN.md`; next: rolling health history plus cost/freshness-aware status rules |
| 9 | HMM Regime Detector Challenger | SHADOW_ONLY - `docs/strategy_dossiers/HMM_REGIME_DETECTOR_VALIDATION.md`; next: refresh HMM chain and rerun freshness/integrity validation before reconsidering advisor/scaler status |
| 10 | Master Remaining Tasks Ledger | Current ordering source - `docs/strategy_dossiers/MASTER_REMAINING_TASKS_LEDGER.md`; next: workflow verification, shadow-output isolation, stale-signal validator, data freshness closure, corporate-action checklist closure, Pool B certification, HMM checklist, then v0.8 readiness |

> [!NOTE]
> Universe Expansion (item 4) is a prerequisite for Pool B sector-level activation (item 5).
> No sector activation can be safely enabled until the expanded universe has at least 5 Tier A/B verified symbols per sector.

**Decision Matrix:** `docs/strategy_dossiers/MULTI_MODEL_DECISION_MATRIX.md` - mapping market regimes to preferred research models.
