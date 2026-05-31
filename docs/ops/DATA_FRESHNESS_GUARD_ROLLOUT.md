# Data Freshness Guard Rollout

This is a trading-safety rule for research/reporting paths. It does not enable live trading, place orders, call broker/execution code, mutate production JSON state, or modify `approved_universe.json`.

## Standard Schema

Use `research/data_freshness_guard.py` for freshness checks. Promotion-facing scripts should expose:

| Field | Meaning |
| --- | --- |
| `freshness_status` | `FRESH`, `STALE`, `MISSING`, `NEEDS_MARKET_CALENDAR`, or `UNKNOWN` |
| `latest_data_date` | Latest OHLCV/scanner/report data date observed |
| `as_of_date` | Date the report/dashboard is judging |
| `max_allowed_lag_days` | Allowed trading-day lag before stale |
| `is_trading_day_assumed` | Weekend-only trading-day assumption until a full NSE holiday calendar is wired in |
| `promotable` | `true` only when freshness is safe enough for promotion language |
| `reason_codes` | Machine-readable reason list |

Required reason codes include `DATA_FRESH`, `DATA_STALE`, `DATA_MISSING`, `NEEDS_MARKET_CALENDAR`, `WEEKEND_OR_HOLIDAY_AMBIGUOUS`, `POINT_IN_TIME_UNSAFE`, `PROMOTION_BLOCKED_STALE_DATA`, and `REPORT_ONLY_NOT_PROMOTABLE`.

## Promotion Rule

Freshness can allow research reporting, but it cannot be ignored for promotion. Any stale, missing, unknown, weekend/holiday ambiguous, report-only, or point-in-time unsafe chain must be labeled:

`NOT_PROMOTABLE_DUE_TO_STALE_DATA`

This applies to language such as promote, approved, production-ready, recovery certified, strategy active, buy/actionable, router allowed, HMM approved, or v0.7/v0.8 ready.

## Guarded Paths

The shared guard now supports:

- `research/data_freshness_guard.py`: reusable schema and markdown section.
- `research/research_data_freshness_rollout.py`: cross-report inventory and strategy-level promotion gate.
- `research/v0_8_promotion_path_audit.py`: blocks paper-shadow promotion when freshness is not `PASS`.
- `research/v0_8_simple_core_promotion_hardening.py`: treats stale Simple Core/full-system freshness as blocking.
- `research/v0_8_input_chain_refresh.py`: marks v0.8 refreshed/static inputs as promotable or not promotable.
- `research/pre_execution_stale_signal_validator.py`: keeps stale scanner candidates non-promotable and report-only.
- `scripts/run_daily_paper_bot_ci.py`: carries stale/non-promotable candidate counts into CI artifacts.
- `dashboard_v2.py`: shows visible warnings for stale Pool A sheet, HMM posture/recovery state, and stale dashboard state files.

## Research Report vs Promotion-Ready Report

A stale report may still be useful if it clearly says it is research-only. It must not look like a normal approval or upgrade. The report should include the latest data date, as-of date, freshness status, promotable flag, and reason codes.

A promotion-ready report requires a fresh chain plus separate corporate-action, point-in-time, survivorship, cost, and workflow checks where relevant.

## Dashboard and CI Behavior

Dashboard readers must surface stale scanner/regime/holding/strategy-health data with visible warnings. CI reports include pre-execution validator counts for blocked, watched, and non-promotable candidates. Neither dashboard nor CI may call live broker/execution code as part of freshness checks.

## Known Limitation

There is not yet a full NSE holiday calendar in the freshness guard. Weekend and holiday ambiguity is therefore conservative: the guard returns `NEEDS_MARKET_CALENDAR` instead of pretending the data is fresh.

## Safe Verification

Run:

```powershell
python -m py_compile research/data_freshness_guard.py research/research_data_freshness_rollout.py research/pre_execution_stale_signal_validator.py
pytest test_data_freshness_guard.py test_pre_execution_stale_signal_validator.py -q
git diff --check
```
