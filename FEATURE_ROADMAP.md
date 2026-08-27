# Quant Sniper v8 - Feature Roadmap

> ⚠️ **SUPERSEDED 2026-05-11.** Its items live in `E:/Python/quant_panel/tasks.jsonl` and the generated `TASKS.md`, where each state has been **verified against the code** instead of trusting a claimed status. Kept for the audit trail — it lists 97 features while `feature_registry.json` carries 120, and the two disagree on individual statuses. Its 13 unique rows (universe tiers, P4 research papers) were carried over.

Generated: 2026-05-11

This document is planning-only. It does not change production trading logic, live/paper behavior, ML models, entry rules, exit rules, or broker routing. For a high-level view of how different models interact, see `MULTI_MODEL_ARCHITECTURE.md`.

## Source Check

The exact earlier **39-feature backlog** was found in:

- `quant_sniper_master_backlog.md`

It was incorporated into `feature_registry.json` along with:

- current implemented Pool A / Pool B / regime / state features
- valuation model ideas
- AI/ML asset-management ideas
- technical strategy research ideas
- AI-agent observability ideas

Because the 39-feature list exists in the repo, no manual placeholder list was needed.

## Registry Summary

The machine-readable registry is:

- `feature_registry.json`

Summary counts:

| Group | Count |
|---|---:|
| Total catalogued features | 97 |
| P0 | 22 |
| P1 | 20 |
| P2 | 24 |
| P3 | 31 |
| Existing | 21 |
| Partial | 35 |
| Missing | 37 |
| Future | 4 |

Category counts:

| Category | Count |
|---|---:|
| technical | 18 |
| macro_regime | 6 |
| sentiment_event | 4 |
| fundamental_valuation | 8 |
| portfolio_risk | 19 |
| execution_state | 18 |
| ai_ml_derived | 12 |
| agent_observability | 12 |

## Current System Baseline

Current active/stabilized pieces:

- Pool A legacy momentum / ML-ranked paper engine.
- Pool A defensive Gold/Debt behavior in BEAR regime.
- Pool A XGBoost daily scanner that creates a trade sheet, but does not yet mutate production state.
- Pool B bear-market dip buyer using SMA200 tranche entries.
- Pool B candidate ranking, dry-run mode, emergency vault logic, and minimum meaningful trade-size filter.
- Pool B exit-rule experiment framework in `research/pool_b_exit_experiment.py`.
- Regime detection through `regime_manager.py` and `master_regime.json`.
- JSON state hardening through `runtime_utils.py`.
- Live-trading gate requiring both `TRADING_MODE=live` and `LIVE_TRADING_ENABLED=true`.

Production logic remains unchanged by this roadmap.

## Strategy Dossiers

Detailed research evidence for promoted strategy candidates is tracked under `docs/strategy_dossiers/`.

- Config 466 breakout dossier: `docs/strategy_dossiers/CONFIG_466_BREAKOUT_DOSSIER.md`
  - Current verdict: strong signal quality, promising with regime filters, not production-ready.
  - Recommended mode: research / shadow / paper-only.
- Pool A Champion preservation plan: `docs/strategy_dossiers/POOL_A_CHAMPION_PRESERVATION_PLAN.md`
  - Current verdict: old walk-forward engine is `PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS`, not a clean production-ready champion.
  - Recommended mode: preserve raw Old Pool A as a historical reference, compare challengers against NIFTY, raw Old Pool A, a 20-25% haircut Old Pool A reference, and top-winner-removal stress interpretation.
- Old Pool A Champion integration design: `docs/strategy_dossiers/OLD_POOL_A_CHAMPION_INTEGRATION_DESIGN.md`
  - Current verdict: integrate the old champion through a research-only adapter interface before any router or dashboard execution changes.
  - Recommended next script: `research/old_pool_a_champion_adapter.py`.
- Strategy Health Monitor and Router Governance design: `docs/strategy_dossiers/STRATEGY_HEALTH_MONITOR_DESIGN.md`
  - Current verdict: governance monitor exists and controls daily routing; Low-Vol Sector Rotation promoted to `WATCH`.
  - Recommended next script: completed via `research/full_system_historical_replay_v0.py` v0.6.
- Choppy weak-bull complementary model design: `docs/strategy_dossiers/CHOPPY_MARKET_COMPLEMENTARY_MODEL_DESIGN.md`
  - Current verdict: build Sector Rotation / Relative Strength research first.
  - Recommended mode: documentation / research-only.
- HMM regime detector research plan: `docs/strategy_dossiers/HMM_REGIME_DETECTOR_RESEARCH_PLAN.md`
  - Current verdict: `SHADOW_ONLY / HARD_GATE_BLOCKED` after `reports/hmm/hmm_regime_detector_validation_report.md`.
  - Recommended next step: refresh HMM chain, clear freshness/data-integrity blockers, and rerun validation before reconsidering advisor/scaler status.
- P0/P1 remaining roadmap audit: `docs/strategy_dossiers/P0_P1_REMAINING_ROADMAP_AUDIT.md`
  - Current verdict: v0.7 is the research baseline candidate, but P0 reliability work remains before any governance-baseline promotion.
  - Recommended next step: cross-engine turnover/cost sensitivity, data freshness rollout, corporate-action guard promotion checklist, Pool B certification, HMM persistence, then v0.8.
- Pool B current-universe governance scope: `docs/strategy_dossiers/POOL_B_CURRENT_UNIVERSE_GOVERNANCE_SCOPE.md`
  - Current verdict: Pool B `B_RECOVERY_TREND` remains `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS` and `RESEARCH_ONLY_NOT_PROMOTABLE`.
  - Permission: research reports and shadow comparison only; no tiny paper, ACTIVE label, or router inclusion until central checklist clears all blockers.
- Master remaining-tasks ledger: `docs/strategy_dossiers/MASTER_REMAINING_TASKS_LEDGER.md`
  - Current verdict: the active blocker stack is now data integrity, stale-signal prevention, source-of-truth accounting, workflow verification, and proof that shadow outputs cannot leak into execution.
  - Recommended next step: follow the ledger's exact next 20 tasks before any subscription/tooling migration or router promotion.

## Current P0/P1 Remaining Audit

The historical P0/P1 audit is tracked in `docs/strategy_dossiers/P0_P1_REMAINING_ROADMAP_AUDIT.md`.

The current master remaining-task ledger is tracked in `docs/strategy_dossiers/MASTER_REMAINING_TASKS_LEDGER.md`.

- Remaining P0 tasks in the master ledger: 18.
- Remaining P1 tasks in the master ledger: 19.
- Current cleaner shadow-baseline candidate: `V0_8_SIMPLE_CORE`, with restrictions.
- Immediate rule: do not treat Old Pool A, Pool B, v0.7, or v0.8 as production-ready until central data-integrity/freshness checklist clearance, source-of-truth accounting, shadow-output isolation, cost, PIT/survivorship, and certification checks are complete.

## Feature Implementation Order

### P0: Current Stability And Pool B Exit Experiments

These features protect the current paper system and support the next evidence-based Pool B exit decision.

| Feature | Status | Why It Is P0 |
|---|---|---|
| Strategy health monitor / router governance | existing | Prevents stale or underperforming engines from quietly receiving allocation forever and gives the router explicit promotion/demotion rules. |
| Pool A Champion preservation / old edge migration | existing (research/design) | Preserves raw Old Pool A as a provisional benchmark with survivorship/PIT warnings and prevents unproven C466/router changes from destroying known reference behavior. |
| Old Pool A Champion adapter interface | existing (research) | Converts the old champion into normalized candidate decisions without changing production execution. |
| Pool A legacy momentum rotation | existing | Must remain available for champion/challenger comparison. |
| Pool A defensive Gold/Debt rotation | existing | Core capital-preservation behavior. |
| Pool A XGBoost 20-day scanner | partial | New Pool A candidate engine; needs stability before execution. |
| Pool A daily trade sheet JSON | existing | Frontend/manual execution bridge. |
| Pool B SMA200 tranche entry system | existing | Current stabilized dip-buying engine. |
| Pool B candidate ranking | existing | Fixes alphabetic slot-filling behavior. |
| Pool B emergency vault | existing | Controls rescue capital for existing positions. |
| Pool B minimum meaningful trade value | existing | Prevents tiny noisy top-ups. |
| Pool B dry-run mode | existing | Allows read-only scanner verification. |
| Pool B exit experiment framework | existing | Needed before changing production exit logic. |
| Safe JSON state loading and atomic writes | existing | Prevents corrupted state files. |
| Live trading safety gate | existing | Prevents accidental broker orders. |
| Health check script | existing | Pre-run smoke validation. |
| Master regime cache | existing | Shared regime truth for pools. |
| Nifty SMA200 regime gate | existing | Core strategy on/off risk control. |
| Pool B current baseline exit | existing | Baseline for experiments. |
| Pool B recovery trend exit | partial | Research-only candidate exit rule. |
| Pool B hybrid partial exit | partial | Research-only candidate exit rule. |
| Trade reason logs | partial | Needed for review/debugging. |
| Rejection reason logs | partial | Needed for missed-trade analysis. |
| Data-quality flags | partial | Prevents silent scanner/universe failures. |
| Paper/live master toggle | existing | Must remain hardened. |

Near action:

1. Build cross-engine turnover/cost sensitivity reporting for v0.7 and all component sleeves. Completed via `research/turnover_cost_sensitivity_report.py` and `research/turnover_cost_model_sanity_audit.py`.
2. Roll out the Data Freshness Guard across major research reports and resolve current data-quality failures. Initial rollout completed via `research/research_data_freshness_rollout.py`; current stale gates must be resolved before promotion.
3. Create the Corporate Action/Data Guard promotion checklist before any broader router trust claim.
4. Run the deeper Pool B production-certification pass while keeping production Pool B exits unchanged.
   - Latest scope: Pool B remains current-universe research-only WATCH; next Pool B task is PIT universe reconstruction or explicit current-universe-only labeling.
5. HMM_3_TRAIN_EXPANDING persistence and validation are complete; current role is `SHADOW_ONLY`, not advisor/scaler, because freshness/integrity/leakage/stability are not clean.
6. Build Full System v0.8 only after the cost, freshness, corporate-action, Pool B, and HMM persistence checks.
7. Keep all work research/paper/dry-run unless explicitly approved.

### P1: Technical Research And Pool B Historical Backtest

These features support Supertrend/price-action research and proper Pool B exit evidence.

New research priority from Config 466 losing-year forensics:

- Build `research/sector_rotation_relative_strength_experiment.py` as the first complementary model for `CHOPPY_WEAK_BULL` environments.
- **Sector Rotation Experiment Verdict (2026-05-22):** Certified. Daily MTM reconstruction produced 151.04% return with -23.87% max drawdown. Promoted to `WATCH`.

- **HMM Regime Detector Verdict (2026-06-03):** Completed via `research/hmm_regime_detector_validation.py`. Current status is `SHADOW_ONLY / HARD_GATE_BLOCKED`; it may annotate dashboards and shadow simulations only. It cannot become advisor/scaler until freshness, central integrity, leakage, and stability all clear.
- **Defensive Cash Allocation Experiment Verdict (2026-05-22):** Implementation complete and tested via `research/defensive_cash_allocation_experiment.py`. Overlay simulation validated.

- This remains research-only and must not alter Pool A, Pool B, live routing, or approved universe state.

| Feature | Status |
|---|---|
| RSI_14 | existing |
| MACD_Hist | existing |
| HV_20 | existing |
| Dist_SMA_200 | existing |
| ATR_14 | partial |
| ATR_14 | partial |
| Support and resistance levels | existing (research) |
| 52-week high/low proximity | existing (research) |
| Breakout volume | existing (research) |
| Pullback structure | missing |
| Trend structure | missing |
| Sector relative strength | existing (research) |
| Pool B historical exit backtest | existing |
| Universe sync and promotion pipeline | existing |
| Walk-forward master dataset | partial |
| Walk-forward OOS signal generation | partial |
| Walk-forward portfolio simulation | partial |
| Feature importance telemetry | partial |
| Delivery percentage Z-score | partial |
| Hidden Markov regime detector | existing (research, SHADOW_ONLY) |

Near action:

1. Create a read-only historical Pool B backtest that reproduces current T1/T2/T3 entries.
2. Compare baseline exit against recovery-trend and hybrid-partial exits.
3. Standardize ATR/ADX/Supertrend naming before adding any new technical strategy.
4. Keep Supertrend and price-action ideas in research files only until benchmarked.
5. **Supertrend Research Verdict (2026-05-12):** Standalone usage rejected due to high whipsaw and double-lag. Utilized as confirmation factor only in multi-factor scoring. See `reports/supertrend_experiments/supertrend_decision_note.md`.
6. **Price Action Breakout Research (2026-05-12):** Benchmarked horizontal breakout variants A-F with volume expansion overlays via `research/price_action_breakout_experiment.py`. Implemented core global stops (Hard Stop, ATR Trailing Stop, Time Stop) and registered features at budgeted P2/P3 priority tiers.
7. **Multi-Factor Momentum Scoring Research (2026-05-12):** Combined cross-domain Supertrend, Trend Alignment, and Volume Breakout variables into additive composite matrices (Variants A-E) via `research/multifactor_momentum_experiment.py`. Benchmarked composite scores against standalone baselines while tracking feature contributions in winning vs. losing segments. Features ingested at budgeted P2/P3 tiers.
8. **Breakout Robustness Experiment (2026-05-12):** Evaluated 540-parameter grid for horizontal breakouts via `research/breakout_robustness_experiment.py`. Identified the global champion configuration (252-day high break, 1.5x volume, SMA50 & SMA200 alignment, and 3x ATR trailing stop with 2x ATR global hard stop). This single pure configuration achieved PF 1.87 and outperformed kitchen-sink models. Registered as `breakout_robust_252d_trailing` (P2) and marked eligible for future paper shadow tracking.
### P2: Valuation, Quality, Event Risk, And Dashboard Evidence

These features improve filters, reporting, and medium-horizon confidence, but should not be wired directly into trading before data quality is proven.

| Feature | Status |
|---|---|
| DCF valuation model | missing (See VALUATION_MODEL_DESIGN.md) |
| Reverse DCF | missing (See VALUATION_MODEL_DESIGN.md) |
| Comparable company analysis | missing |
| 3-statement quality model | partial |
| LBO-style survivability model | missing |
| M&A/event impact model | missing |
| Monte Carlo risk simulation | missing |
| Promoter pledging risk filter | partial |
| Earnings calendar blacklist | missing |
| FII/DII net flow ingestion | partial |
| Global macro proxies | partial |
| NLP risk analyst shadow mode | partial |
| Sentiment analysis module | partial |
| Tax accounting export | missing |
| Dividend yield adjustments | missing |
| Live equity curve charting | partial |
| AI probability heatmap | missing |
| Strategy tear sheet generator | partial |
| Mobile-responsive dashboard | partial |
| Pool B control-group benchmark | missing |
| Sector rotation momentum tracker | partial |
| Regime labels | partial |
| Post-trade outcome tags | missing |
| Risk warnings | partial |
| Corporate Action Data Guard | missing (See CORPORATE_ACTION_DATA_GUARD_DESIGN.md) |

Near action:

1. Keep valuation features as filters/annotations first, not execution signals.
2. Prioritize quality and survivability filters for Pool B after exit evidence.
3. Keep NLP/event features in shadow mode until a point-in-time event-study dataset exists.
4. Improve dashboards with evidence surfaces: equity curve, benchmark, probability heatmap, and reason logs.
5. Create `research/corporate_action_data_guard.py` as a research-only audit script.

### P3: Advanced AI/ML, Broker, Agent, And Future Strategy Work

These are powerful but dangerous if rushed. They belong after stabilization, historical validation, and paper evidence.

| Feature | Status |
|---|---|
| Hidden Markov regime engine | existing (research, SHADOW_ONLY) |
| Grid/Sector Matrix multi-brain setup | missing |
| Walk-forward optimization scheduler | partial |
| SMOTE for crash data | missing |
| Kelly criterion position sizing | partial |
| Dynamic ATR multipliers | missing |
| Portfolio heat check | partial |
| Trailing stop-loss activation | partial |
| Maximum drawdown killswitch | missing |
| Beta hedging module | missing |
| Value-at-Risk calculator | missing |
| Slippage and friction Monte Carlo | missing |
| Options/derivatives layer | future |
| Zerodha Kite API integration | partial |
| Upstox API fallback | missing |
| Asynchronous order execution | missing |
| Limit vs market dynamic routing | missing |
| End-of-day PnL reconciliation | missing |
| Automated derivatives rollover | future |
| Telegram/Discord webhooks | partial |
| Manual override buttons | missing |
| Dark/light mode toggle | missing |
| Supertrend | existing |
| ADX | existing |
| Tick-level order book imbalance | future |
| Pairs trading/statistical arbitrage | future |
| Clustering | missing |
| Anomaly detection | partial |
| Network/correlation clusters | missing |
| HRP/cluster-aware allocation | missing |
| NLP/news event extraction | partial |
| Ensemble model signals | missing |
| Regime disagreement flags | missing |

Near action:

1. Do not enable broker/live execution before the paper-trading validation window is complete.
2. Do not add derivatives, hedging, or async routing until cash-equity paper behavior is fully reconciled.
3. Treat HMM, clustering, HRP, and ensemble models as research layers only.
4. Build agent observability before agent autonomy.

### P4: Research Paper Pipeline & Academic Translation

These features focus on translating quantitative finance literature into testable system upgrades. See [RESEARCH_INDEX.md](file:///e:/Python/python_youtube/project/RESEARCH_INDEX.md) for the active index.

| Feature | Status | Priority |
|---|---|---|
| Standardized Turnover Metrics (Jensen et al.) | missing | P0 |
| Cost-Adjusted Profit Factor | missing | P0 |
| Path-Dependent Volatility Diagnostics (Zumbach) | missing | P1 |
| Sector-Level Volatility Clustering | missing | P1 |

Near action:
1. Implement the standardized turnover/cost metrics helper for all research backtests.
2. Integrate path-dependent volatility into the Market Regime Critic Agent.
3. Use `docs/strategy_dossiers/MASTER_REMAINING_TASKS_LEDGER.md` as the current ordering source for P0/P1/P2/P3 work.

## Universe Expansion & Sector Coverage

**Priority: P1** — prerequisite for Pool B sector-level activation.

| Task | Status | Notes |
|------|--------|-------|
| Universe Expansion Review Design | ✅ complete | `UNIVERSE_EXPANSION_REVIEW_DESIGN.md` |
| Universe tier system (A/B/C/D) | ✅ designed | Defined in design doc |
| `research/universe_coverage_audit.py` | 🔲 next | Scans NIFTY 500 + thematic candidates against inclusion checks |
| Manual review of Tier B/C candidates | 🔲 planned | Output: `universe_candidates_to_review.csv` |
| Sector/theme tag assignment | 🔲 planned | Required for Pool B sector-level activation |
| Expanded universe research-only mode | 🔲 planned | Phase 4 of rollout |
| Tier B paper trading eligibility | 🔲 future | Phase 5 — after sufficient research evidence |

See `UNIVERSE_EXPANSION_REVIEW_DESIGN.md` for full design, tier definitions, and safety rules.

## Data-Source Concerns

Known concerns before implementation:

- **Point-in-time news**: Deep historical headline data is not currently proven. NLP/event features should remain shadow-mode until a real event-study dataset exists.
- **Fundamentals**: Screener/yfinance metadata can be missing, stale, or non-point-in-time. Valuation features need explicit data provenance.
- **NSE delivery data**: Delivery percentage Z-score depends on reliable historical bhavcopy/backfill coverage.
- **Corporate actions**: OHLCV backtests should prefer adjusted data and keep clear source/version notes.
- **Universe history**: Current Nifty membership and historical membership are different. Avoid survivorship bias in walk-forward tests.
- **Broker/live data**: Kite/Upstox/Angel One integrations should remain disabled until explicit live approval and reconciliation tooling exists.
- **Dashboard state**: Some dashboard values can be stale or entry-value based unless explicitly wired to current prices/trade sheets.

## How To Use This Roadmap

1. Use `feature_registry.json` as the source of truth for feature status, priority, risk, and data source.
2. Use this markdown file to decide implementation order.
3. Before implementing any P1/P2/P3 feature, write a tiny research/test harness first.
4. Do not change production trading logic unless a feature has:
   - clean data source
   - no look-ahead bias
   - historical test result
   - paper-mode dry-run result
   - rollback plan

