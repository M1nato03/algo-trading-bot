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

## Daily Workflow Commit Allowlist

The Daily Paper Trading Bot workflow must never use broad staging commands such as:

- `git add -A`
- `git add .`
- `git add *.json`
- `git add *.txt`
- `git add *.log`
- `git add reports/`
- `git add -f archive/pool_a_daily_trade_sheet.json`

Broad staging is forbidden because it can re-track files protected by `.gitignore`, including generated reports, logs, stale scanner sheets, model binaries, parquet caches, and runtime dashboard exports.

The current temporary workflow allowlist is:

```bash
git add -u -- paper_trades.json
git add -u -- dip_buyer_trades.json
git add -u -- master_regime.json
```

This is intentionally update-only (`git add -u`) so the workflow can update already-tracked paper-state files without introducing new ignored files. These three files remain a temporary bootstrap-state exception while the project still uses Git as the paper-state persistence layer.

The workflow must run a staged-file guard before committing. If staged files include generated artifacts such as `reports/`, `*.log`, `daily_bot_ci_report.json`, `validation_report_*.json`, `archive/pool_a_daily_trade_sheet.json`, `pool_b_analytics.json`, `pool_b_history.json`, sentiment/news cache JSONs, `_runtime_conflict_backup/`, `extended_data_cache/`, `*.parquet`, or `*.pkl`, it must print:

```text
DISALLOWED_GENERATED_ARTIFACT_STAGED
```

and exit before committing or pushing.

Future task: move runtime state persistence away from Git. Once a proper bootstrap/state-store design exists, remove the temporary paper-state exception and untrack `paper_trades.json`, `dip_buyer_trades.json`, and `master_regime.json`.

## Tracked Artifact Cleanup Plan

Some generated artifacts may already be tracked historically. Do not remove them blindly. First list them:

```powershell
git ls-files reports
git ls-files | Select-String -Pattern "paper_trades\.json|master_regime\.json|approved_universe\.json|\.pkl$|\.parquet$"
```

Then decide file by file whether to keep as canonical evidence or untrack with `git rm --cached`.

## Current Tracked Artifact Audit

Audit date: 2026-06-04

This table classifies suspicious artifacts that are currently tracked or historically likely to be tracked. The default action is to keep source, tests, examples, and curated docs tracked, while untracking generated runtime/model/cache artifacts with `git rm --cached` after explicit approval. Local files should remain on disk.

| File / Pattern | Current tracking status | Recommended action | Reason | Risk if pushed | Risk if untracked |
|---|---:|---|---|---|---|
| `reports/*` | Not tracked in current index | KEEP_UNTRACKED | Generated reports should stay local unless explicitly selected as canonical evidence. | Report churn, stale evidence, possible account/state leakage. | Low; curated docs should summarize canonical findings. |
| `archive/pool_a_daily_trade_sheet.json` | Tracked | UNTRACK_KEEP_LOCAL | Daily scanner output / runtime trade sheet, not source. | Stale or diagnostic signals can be mistaken as current evidence. | Medium; dashboard/workflow must regenerate or read local runtime output. |
| `paper_trades.json` | Tracked | UNTRACK_KEEP_LOCAL | Production-like paper state. | Accidental state overwrite, stale accounting, privacy risk. | Medium; local/accounting continuity must be backed up outside Git. |
| `master_regime.json` | Tracked | UNTRACK_KEEP_LOCAL | Runtime regime state. | Stale regime posture can be pushed as source truth. | Medium; workflows must generate or preserve local state safely. |
| `approved_universe.json` | Not tracked in current index | KEEP_UNTRACKED unless explicitly governed | Universe changes are governance-sensitive. | Silent universe mutation can invalidate research comparability. | Medium; if intentionally canonical, needs dedicated reviewed commit. |
| `dip_buyer_status.json`, `dip_buyer_trades.json` | Tracked | UNTRACK_KEEP_LOCAL | Runtime state / trade history. | Stale or conflicted state can corrupt replay/accounting assumptions. | Medium; local continuity must be preserved separately. |
| `pool_b_history.json`, `pool_b_analytics.json` | Tracked | UNTRACK_KEEP_LOCAL | Pool B runtime/reporting state. | Stale Pool B state can be misread as current production status. | Medium; regenerate/report locally. |
| `equity_history.json`, `portfolio_summary.json` | Tracked | UNTRACK_KEEP_LOCAL | Runtime accounting summaries. | Stale dashboard/accounting source-of-truth risk. | Medium; dashboard needs local runtime files. |
| `sentiment_scores.json`, `news_sentiment.json`, `social_sentiment.json`, `news_cache.json` | Tracked | UNTRACK_KEEP_LOCAL | Generated sentiment/cache snapshots. | Stale news/sentiment can be mistaken as current risk signal. | Low to medium; refresh pipeline should regenerate. |
| `daily_bot_ci_report.json` | Tracked | UNTRACK_KEEP_LOCAL | Generated CI artifact. | Stale workflow status can masquerade as current verification. | Low; CI can regenerate. |
| `validation_report_*.json`, `validation_report.txt` | Tracked | UNTRACK_KEEP_LOCAL | Generated validation outputs. | Report churn and stale validation evidence. | Low; preserve key conclusions in curated docs. |
| `extended_data_cache/*.parquet` | Tracked | NEEDS_CONFIRMATION then likely UNTRACK_KEEP_LOCAL | OHLCV/cache artifacts, not source. | Large stale data, survivorship/PIT ambiguity, repo bloat. | Medium; offline reproducibility may need separate data artifact policy. |
| `ml_features_extended.parquet` | Tracked | NEEDS_CONFIRMATION then likely UNTRACK_KEEP_LOCAL | Generated feature matrix/cache. | Stale features and repo bloat. | Medium; model reproduction may need explicit artifact registry. |
| `ipo_model.pkl`, `rf_sniper_model.pkl`, `scaler.pkl`, `xgb_model.pkl` | Tracked | NEEDS_CONFIRMATION | Model binaries may be deployment artifacts or stale experiments. | Opaque stale models, binary churn, accidental production use. | Medium/high if workflows currently load these exact files. |
| `*.log`, `*_log.txt`, dashboard `.out.log` / `.err.log` | Tracked | UNTRACK_KEEP_LOCAL | Local run logs. | Churn, stale diagnostics, possible sensitive local data. | Low; logs are disposable unless intentionally archived. |
| `*.example.json` | Tracked | KEEP_TRACKED_CANONICAL | Example schemas/configs are useful source artifacts. | Low if sanitized. | High; docs/tests may rely on examples. |
| `archive/universe_metadata.json`, `archive/xgboost_meta_classifier.json` | Tracked | KEEP_TRACKED_CANONICAL | Explicitly allowed metadata/config artifacts in `.gitignore`. | Medium if stale, but currently treated as canonical metadata. | Medium; source may rely on them. |
| `requirements.txt`, `requirements-ci.txt` | Tracked | KEEP_TRACKED_CANONICAL | Dependency source files. | Low. | High; CI/reproducibility break. |

### Recommended Cleanup Commands After Approval

Do not run these blindly. They remove artifacts from the Git index only and keep local files on disk.

```powershell
git rm --cached -- archive/pool_a_daily_trade_sheet.json `
  paper_trades.json master_regime.json `
  dip_buyer_status.json dip_buyer_trades.json `
  pool_b_history.json pool_b_analytics.json `
  equity_history.json portfolio_summary.json `
  sentiment_scores.json news_sentiment.json social_sentiment.json news_cache.json `
  daily_bot_ci_report.json validation_report_*.json validation_report.txt

git rm --cached -- '*.log' '*_log.txt'
```

Model/cache cleanup needs explicit confirmation because some scripts may still load these exact paths:

```powershell
git rm --cached -- 'extended_data_cache/*.parquet' ml_features_extended.parquet
git rm --cached -- ipo_model.pkl rf_sniper_model.pkl scaler.pkl xgb_model.pkl
```
