# Corporate Action and Data Guard Promotion Checklist

Research/documentation only. This checklist defines what must be true before a research baseline such as Full System v0.8 can move toward paper-shadow governance.

## Current Verdict

Full System v0.8 may remain a research baseline candidate, but paper-shadow promotion is blocked until data guard evidence is upgraded.

## Required Guard Areas

| Area | Promotion Requirement |
| --- | --- |
| Split handling | Adjusted OHLCV must be verified around recent split symbols; suspicious one-day jumps must be cleared. |
| Dividend handling | Either explicit dividend cashflows are modeled or adjusted-close proxy limitations are documented. |
| Survivorship/current-universe bias | Point-in-time universe and delisted-symbol coverage must be available, or bias must remain a blocker. |
| Point-in-time discipline | Features must be computed using only historical data available at the decision date. |
| OHLCV quality | Missing dates, duplicate dates, stale symbols, zero prices, and abnormal jumps must be reported and cleared. |
| Benchmark integrity | NIFTY, GoldBees, and Bharat Bond sources and adjustment assumptions must be documented. |
| Engine certification | Old Pool A, HMM, Low-Vol, Pool B, Defensive Sleeve, and Full System v0.8 must each have explicit PASS/WARN/FAIL/UNKNOWN rows. |

## Promotion Rules

- `PASS`: acceptable for promotion evidence.
- `WARN`: acceptable for research baseline only if disclosed.
- `UNKNOWN`: not acceptable for paper-shadow promotion.
- `FAIL`: blocker.

## v0.8 Gate

v0.8 requires:

- Data Freshness Guard PASS for the current v0.8 chain.
- Corporate Action/Data Guard snapshot with no unresolved processing errors or manual review blockers.
- Verified split adjustment for recent corporate-action symbols.
- PIT universe/sector-membership evidence for Low-Vol and Pool B, or explicit downgrade to research-only satellite.
- Dividend/split assumptions documented in the replay report.

## Next Implementation

Run:

```powershell
python research/corporate_action_data_guard_promotion_checklist.py
```

Outputs are written under `reports/data_integrity/`.

No live trading, broker calls, production JSON mutation, Pool A/Pool B execution changes, or `approved_universe.json` edits are permitted.
