# Git Staging Commands

This document provides exact commands to stage the current project changes in logical batches. **Do not run these commands automatically; execute them sequentially after reviewing the staged diffs.**

## 🛑 SAFETY: DO NOT COMMIT LIST
Avoid staging these files (Runtime State / Large Data):
- `dip_buyer_status.json`
- `dip_buyer_trades.json`
- `dip_buyer_trades.json.bak`
- `equity_history.json`
- `monthly_report.json`
- `pool_b_analytics.json`
- `pool_b_history.json`
- `dip_buyer_log.txt`
- `daily_prices.json` (Pending audit)

If you accidentally stage them, run:
`git reset HEAD <filename>`

---

## Batch A: Infrastructure & Legacy Cleanup
**Purpose:** Sync .gitignore and move legacy files to archive.

```powershell
# Files to stage
git add .gitignore
git add REPO_CLEANUP_AUDIT.md
git add archive/legacy/runners/run_sniper.bat
git add archive/legacy/pool_b/bear_dip_buyer_v4.py
git add archive/legacy/logs/daily_run_log.txt
git add archive/legacy/scratch/comp.txt
git add archive/legacy/scratch/_extract.py
git add archive/legacy/scratch/cols.txt

# Inspect
git diff --cached --stat

# Commit
git commit -m "chore: archive legacy files and update gitignore"
```

## Batch B: Quantitative Framework Docs
**Purpose:** Add new research standards and roadmap documentation.

```powershell
# Files to stage
git add RESEARCH_PAPER_PIPELINE.md
git add RESEARCH_INDEX.md
git add AI_AGENT_ARCHITECTURE.md
git add PROJECT_PROGRESS_2026_05_13.md
git add FEATURE_ROADMAP.md
git add SYSTEM_AUDIT.md
git add BREAKOUT_PIPELINE_STATUS.md
git add GIT_STAGING_PLAN.md
git add GIT_STAGING_COMMANDS.md

# Inspect
git diff --cached --name-only

# Commit
git commit -m "docs: implement quantitative research pipeline and agent architecture"
```

## Batch C: Core Strategy & Code Upgrades
**Purpose:** Stabilize Pool B logic, sentiment engine, and state validation.

```powershell
# Files to stage
git add pool_b_scanner.py
git add pool_b_history.py
git add state_validator.py
git add sentiment_engine.py

# Inspect
git diff --cached --stat

# Commit
git commit -m "feat(pool_b): stabilize scanner logic and harden state validation"
```

## Batch D: Research Agent Suite
**Purpose:** Add diagnostic agents for regime, quality, and fundamentals.

```powershell
# Files to stage
git add research/data_quality_agent.py
git add research/market_regime_critic_agent.py
git add research/fundamental_scorecard_v2.py
git add research/breakout_review_agent.py
git add research/standardized_backtest_metrics.py

# Inspect
git diff --cached --stat

# Commit
git commit -m "feat(research): add diagnostic agents (regime critic, data quality, fundamentals)"
```

## Batch E: Breakout Research Pipeline
**Purpose:** Implement shadow tracking and robustness testing infrastructure.

```powershell
# Files to stage
git add research/run_breakout_research_daily.py
git add research/breakout_robustness_experiment.py
git add research/breakout_shadow_position_tracker.py
git add reports/breakout_robustness_experiments/breakout_robustness_standardized_metrics.md

# Inspect
git diff --cached --stat

# Commit
git commit -m "feat(breakout): implement shadow tracking and robustness testing pipeline"
```

## Batch F: Automation, Dashboard & Review
**Purpose:** Finalize batch runners, dashboard updates, and daily checklists.

```powershell
# Files to stage
git add run_main_paper_daily.bat
git add run_breakout_daily.bat
git add run_health_check.bat
git add run_pool_b_dry_run.bat
git add dashboard_v2.py
git add DAILY_WORKFLOW.md
git add DAILY_REVIEW_CHECKLIST.md
git add .github/workflows/trading_bot.yml

# Inspect
git diff --cached --stat

# Commit
git commit -m "feat(ops): add standard batch runners, dashboard research lab, and review checklists"
```

---

## 🛠️ Verification Commands
Use these at any time to check the staging area:
- `git status --short` (Overview)
- `git diff --cached --stat` (Summary of changes in stage)
- `git diff --cached --name-only` (List of staged files)

## ❓ Open Questions
- **`daily_prices.json`**: It is currently tracked and modified. Recommended: Audit current data, then move to `data_cache/` and update `.gitignore`.
- **`reports/`**: Most diagnostic reports are now excluded from Batch E. Decide if `reports/breakout_shadow_tracking/` summaries should be snapshotted monthly.
