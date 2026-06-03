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

## Slot Grid Root Cause

The first dashboard fix reconstructed the headline Pool B card, but the Slot Grid still consumed `dip_status["slots"]` independently. The reconstructed slot entries initially contained only symbol/status fields, while the old renderer expected derived-cache keys such as entry price and current price. Missing numeric fields defaulted to zero, so real positions appeared as:

- `+0.00%`
- `₹0 → ₹0`

That was a source mismatch inside the dashboard: the headline card used reconstructed ledger accounting, while Slot Grid still behaved like a derived-cache renderer.

## Source-Of-Truth Hierarchy

Pool B dashboard/accounting should use this hierarchy:

1. `dip_buyer_trades.json` is the source-of-truth trade ledger.
2. `dip_buyer_status.json` is a derived dashboard export.
3. `pool_b_history.json` and `pool_b_analytics.json` are derived reporting caches.
4. Generated cache/report files should stay local/ignored by default.

The dashboard must not show a clean 0-position default if the source-of-truth ledger has open positions.

## Unified Runtime View Rule

Every Pool B dashboard widget must use the same runtime view:

- headline card
- realized/unrealized P&L metrics
- open/max slots
- vault balance
- Slot Grid
- equity curve labels
- trade history source labels

The unified view is built from `dip_buyer_trades.json` first, with derived files treated as optional cache. If derived cache is missing/reset, the view is labelled:

```text
RECONSTRUCTED_FROM_DIP_BUYER_TRADES
```

## Dashboard Behavior Now

`dashboard_v2.py` now reconciles `dip_buyer_status.json` against `dip_buyer_trades.json`.

If the derived status is missing/reset but the ledger has activity, the dashboard:

- emits `POOL_B_DERIVED_CACHE_MISSING_OR_RESET`
- reconstructs Pool B summary from `dip_buyer_trades.json`
- labels the source as `RECONSTRUCTED_FROM_DIP_BUYER_TRADES`
- uses ledger positions for the Pool B card, holdings table, slots, and equity curve
- avoids displaying `0.00%` return when MTM is unavailable

## Realized Vs Unrealized

Definitions used by the dashboard:

- Realized P&L: closed `SELL` rows only.
- Unrealized / MTM P&L: open position mark-to-market gain/loss.
- Total Pool B P&L: realized plus unrealized when current prices are available, or the ledger's current equity delta when present.

Open-position MTM is no longer labelled as realized P&L.

## Fake-Zero Display Ban

For a real open position, the dashboard must never show:

- `₹0 → ₹0`
- `+0.00%`

unless entry value and current value genuinely prove a zero return.

If current price/value is missing, show:

```text
MTM_UNAVAILABLE
```

If entry price/shares are missing, show:

```text
POSITION_DATA_INCOMPLETE
```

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
