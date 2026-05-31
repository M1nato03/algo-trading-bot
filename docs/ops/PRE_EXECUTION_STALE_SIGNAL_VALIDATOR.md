# Pre-Execution Stale Signal Validator

## Why This Exists

The daily Pool A scanner can produce `buy_orders_for_tomorrow`, but a previous
cycle signal must not be trusted near execution time without a fresh check. The
ITC-style discrepancy is the failure mode: an older algorithmic Buy can conflict
with a current symbol-level technical Strong Sell. The system must treat that as
a safety problem, not as a broad-regime override problem.

## Scope

The validator is implemented in:

- `research/pre_execution_stale_signal_validator.py`

Outputs are report-only:

- `reports/pre_execution/pre_execution_validation_report.md`
- `reports/pre_execution/pre_execution_validation.json`
- `reports/pre_execution/pre_execution_validation.csv`

It does not enable live trading, place orders, call broker/execution code,
mutate `paper_trades.json`, mutate `master_regime.json`, or modify
`approved_universe.json`.

## 3:20 PM Validation Logic

Each Pool A scanner Buy/Sell candidate is classified as:

- `ALLOW`
- `WATCH`
- `BLOCK`

Checks:

1. Signal age: scanner sheet date must match the current trading date. Previous
   cycle Buy signals are blocked by default.
2. Near-execution freshness: latest OHLCV must be fresh for the 3:20 PM
   decision. Missing/stale data blocks candidates.
3. Weekend/holiday uncertainty: if no fresh bar is expected because the current
   date is not a trading day, the report uses `NEEDS_MARKET_CALENDAR` instead
   of pretending the signal is fresh.
4. Symbol-level trend veto: local OHLCV proxy checks price vs SMA20/SMA50/SMA200,
   20D/60D returns, latest close vs previous close, and volume confirmation.
5. External technical state: optional values such as `STRONG_SELL`, `SELL`,
   `NEUTRAL`, `BUY`, and `STRONG_BUY` can be supplied. `STRONG_SELL` blocks Buy
   candidates unless explicit `override_test_mode` is used.

## Bull Regime Limitation

A broad bull regime can make risk-taking more acceptable, but it cannot override:

- stale scanner signal
- missing/stale OHLCV
- diagnostic-only Pool A sheet
- external `STRONG_SELL`
- severe symbol-level downtrend

When broad bull context is present but the symbol-level safety rule still blocks
the candidate, the report includes:

- `BULL_REGIME_NOT_SYMBOL_OVERRIDE`

## Diagnostic Sheet Blocking

Diagnostic Pool A scanner sheets are non-tradable. If the sheet contains either:

- `trade_sheet_type = DIAGNOSTIC_ONLY`
- `diagnostic_only = true`

then all candidates are blocked with:

- `DIAGNOSTIC_SHEET_NON_TRADABLE`

This protects fallback files from being used as paper orders, shadow orders, or
governance evidence.

## Reason Codes

Expected reason codes include:

- `STALE_SIGNAL`
- `FRESH_SIGNAL`
- `DATA_STALE`
- `DATA_MISSING`
- `NEEDS_MARKET_CALENDAR`
- `EXTERNAL_STRONG_SELL_VETO`
- `SYMBOL_DOWNTREND_VETO`
- `BULL_REGIME_NOT_SYMBOL_OVERRIDE`
- `DIAGNOSTIC_SHEET_NON_TRADABLE`
- `VOLUME_NOT_CONFIRMED`
- `VALIDATION_ALLOW`
- `VALIDATION_WATCH`
- `VALIDATION_BLOCK`

## CI Integration

The Daily Paper Trading Bot CI wrapper runs the validator after the Pool A daily
scanner. The validator writes reports only. If candidates are blocked or placed
on watch, the CI stage records `WARN`; it does not convert those candidates into
orders.

## Manual Verification

1. Open `archive/pool_a_daily_trade_sheet.json` and confirm its date/status.
2. Run `python research/pre_execution_stale_signal_validator.py`.
3. Open `reports/pre_execution/pre_execution_validation_report.md`.
4. Confirm stale previous-cycle Buy candidates are `BLOCK`.
5. Confirm diagnostic-only sheets are `BLOCK`.
6. Confirm any external `STRONG_SELL` Buy candidate is `BLOCK`.
7. Confirm no production state file changed.
