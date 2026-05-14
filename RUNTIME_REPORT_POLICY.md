# Runtime & Report Tracking Policy

This policy defines which files should be version-controlled in Git and which should remain local-only to prevent repository bloat and ensure privacy of runtime state.

## 1. Runtime State Files (IGNORE)
These files change with every execution (paper trades, status updates) and should not be committed daily.
- `dip_buyer_status.json`
- `dip_buyer_trades.json`
- `dip_buyer_trades.json.bak`
- `equity_history.json`
- `monthly_report.json`
- `pool_b_analytics.json`
- `pool_b_history.json`
- `paper_trades.json`
- `fear_greed.json`

## 2. Daily Generated Reports (IGNORE)
These are per-run diagnostic outputs that provide temporary visibility but do not need to be archived in Git history.
- `reports/breakout_shadow_tracking/`
- `reports/breakout_reviews/`
- `reports/data_quality/`
- `reports/fundamental_scorecard/`
- `reports/market_regime/`

## 3. Benchmark & Research Reports (TRACK)
Only commit these if they represent a "stable version" or a "milestone benchmark" for a strategy or model.
- `reports/breakout_robustness_experiments/breakout_robustness_standardized_metrics.md`
- `reports/research_metrics/standardized_metrics_demo_report.md`

## 4. Logs & Backups (IGNORE)
- `*.log`
- `*.txt` (if purely log-based, e.g., `dip_buyer_log.txt`)
- `*.bak`
- `*.pre_restore_*`

## 5. State Snapshot Policy
- **Regular Work:** Do NOT stage `.json` files in the root.
- **Intentional Snapshots:** Only commit state files if explicitly performing a "Milestone Snapshot" (e.g., end of quarter). In such cases, use a specific commit message: `snapshot: quarterly paper trading state`.

## 6. Implementation Warning
> [!WARNING]
> Adding a file to `.gitignore` does **not** stop Git from tracking it if it is already in the repository index. To stop tracking these files, they must be removed from the cache using `git rm --cached`.

---

## 7. Recommended .gitignore Additions
```text
# --- Runtime State ---
dip_buyer_status.json
dip_buyer_trades.json
dip_buyer_trades.json.bak
equity_history.json
monthly_report.json
pool_b_analytics.json
pool_b_history.json
paper_trades.json
fear_greed.json

# --- Daily Reports ---
reports/breakout_shadow_tracking/
reports/breakout_reviews/
reports/data_quality/
reports/fundamental_scorecard/
reports/market_regime/

# --- Logs ---
dip_buyer_log.txt
daily_run_log.txt
```

## 8. Cleanup Commands (For Future Use)
To untrack files that are already being tracked by Git (move them to "ignored" status without deleting the local file):
```powershell
git rm --cached dip_buyer_status.json dip_buyer_trades.json dip_buyer_trades.json.bak equity_history.json monthly_report.json pool_b_analytics.json pool_b_history.json paper_trades.json fear_greed.json dip_buyer_log.txt daily_run_log.txt
```
