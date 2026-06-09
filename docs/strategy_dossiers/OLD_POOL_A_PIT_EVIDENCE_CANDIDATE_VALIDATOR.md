# Old Pool A PIT Evidence Candidate Validator

This validator creates a reviewable candidate intake sheet for external PIT evidence and audits whether candidate membership windows overlap cleanly with Old Pool A trade dates.

## Safety
- Data-integrity validation only
- No live trading
- No order placement
- No broker or execution-router calls
- No mutation of `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic

## Inputs
- Optional candidate CSV: `data/pit_universe_raw/manual_evidence/pit_symbol_evidence_candidates.csv`
- Template fallback: `data/pit_universe_raw/manual_evidence/pit_symbol_evidence_candidates_template.csv`

## Candidate Statuses
- `ACCEPTABLE_FOR_MANUAL_TEMPLATE`
- `NEEDS_DATE`
- `NEEDS_SOURCE`
- `LOW_CONFIDENCE_NOT_ACCEPTED`
- `INVALID`
- `PLACEHOLDER`

## Overlap Rule
Candidate evidence is not auto-accepted into PIT coverage. Trade dates must still be checked against the proposed membership window so post-listing additions are not backfilled into earlier trades.
