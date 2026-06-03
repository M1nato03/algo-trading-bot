# Pool B Dashboard Runtime Reconciliation

Date: 2026-06-04

This fix is dashboard/accounting/reporting only. It does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify `paper_trades.json`, modify `master_regime.json`, modify Pool A/Pool B execution logic, or modify `approved_universe.json`.

## Root Cause

The Pool B dashboard card was reading summary values from the derived dashboard export `dip_buyer_status.json`. After Git artifact cleanup, generated runtime/cache files are intentionally ignored and may be missing locally:

- `dip_buyer_status.json`
- `pool_b_history.json`
- `pool_b_analytics.json`
- `portfolio_summary.json`
- `equity_history.json`

When `dip_buyer_status.json` was missing, `dashboard_v2.py` loaded an empty dict and then fell back to display defaults:

- Pool B equity: `500000`
- return: `0.00%`
- open positions: `0/8`
- vault: `50000`

That was misleading because `dip_buyer_trades.json` still had real Pool B ledger state and open positions.

## Source-Of-Truth Hierarchy

Pool B dashboard/accounting should use this hierarchy:

1. `dip_buyer_trades.json` is the source-of-truth trade ledger.
2. `dip_buyer_status.json` is a derived dashboard export.
3. `pool_b_history.json` and `pool_b_analytics.json` are derived reporting caches.
4. Generated cache/report files should stay local/ignored by default.

The dashboard must not show a clean 0-position default if the source-of-truth ledger has open positions.

## Dashboard Behavior Now

`dashboard_v2.py` now reconciles `dip_buyer_status.json` against `dip_buyer_trades.json`.

If the derived status is missing/reset but the ledger has activity, the dashboard:

- emits `POOL_B_DERIVED_CACHE_MISSING_OR_RESET`
- reconstructs Pool B summary from `dip_buyer_trades.json`
- labels the source as `RECONSTRUCTED_FROM_DIP_BUYER_TRADES`
- uses ledger positions for the Pool B card, holdings table, slots, and equity curve
- avoids displaying `0.00%` return when MTM is unavailable

If current prices / market values are unavailable, return is shown as:

```text
MTM_UNAVAILABLE
```

instead of pretending the return is `0.00%`.

## Reconciliation Report

Run:

```powershell
python research/pool_b_runtime_dashboard_reconciliation.py
```

or with the bundled runtime if local Python is unavailable:

```powershell
& 'C:\Users\JENIL\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' research/pool_b_runtime_dashboard_reconciliation.py
```

Outputs:

- `reports/dashboard_integrity/pool_b_runtime_dashboard_reconciliation.md`
- `reports/dashboard_integrity/pool_b_runtime_dashboard_reconciliation.json`
- `reports/dashboard_integrity/pool_b_runtime_dashboard_reconciliation.csv`

These are generated reports and should not be committed by default.

## Why Not Re-Track Generated Runtime Artifacts

Re-tracking generated files would hide the real design issue. The dashboard should be resilient when derived cache files are missing, stale, or reset. Git should not be used to make derived cache files look canonical.

Keep these local/ignored by default:

- `dip_buyer_status.json`
- `pool_b_history.json`
- `pool_b_analytics.json`
- `reports/dashboard_integrity/*`

Keep `dip_buyer_trades.json` tracked only temporarily until a better paper-state bootstrap/persistence design replaces Git-backed state.
