# Daily Workflow Reliability Fix

## Root Cause

The GitHub Actions warning about Node.js 20 is not the trading failure root cause.
The workflow was failing with a generic `Process completed with exit code 1`
because the Python stages were executed directly. If `state_validator.py`,
`pool_b_scanner.py`, or `archive/pool_a_daily_scanner_api.py` raised or exited
non-zero, the workflow did not persist a structured stage report.

The highest-risk repeated failure surface was external data in the Pool A daily
scanner. `archive/pool_a_daily_scanner_api.py` raised hard `RuntimeError`s when
yfinance returned empty data or when no ticker had enough history. Those errors
are now converted into a diagnostic Pool A trade sheet when the issue is an
external-data outage. Missing model/dependency/import errors still fail.

## Files Changed

- `.github/workflows/trading_bot.yml`
- `requirements-ci.txt`
- `scripts/run_daily_paper_bot_ci.py`
- `archive/pool_a_daily_scanner_api.py`
- `pool_b_scanner.py`
- `docs/ops/DAILY_WORKFLOW_RELIABILITY_FIX.md`

## What Changed

- Added a CI wrapper that runs stages in order and writes:
  - `daily_bot_ci_report.json`
  - `daily_bot_ci_report.md`
- Added stage statuses: `PASS`, `WARN`, `FAIL`, `SKIPPED`.
- Sentiment failures are warning-only.
- Missing optional secrets such as Telegram/Gemini are warnings.
- State validation critical accounting failures still block the workflow.
- Pool B scanner failures still block the workflow with traceback.
- Pool A scanner code now writes a warning diagnostic sheet for yfinance empty
  data / no feature matrix instead of crashing without context.
- Pool A model/import/dependency failures remain critical.
- Workflow now has job timeout, pip cache, dependency file install, diagnostics,
  artifacts, and safer commit/push handling.
- Checkout/setup-python were upgraded to Node 24 based actions to reduce the
  Node.js 20 deprecation warning surface.

## Failure Modes Now Handled

- yfinance batch download exception: warning diagnostic payload.
- yfinance empty batch response: warning diagnostic payload.
- Pool A no ticker with enough history: warning diagnostic payload.
- Pool B per-ticker empty data / missing columns / insufficient bars: logged as
  ticker-specific data warnings and the ticker is skipped.
- Missing Telegram token/chat ID: warning, no alert sent.
- Missing Gemini key: warning, sentiment fallback behavior decides output.
- Corrupt JSON state files: handled by `runtime_utils.safe_load_json`; corrupt
  files are backed up when the caller allows default creation.

## Manual Rerun

Open GitHub Actions, choose `Daily Paper Trading Bot`, then select
`Run workflow` on `main`.

After the run:

1. Open the job summary.
2. Download the `trading-runtime-<run_id>` artifact.
3. Read `daily_bot_ci_report.md`.
4. For machine parsing, read `daily_bot_ci_report.json`.

## Intentional Blocking Failures

The workflow should still fail for:

- Critical state/accounting validation failure.
- Pool B scanner exception.
- Pool A scanner model/import/dependency exception.
- Git commit/push failure that prevents runtime evidence persistence.

External data outages should produce explicit diagnostics. They should not be
silently converted into fake trade signals.

## Diagnostic Pool A Fallback Safety

The Pool A diagnostic fallback is a non-tradable evidence artifact. It exists
only so the workflow can explain an external-data outage, such as yfinance empty
responses or no usable feature matrix, without mystery-crashing.

Diagnostic fallback sheets must contain these non-tradable markers:

- `status = WARN_EXTERNAL_DATA`
- `trade_sheet_type = DIAGNOSTIC_ONLY`
- `diagnostic_only = true`
- `trade_allowed = false`
- `paper_execution_allowed = false`
- `shadow_allowed = false`
- `contains_executable_orders = false`
- `order_intent = NONE`
- empty `buy_orders_for_tomorrow`
- empty `exit_orders_for_tomorrow`
- empty `top_signals`

Normal scanner sheets are still not execution orders. They are marked
`trade_sheet_type = SCANNER_CANDIDATES_ONLY` and
`paper_execution_allowed = false`. Any conversion to actual paper trades still
requires a separately approved execution path.

Guarded consumers:

- `dashboard_v2.py` detects diagnostic sheets, displays a visible warning, and
  suppresses raw order arrays if a diagnostic file ever contains them.
- `research/pool_a_shadow_activation_bridge.py` refuses to create shadow orders
  from diagnostic sheets.
- `research/v0_8_simple_core_shadow_baseline.py` refuses to load Pool A scanner
  candidates from diagnostic sheets.
- `research/recovery_regime_shadow_policy_audit.py` refuses to count diagnostic
  scanner rows as recovery-state evidence.
- `archive/shadow_risk_logger.py` skips diagnostic sheets and appends no shadow
  risk records.

Manual verification:

1. Open `archive/pool_a_daily_trade_sheet.json`.
2. If `status` starts with `WARN_EXTERNAL_DATA` or
   `trade_sheet_type = DIAGNOSTIC_ONLY`, confirm `trade_allowed`,
   `paper_execution_allowed`, and `shadow_allowed` are all `false`.
3. Confirm `buy_orders_for_tomorrow`, `exit_orders_for_tomorrow`, and
   `top_signals` are empty.
4. Open the dashboard and confirm the Pool A AI Trade Sheet shows the
   `DIAGNOSTIC_ONLY` warning instead of buy/sell recommendations.
5. Confirm shadow reports either show zero Pool A shadow orders or an explicit
   diagnostic block reason.

## Safety Confirmation

No live trading was enabled. The workflow and CI wrapper force:

- `TRADING_MODE=paper`
- `LIVE_TRADING_ENABLED=false`

The CI wrapper also monkey-patches Pool B's execution router hook so broker or
dummy execution-router calls are suppressed during the GitHub workflow run.
