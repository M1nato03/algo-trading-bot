# Research Data Freshness Guard

Research and reporting scripts must verify local OHLCV/data freshness before turning shadow observations into recommendations. A stale cache can make a risk layer look safer than it is, because forward returns and recovery windows may simply be unavailable.

Use `research/data_freshness_guard.py` for reusable checks:

- `get_latest_available_date(symbol, data_source, cache_path)` returns the latest OHLCV date for one symbol.
- `compare_to_status_date(latest_date, status_date, max_allowed_lag_trading_days=1)` flags missing or stale data against a report/status date.
- `standard_freshness_result(latest_data_date, as_of_date, ...)` returns the promotion-gate schema: `freshness_status`, `latest_data_date`, `as_of_date`, `max_allowed_lag_days`, `is_trading_day_assumed`, `promotable`, and `reason_codes`.
- `not_promotable_label(result)` returns `NOT_PROMOTABLE_DUE_TO_STALE_DATA` when a report must not support promotion language.
- `summarize_freshness(symbols, status_date)` creates a table with `symbol`, `status_date`, `latest_available_date`, `lag_days`, `stale_data`, `missing_data`, and forward-window availability.
- `format_markdown_freshness_section(summary)` renders the freshness table for research reports.

## Centralized Rollout

Use `research/research_data_freshness_rollout.py` for the cross-report audit. It scans major research areas and writes:

- `reports/data_freshness/research_data_freshness_inventory.csv`
- `reports/data_freshness/research_data_freshness_issues.csv`
- `reports/data_freshness/research_data_freshness_by_strategy.csv`
- `reports/data_freshness/research_data_freshness_gate_summary.csv`
- `reports/data_freshness/research_data_freshness_report.md`

The rollout classifies files as `DAILY_MARKET_DATA`, `WEEKLY_RESEARCH`, `MONTHLY_REBALANCE`, `STATIC_DESIGN_DOC`, `HISTORICAL_BACKTEST_ARCHIVE`, or `UNKNOWN`. Promotion-oriented research should require a `PASS` freshness gate for the current report chain before it is used as governance evidence.

## Conservative Rule

Stale data must force a conservative recommendation. A report may keep collecting evidence, but it should not promote a guard, strategy, or execution rule when the symbols being evaluated have stale or missing OHLCV data.

Any stale, missing, unknown, weekend/holiday ambiguous, report-only, or point-in-time unsafe chain must be marked `NOT_PROMOTABLE_DUE_TO_STALE_DATA` with `PROMOTION_BLOCKED_STALE_DATA` and `REPORT_ONLY_NOT_PROMOTABLE` reason codes.

No strategy promotion should happen when forward windows are unavailable. If 5D, 10D, or 20D forward behavior cannot be measured because the cache ends before or near the status date, the report should use a defensive label such as `KEEP_SHADOW_MODE_DATA_STALE`.

Every research report that relies on cached market data should show:

- the status date being evaluated;
- the latest available data date;
- trading-day lag;
- stale and missing-data flags;
- 5D, 10D, and 20D forward-window availability.

This utility is read-only. It must not call broker or execution modules, place orders, mutate production JSON state, or edit trade history.
