# PA52 Dashboard Prospective OOS Panel

## Verdict

The active `dashboard_v2.py` Strategy Arena Registry tab now includes a
read-only `PA52 Prospective OOS Monitor` subsection. It displays fresh-sample
readiness for the frozen Price Action 52W primary and Router C without changing
either candidate.

## Displayed evidence

The panel reads:

- `pa52_prospective_oos_monitor_readiness.csv`
- `pa52_prospective_oos_sample_status.csv`
- `pa52_prospective_oos_primary_candidate_tracking.csv`
- `pa52_prospective_oos_router_c_tracking.csv`
- `pa52_prospective_oos_decision_thresholds.csv`

Summary cards show the latest data date, freeze date, first eligible date,
eligible days, eligible trades, sample status, recertification readiness, and
final monitor label.

Expandable read-only tables show:

- primary PA52 tracking;
- Router C tracking;
- prospective OOS decision thresholds.

The loaded tables can be downloaded as CSV. Refresh only reruns the Streamlit
view and rereads existing monitor reports.

## Current sample

- Latest data: `2026-06-16`
- First eligible date: `2026-06-22`
- Eligible days/trades: `0 / 0`
- Sample status: `INSUFFICIENT_SAMPLE`
- Recertification ready: `False`
- Monitor label:
  `PRICE_ACTION_52W_PROSPECTIVE_OOS_MONITOR_WAITING_FOR_SAMPLE`

When monitor files are unavailable, the dashboard fails gracefully and directs
the user to run:

`python research/price_action_52w_prospective_oos_monitor.py`

## Exact next task

`ACCUMULATE_POST_FREEZE_PA52_PRIMARY_AND_ROUTER_C_SAMPLE`

## Safety

The panel has no trade, approval, routing, execution, scanner, paper-trading,
or runtime-state mutation controls.

Research-only monitor. It does not authorize live trading, broker execution,
tiny paper, or production routing.
