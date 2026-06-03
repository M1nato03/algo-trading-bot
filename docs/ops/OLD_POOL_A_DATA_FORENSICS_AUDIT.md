# Old Pool A Data Forensics Audit

## Current Verdict
`SURVIVORSHIP_RISK` and `POINT_IN_TIME_UNSAFE`.

Old Pool A remains the champion benchmark, but not a data-integrity-promotable production engine.

## Core Finding
`archive/build_master_dataset.py` builds the historical master dataset by filtering to `approved_universe.json`. That is static universe reuse unless a separate PIT constituent source is provided.

## Required Before Promotion
- Historical constituent membership by date.
- Delisted/renamed/merged symbol mapping evidence.
- Corporate-action and dividend handling proof beyond adjusted-price proxy.
- Near-close/next-open execution realism report.
- Rerun the data-integrity promotion checklist.

## Safety
No live trading, broker calls, production JSON mutation, or `approved_universe.json` edits are permitted by this audit.
