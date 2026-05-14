# Git Staging Plan

This plan groups the current "dirty" state into logical, safe commit batches and identifies transient files that should be ignored or excluded from version control.

## 1. Classification of Changes

### A. Core Code / Strategy Stabilization
- `pool_b_scanner.py`: Major upgrades to slot management and ranking.
- `pool_b_history.py`: Hardened logging and analytics integration.
- `sentiment_engine.py`: Enhanced sentiment factor and risk filters.
- `state_validator.py`: Updated integrity checks for new state structures.

### B. Research Pipeline & Infrastructure
- `research/run_breakout_research_daily.py`: Daily runner for breakouts.
- `research/breakout_robustness_experiment.py`: Stress-testing logic.
- `research/breakout_shadow_position_tracker.py`: Shadow tracking logic.
- `research/standardized_backtest_metrics.py`: [NEW] Metrics utility.

### C. Research Agents
- `research/data_quality_agent.py`: [NEW]
- `research/market_regime_critic_agent.py`: [NEW] (P1 Volatility)
- `research/fundamental_scorecard_v2.py`: [NEW]
- `research/breakout_review_agent.py`: [NEW]

### D. Documentation & Frameworks
- `RESEARCH_PAPER_PIPELINE.md`: [NEW]
- `RESEARCH_INDEX.md`: [NEW]
- `DAILY_REVIEW_CHECKLIST.md`: [NEW]
- `DAILY_WORKFLOW.md`: [NEW]
- `PROJECT_PROGRESS_2026_05_13.md`: [NEW]
- `REPO_CLEANUP_AUDIT.md`: [NEW]
- `AI_AGENT_ARCHITECTURE.md`: [NEW]
- `FEATURE_ROADMAP.md`: Updated.
- `SYSTEM_AUDIT.md`: Updated.
- `BREAKOUT_PIPELINE_STATUS.md`: Updated.

### E. Scheduler & Automation
- `run_main_paper_daily.bat`: [NEW]
- `run_breakout_daily.bat`: [NEW]
- `run_health_check.bat`: [NEW]
- `run_pool_b_dry_run.bat`: [NEW]
- `.github/workflows/trading_bot.yml`: Updated.

### F. UI / Dashboard
- `dashboard_v2.py`: Research Lab tab and metric visualizations.

### G. Legacy Cleanup & Archive
- `.gitignore`: Updated.
- `archive/legacy/runners/run_sniper.bat`: Moved.
- `archive/legacy/pool_b/bear_dip_buyer_v4.py`: Moved.
- `archive/legacy/logs/daily_run_log.txt`: Moved (D/R status).
- `archive/legacy/scratch/`: `comp.txt`, `_extract.py`, `cols.txt` moved.

---

## 2. DO NOT COMMIT (Runtime State)
These files represent transient local data and should be excluded from staging:
- `dip_buyer_status.json`
- `dip_buyer_trades.json`
- `dip_buyer_trades.json.bak`
- `equity_history.json`
- `monthly_report.json`
- `pool_b_analytics.json`
- `pool_b_history.json`
- `dip_buyer_log.txt`
- `daily_run_log.txt` (if still in root)

## 3. Generated Reports Audit
- **Commit:** `reports/breakout_robustness_experiments/breakout_robustness_standardized_metrics.md` (As a benchmark record).
- **Ignore:** `reports/market_regime/`, `reports/data_quality/`, `reports/breakout_reviews/`. (These are per-run diagnostics).

---

## 4. Recommended Commit Batches

### Batch A: Infrastructure & Legacy Cleanup
- **Scope:** `.gitignore`, `REPO_CLEANUP_AUDIT.md`, and all `archive/legacy/` moves.
- **Message:** `chore: archive legacy files and update gitignore`

### Batch B: Quantitative Framework Docs
- **Scope:** `RESEARCH_PAPER_PIPELINE.md`, `RESEARCH_INDEX.md`, `AI_AGENT_ARCHITECTURE.md`, `PROJECT_PROGRESS_*.md`.
- **Message:** `docs: implement quantitative research pipeline and agent architecture`

### Batch C: Pool B Strategy Stabilization
- **Scope:** `pool_b_scanner.py`, `pool_b_history.py`, `state_validator.py`, `sentiment_engine.py`.
- **Message:** `feat(pool_b): stabilize scanner logic and harden state validation`

### Batch D: Research Agent Suite
- **Scope:** `research/` (agents and metrics helper).
- **Message:** `feat(research): add diagnostic agents (regime critic, data quality, fundamentals)`

### Batch E: Breakout Research Pipeline
- **Scope:** `research/run_breakout_research_daily.py`, `research/breakout_robustness_experiment.py`, etc.
- **Message:** `feat(breakout): implement shadow tracking and robustness testing pipeline`

### Batch F: Automation & Dashboard
- **Scope:** `*.bat`, `dashboard_v2.py`, `DAILY_WORKFLOW.md`, `DAILY_REVIEW_CHECKLIST.md`.
- **Message:** `feat(ops): add standard batch runners, dashboard research lab, and review checklists`

---

## 5. Open Questions
- Should `daily_prices.json` be moved to a `cache/` directory to avoid future tracking?
- Do we want to keep `reports/breakout_shadow_tracking/` summaries as a historical record in Git?
