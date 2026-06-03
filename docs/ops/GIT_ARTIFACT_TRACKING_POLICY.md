# Git Artifact Tracking Policy

Date: 2026-06-04

## Purpose

Keep useful source code, tests, and curated docs in Git while preventing runtime state, generated reports, caches, model binaries, and local backup artifacts from being pushed accidentally.

This policy does not enable live trading, place orders, call broker/execution code, mutate production JSON state, or modify `approved_universe.json`.

## Commit By Default

Commit these when relevant:

- Source code under `research/`, `scripts/`, dashboard/source modules, and safe utilities.
- Tests such as `test_*.py`.
- Curated docs under `docs/ops/` and `docs/strategy_dossiers/`.
- Roadmap and architecture docs such as `FEATURE_ROADMAP.md` and `MULTI_MODEL_ARCHITECTURE.md`.
- `.gitignore` and other repo hygiene configuration.

## Do Not Commit By Default

Keep these local unless a specific task explicitly selects them as canonical evidence:

- `reports/**/*.csv`
- `reports/**/*.json`
- generated `reports/**/*.md`
- runtime JSON/state files such as `paper_trades.json`, `master_regime.json`, Pool B JSONs, and scanner trade sheets
- `_runtime_conflict_backup/`
- cache folders
- `__pycache__/`, `*.pyc`
- model binaries such as `*.pkl`, `*.joblib`, `*.bin`
- generated parquet/cache artifacts
- local logs and backup files

## When Reports May Be Committed

Generated reports may be committed only when all are true:

- The user explicitly asks to preserve that report as canonical evidence.
- The report does not contain secrets, broker/account data, or accidental runtime state.
- The report is small enough to review.
- The commit message clearly states that the report is intentionally tracked.

Otherwise, summarize the report in curated docs and leave the generated file local.

## Runtime State Warning

Runtime state files must not be pushed accidentally. This includes:

- `paper_trades.json`
- `master_regime.json`
- `archive/pool_a_daily_trade_sheet.json`
- `dip_buyer_status.json`
- `dip_buyer_trades.json`
- `pool_b_history.json`
- `pool_b_analytics.json`
- local logs and backups

If one of these is already tracked, do not delete the local file. Prefer:

```powershell
git rm --cached -- <file>
```

Only do that after confirming the file should stop being tracked.

## Safe Staging Checklist

Before every commit:

```powershell
git status --short
git diff --cached --name-only
git diff --check
```

To stage only curated source/docs/tests:

```powershell
git add .gitignore
git add research/<script>.py
git add test_<name>.py
git add docs/ops/<doc>.md
git add docs/strategy_dossiers/<doc>.md
git add FEATURE_ROADMAP.md MULTI_MODEL_ARCHITECTURE.md
git diff --cached --name-only
git commit -m "research: <concise safe change>"
```

To remove generated artifacts from staging without deleting local files:

```powershell
git restore --staged -- reports/
git restore --staged -- paper_trades.json master_regime.json
```

## Tracked Artifact Cleanup Plan

Some generated artifacts may already be tracked historically. Do not remove them blindly. First list them:

```powershell
git ls-files reports
git ls-files | Select-String -Pattern "paper_trades\.json|master_regime\.json|approved_universe\.json|\.pkl$|\.parquet$"
```

Then decide file by file whether to keep as canonical evidence or untrack with `git rm --cached`.
