This document identifies active, legacy, and redundant files within the project to ensure a clean, maintainable, and safe quantitative trading environment.

## Cleanup Pass 1 (2026-05-14)
- **Archived Runners:** `run_sniper.bat` -> `archive/legacy/runners/`
- **Archived Pool B:** `bear_dip_buyer_v4.py` -> `archive/legacy/pool_b/`
- **Archived Logs:** `daily_run_log.txt` -> `archive/legacy/logs/`
- **Archived Scratch:** `comp.txt`, `_extract.py`, `cols.txt` -> `archive/legacy/scratch/`
- **Updated Ignore:** `.gitignore` now handles `.log`, `.bak`, `.pre_restore_*`, and legacy log names.

## 1. Active Production / Daily Files
These files are critical to the current automated/semi-automated paper trading and research workflows.

- `pool_b_scanner.py`: Current primary Pool B (Mean Reversion) engine.
- `paper_trader.py`: Current primary Pool A (Momentum) engine.
- `regime_manager.py`: Core market regime detection logic.
- `runtime_utils.py`: Shared infrastructure (safe JSON, UTF-8).
- `state_validator.py`: Integrity checks for state files.
- `dashboard_v2.py`: Main operational interface.
- `health_check.py`: Smoke test validator.
- `sentiment_engine.py`: NLP risk analyst.

## 2. Active Research / Diagnostic Files
- `research/market_regime_critic_agent.py`: Independent regime validation (P1 Zumbach).
- `research/breakout_robustness_experiment.py`: Strategy stress-testing.
- `research/run_breakout_research_daily.py`: Daily breakout scouting.
- `research/fundamental_scorecard_v2.py`: Quality filtering.
- `research/standardized_backtest_metrics.py`: Standard metrics helper.

## 3. Active Batch Runners
These have been standardized to replace legacy shell scripts.
- `run_main_paper_daily.bat` (Mutative - Paper Mode)
- `run_breakout_daily.bat` (Read-only Research)
- `run_health_check.bat` (Read-only Diagnostic)
- `run_pool_b_dry_run.bat` (Read-only Diagnostic)

- `run_sniper.bat`: 🔴 **ARCHIVED**. Replaced by `run_main_paper_daily.bat`.
- `bear_dip_buyer_v4.py`: 🔴 **ARCHIVED**. Replaced by `pool_b_scanner.py`.
- `bear_dip_buyer.py`, `bear_dip_buyer_v3.py`: Older versions (Pending Archive).
- `momentum_rotation_v*.py`: Early prototypes of the Pool A logic (Pending Archive).
- `setup_scheduler.py`: Needs review; Windows Task Scheduler setup should point to the new batch runners.

## 5. Files Safe to Ignore / Archive
- `archive/`: Contains historical code and experimental logs.
- `*_summary.txt`: One-off backtest summaries (e.g., `bear_summary.txt`).
- `results_*.txt`: Historical backtest results.
- `out*.txt`, `comp.txt`, `cols.txt`: Scratch files.
- `*.bak`: State file backups (should be moved to a dedicated `backups/` folder).

## 6. Files That Should Never Be Committed
- `.env`: Contains API keys and secrets.
- `__pycache__`: Python bytecode.
- `.pytest_cache`: Test metadata.
- `daily_run_log.txt`: Large, noisy log file that grows indefinitely.

## 7. State JSON Tracking Audit
- `paper_trades.json`: **Tracked.** Recommended to keep tracked in paper-mode but move to a local-only database or ignored JSON for live mode.
- `dip_buyer_trades.json`: **Tracked.**
- `master_regime.json`: **Tracked.**
- `approved_universe.json`: **Tracked.** (Source of truth).
- `daily_prices.json`: **Tracked.** (Large, potentially better as a local cache).

## 8. Suggested .gitignore Additions
Add the following to prevent repo bloat:
```text
# Logs and temporary outputs
*.log
daily_run_log.txt
bear_error*.txt
*_summary.txt
results_*.txt
out*.txt
comp.txt
cols.txt

# State backups
*.bak
*.pre_restore_*

# Research reports
reports/
!reports/.gitkeep
```

1. **Logs (Deep):** Move remaining `bear_error*.txt`, `dip_buyer_log.txt`, and other root-level text files into `logs/` or `archive/legacy/logs/`.
2. **Strategy Prototypes:** Move all remaining `bear_dip_buyer_v*.py` and `momentum_rotation_v*.py` files into `archive/legacy/pool_b/` or `archive/legacy/momentum/`.
3. **Reports:** Decide which reports in `reports/` are permanent records and which are transient (to be ignored).
4. **Task Scheduler:** Verify existing scheduled tasks point to `run_main_paper_daily.bat`.
