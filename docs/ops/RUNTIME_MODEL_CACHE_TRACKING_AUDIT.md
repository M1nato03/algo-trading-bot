# Runtime, Model, And Cache Tracking Audit

Date: 2026-06-04

Scope: tracked runtime JSON, model binary, and parquet/cache artifacts that may be removed from the Git index with `git rm --cached` later. This audit does not enable live trading, place orders, call broker/execution code, mutate production JSON state, delete local files, or modify `approved_universe.json`.

## Executive Verdict

Do not run a broad cleanup yet.

The repo currently uses Git for two different jobs:

- source control for code/docs/tests
- persistence for paper/runtime state through the daily GitHub Actions workflow

That second job is the problem. The workflow still force-adds broad runtime patterns such as `*.json`, `*.txt`, `*.log`, and `archive/pool_a_daily_trade_sheet.json`. If runtime files are untracked without first changing the workflow, CI can re-add them. If source-of-truth state files are untracked without another persistence/bootstrap path, a fresh GitHub Actions checkout can silently start from default state.

The right sequence is:

1. Patch the workflow commit step so it no longer force-adds broad runtime/report patterns.
2. Add explicit bootstrap/template handling for any state that must exist on a fresh clone.
3. Untrack derived outputs and caches with `git rm --cached`.
4. Keep source-of-truth paper state tracked temporarily only if Git remains the chosen paper-state persistence layer.

## Classification Table

| File / Pattern | Classification | Readers / Writers Found | Missing-file behavior | CI risk if absent | Safe to ignore from Git now? | Recommendation |
|---|---|---|---|---|---|---|
| `archive/pool_a_daily_trade_sheet.json` | `RUNTIME_STATE_CAN_BE_CREATED_IF_MISSING` | Written by `archive/pool_a_daily_scanner_api.py`; read by `dashboard_v2.py`, `archive/shadow_risk_logger.py`, `research/pre_execution_stale_signal_validator.py`, shadow/recovery audits, workflow artifact step. | Scanner regenerates it. Dashboard warns if missing. Validator can read scanner output when present. | Medium. Workflow currently force-adds it and expects it in artifact/log steps. | Not yet. | Patch workflow first; then untrack. |
| `paper_trades.json` | `REQUIRED_BOOTSTRAP_STATE` | Read/write by `paper_trader.py`; read by `archive/pool_a_daily_scanner_api.py`, `daily_updater.py`, `dashboard_v2.py`, `state_validator.py`, shadow/audit scripts. | `paper_trader.py` creates fresh portfolio if missing. `state_validator.py` creates default state. Scanner defaults to cash `0.0`; `daily_updater.py` no-ops if missing. | High. CI may pass while resetting paper account state. | No. | Keep tracked temporarily or add a real persistence/bootstrap process before untracking. |
| `master_regime.json` | `RUNTIME_STATE_CAN_BE_CREATED_IF_MISSING` | Read/write by `regime_manager.py`; read by `dashboard_v2.py`, CI wrapper, shadow/recovery audits. | `regime_manager.py` can fetch and save fresh state; read-only accessor defaults BULL if missing. | Medium. Confirmation counters/pending regime state reset if absent. | Not yet. | Safe only after workflow patch and decision that regime confirmation history can be regenerated/reset. |
| `dip_buyer_trades.json` | `REQUIRED_BOOTSTRAP_STATE` | Read/write by `pool_b_scanner.py`; read by `pool_b_history.py`, `dashboard_v2.py`, `state_validator.py`, Pool B research/review scripts. | `pool_b_scanner.py` creates fresh Pool B portfolio if primary/backup missing. `state_validator.py` creates default. | High. Fresh clone can reset Pool B account/history. | No. | Keep tracked temporarily or create separate persistent state storage/bootstrap from template plus restore process. |
| `dip_buyer_status.json` | `RUNTIME_STATE_CAN_BE_CREATED_IF_MISSING` | Written by `pool_b_scanner.py`; read by `dashboard_v2.py`, `state_validator.py`, swing-low shadow review, runtime price refresher. | `pool_b_scanner.py` exports it; dashboard falls back to empty/defaults. Example file exists. | Medium. Dashboard can show defaults/missing warning until scanner runs. | Not yet. | Patch workflow first; then untrack as derived dashboard export. |
| `pool_b_history.json` | `RUNTIME_STATE_CAN_BE_CREATED_IF_MISSING` | Written/read by `pool_b_history.py`; rebuilt from `dip_buyer_trades.json`; read by Pool B reports. | Can rebuild from scanner trade history, but some rich details may be lossy if only flat history remains. | Medium. Analytics may degrade until rebuild. | Not yet. | Untrack after workflow patch; preserve local backup before cleanup. |
| `pool_b_analytics.json` | `RUNTIME_STATE_CAN_BE_CREATED_IF_MISSING` | Written by `pool_b_history.py`; read by `dashboard_v2.py` and `state_validator.py`. | Recomputed from `pool_b_history.json`; missing only creates dashboard/status warnings. | Low to medium. | Not yet. | Patch workflow first; then untrack. |
| `equity_history.json` | `RUNTIME_STATE_CAN_BE_CREATED_IF_MISSING` | Read by `dashboard_v2.py`; optionally written only when `DASHBOARD_WRITE_SNAPSHOT=true`. | Dashboard loads empty history if missing. | Low. | Not yet because workflow force-adds `*.json`. | Patch workflow first; then untrack. |
| `portfolio_summary.json` | `OBSOLETE_GENERATED_ARTIFACT` | Read by `dashboard.py` / `dashboard_v2.py` as fallback summary. | Dashboard falls back to computed runtime totals. | Low. | Not yet because workflow force-adds `*.json`. | Patch workflow first; then untrack. |
| `sentiment_scores.json` | `RUNTIME_STATE_CAN_BE_CREATED_IF_MISSING` | Written by `sentiment_engine.py`; read by dashboard and sentiment risk helpers. | Sentiment engine regenerates; dashboard warns/stales if missing. | Low. Sentiment/API failures are warning-only in CI. | Not yet because workflow force-adds `*.json`. | Patch workflow first; then untrack. |
| `news_sentiment.json` | `OBSOLETE_GENERATED_ARTIFACT` | Referenced by legacy bear/dip buyer scripts. Current sentiment engine uses `sentiment_scores.json`. | Legacy consumers may default/skip. | Low for current workflow; medium for legacy scripts. | Not yet. | Untrack after workflow patch; leave local for legacy tests if needed. |
| `social_sentiment.json` | `RUNTIME_STATE_CAN_BE_CREATED_IF_MISSING` | Written by `social_sentiment.py`; read by `sentiment_engine.py` and dashboard. | `sentiment_engine.py` tolerates missing file. | Low. | Not yet because workflow force-adds `*.json`. | Patch workflow first; then untrack. |
| `news_cache.json` | `RUNTIME_STATE_CAN_BE_CREATED_IF_MISSING` | Written/read by `sentiment_engine.py`; read by dashboard and risk logger. | Sentiment engine can fetch fresh headlines. If fetch returns zero, stale cache fallback is unavailable. | Low to medium. Missing cache can reduce sentiment resilience, but should not block CI. | Not yet. | Patch workflow first; then untrack; keep local cache outside Git. |
| `extended_data_cache/*.parquet` | `REGENERABLE_CACHE` | Written/read by `data_pipeline_extended.py`; read by `master_moc_pipeline.py`, `archive/xgboost_fusion_matrix.py`, research freshness/corporate-action scripts, Pool A shadow tracker. | Rebuildable via extended data pipeline, but not trivial; some research scripts lose local-cache mode. `master_moc_pipeline.py` tolerates missing per-symbol parquet by leaving delivery z-score as NaN. | Medium. Not used by the current daily CI wrapper, but used by research/MOC tooling. | Needs confirmation. | Do not untrack until a documented rebuild command and artifact policy exist. Likely local-only later. |
| `ml_features_extended.parquet` | `REGENERABLE_CACHE` | Written/read by `data_pipeline_extended.py`; used for extended RF retraining/evaluation. | Rebuildable from pipeline parts, assuming source CSV/cache availability. | Low for daily CI; medium for model research reproducibility. | Needs confirmation. | Prefer local-only or artifact storage after documenting rebuild. |
| `ipo_model.pkl` | `MODEL_ARTIFACT_REQUIRED_FOR_SCANNER` if IPO module is active, otherwise `OBSOLETE_GENERATED_ARTIFACT` | Written by `ipo_model_trainer.py`; no current daily workflow consumer found. | Regenerable from `ipo_historical.json` if data exists. | Low for current daily CI. | Needs confirmation. | Move to model artifact storage or untrack after confirming IPO workflow is inactive. |
| `rf_sniper_model.pkl` | `MODEL_ARTIFACT_REQUIRED_FOR_SCANNER` for legacy/research RF stack | Loaded by `momentum_rotation_v5_ml.py`, `ensemble_backtest.py`, threshold/model trackers, `data_pipeline_extended.py`; written by `ml_model_train.py`. Current `paper_trader.py` uses `rf_champion_v2.joblib` / `scaler_v2.joblib`, not these pkl files. | Regenerable with `ml_model_train.py` if `ml_features_v2.csv` exists. | Low for current daily CI; medium for legacy research scripts. | Needs confirmation. | Keep temporarily or move to explicit model artifacts; do not delete local file. |
| `scaler.pkl` | `MODEL_ARTIFACT_REQUIRED_FOR_SCANNER` for legacy/research RF stack | Paired with `rf_sniper_model.pkl`; loaded by legacy/research scripts; written by `ml_model_train.py` / extended pipeline. | Regenerable with RF training data. | Low for current daily CI; medium for legacy research scripts. | Needs confirmation. | Treat with `rf_sniper_model.pkl`; artifact storage preferred. |
| `xgb_model.pkl` | `MODEL_ARTIFACT_REQUIRED_FOR_SCANNER` for legacy XGB research, not current Pool A API | Written by `xgb_model_train.py`; current Pool A daily scanner uses `archive/xgboost_meta_classifier.json`, not this pkl. | Regenerable from `xgb_features.csv`. | Low for current daily CI. | Needs confirmation. | Untrack later after confirming no active script depends on this exact file. |

## Runtime JSON Notes

`paper_trades.json` and `dip_buyer_trades.json` are technically creatable if missing, but that is not the same as safe. Their missing-file fallback creates fresh portfolios, which can make CI look healthy while destroying continuity of the paper account state. These are therefore `REQUIRED_BOOTSTRAP_STATE` under the current Git-backed persistence design.

`master_regime.json` is less dangerous because it can be refreshed by `regime_manager.py`, but missing state still resets confirmation counters. That can change behavior around regime transitions.

Derived files such as `dip_buyer_status.json`, `pool_b_analytics.json`, `portfolio_summary.json`, and `archive/pool_a_daily_trade_sheet.json` are safer to untrack after the workflow no longer force-adds them.

## Model Artifact Notes

Current daily Pool A scanner:

- requires `archive/xgboost_meta_classifier.json`
- does not use `xgb_model.pkl`

Current `paper_trader.py` RF veto path:

- tries `rf_champion_v2.joblib`
- tries `scaler_v2.joblib`
- does not use `rf_sniper_model.pkl` / `scaler.pkl`

Legacy/research scripts still load `rf_sniper_model.pkl`, `scaler.pkl`, and `xgb_model.pkl`. They should move to an explicit model artifact location later, but untracking them now may break older experiments.

## Parquet Cache Notes

`extended_data_cache/*.parquet` and `ml_features_extended.parquet` are generated data/cache artifacts. They are too stale/ambiguous to treat as clean source truth without a data artifact policy. They are likely local-only artifacts, but the rebuild path is non-trivial and depends on external data availability.

Do not untrack parquet caches until:

- the rebuild commands are documented,
- required input files are confirmed,
- scripts that depend on local-cache mode have a missing-cache fallback or clear warning,
- a decision is made whether any parquet is canonical research evidence.

## Required Fixes Before Cleanup

1. Patch `.github/workflows/trading_bot.yml`.

   Current risk: the workflow commit step force-adds broad patterns:

   - `*.json`
   - `*.txt`
   - `*.log`
   - `archive/pool_a_daily_trade_sheet.json`
   - some generated `reports/pre_execution/*`

   This can re-track ignored runtime files after `git rm --cached`.

2. Replace broad runtime commits with one of:

   - artifact upload only, no Git commit,
   - explicit allowlist of curated docs/source only,
   - explicit state persistence path for paper ledgers if Git remains the chosen storage.

3. Add or confirm templates:

   - `paper_trades.example.json` exists.
   - `master_regime.example.json` exists.
   - `dip_buyer_status.example.json` exists.
   - `dip_buyer_trades.example.json` is missing and should be created before untracking Pool B source state.

4. Decide paper-state persistence:

   - Keep `paper_trades.json` and `dip_buyer_trades.json` tracked temporarily, or
   - move state to a separate storage/artifact/secret-backed mechanism, or
   - accept reset-on-fresh-clone behavior explicitly for research-only paper runs.

## Safe To Untrack After Workflow Patch

These are generated/derived and do not need to remain canonical Git source once the workflow stops force-adding them:

```powershell
git rm --cached -- archive/pool_a_daily_trade_sheet.json `
  dip_buyer_status.json `
  pool_b_history.json pool_b_analytics.json `
  equity_history.json portfolio_summary.json `
  sentiment_scores.json news_sentiment.json social_sentiment.json news_cache.json
```

## Not Safe To Untrack Yet

These need bootstrap/persistence decisions first:

```powershell
git rm --cached -- paper_trades.json dip_buyer_trades.json master_regime.json
```

These need model/cache artifact decisions first:

```powershell
git rm --cached -- 'extended_data_cache/*.parquet' ml_features_extended.parquet
git rm --cached -- ipo_model.pkl rf_sniper_model.pkl scaler.pkl xgb_model.pkl
```

## Exact Next Approved Cleanup Step

Recommended next task before any `git rm --cached`:

1. Patch the workflow commit step to stop force-adding generated runtime/report patterns.
2. Commit that workflow/policy change.
3. Then run a first cleanup batch for clearly derived outputs:

```powershell
git rm --cached -- archive/pool_a_daily_trade_sheet.json `
  dip_buyer_status.json `
  pool_b_history.json pool_b_analytics.json `
  equity_history.json portfolio_summary.json `
  sentiment_scores.json news_sentiment.json social_sentiment.json news_cache.json
```

Leave `paper_trades.json`, `dip_buyer_trades.json`, `master_regime.json`, model binaries, and parquet caches for a second cleanup after persistence/artifact decisions.
