# Old Pool A PIT Manual Evidence Intake

This intake system exists so we can add external point-in-time index membership evidence without editing parser code.

## Safety

- Research/data-integrity only
- No live trading
- No order placement
- No broker or execution-router calls
- No mutation of `paper_trades.json`, `master_regime.json`, `approved_universe.json`, or live strategy logic

## File Location

- Manual evidence folder: `data/pit_universe_raw/manual_evidence/`
- Intake template: `data/pit_universe_raw/manual_evidence/manual_pit_membership_evidence_template.csv`

## CSV Schema

Required columns:

- `symbol`
- `index_name`
- `membership_start`
- `membership_end`
- `evidence_type`
- `source_name`
- `source_url_or_file`
- `source_date`
- `source_confidence`
- `notes`

## Allowed `evidence_type`

- `INDEX_MEMBERSHIP_INTERVAL`
- `INDEX_ENTRY_ANNOUNCEMENT`
- `INDEX_EXIT_ANNOUNCEMENT`
- `IPO_INDEX_ENTRY`
- `SYMBOL_RENAME_LINEAGE`
- `MERGER_LINEAGE`
- `DELISTING_PROOF`
- `MANUAL_REVIEW_NOTE`

## Allowed `source_confidence`

- `HIGH_OFFICIAL`
- `MEDIUM_OFFICIAL_DERIVED`
- `MEDIUM_PUBLIC_ARCHIVE`
- `LOW_UNVERIFIED`
- `REJECTED`

## What Counts Toward Strict PIT Membership

Only rows with all of the following are allowed into `pit_index_membership.csv`:

- `source_confidence` is `HIGH_OFFICIAL` or `MEDIUM_OFFICIAL_DERIVED`
- `evidence_type` is membership-eligible:
  - `INDEX_MEMBERSHIP_INTERVAL`
  - `INDEX_ENTRY_ANNOUNCEMENT`
  - `INDEX_EXIT_ANNOUNCEMENT`
  - `IPO_INDEX_ENTRY`
- `symbol` is non-empty
- `index_name` normalizes successfully
- `membership_start` parses correctly
- `source_url_or_file` is present

`LOW_UNVERIFIED` and `REJECTED` rows never count as PIT membership.

## What Can Still Be Stored But Not Counted

- `SYMBOL_RENAME_LINEAGE`
- `MERGER_LINEAGE`
- `DELISTING_PROOF`
- `MANUAL_REVIEW_NOTE`

These can still be valuable for lineage/delisting context, but they do not automatically clear the PIT blocker.

## Validation Behavior

The loader writes:

- `reports/pit_universe/manual_pit_evidence_validation.csv`
- `reports/pit_universe/manual_pit_evidence_coverage_impact.csv`
- `reports/pit_universe/manual_pit_evidence_report.md`

Placeholder rows are expected in the template. If they are blank or low-confidence, coverage should not move.

## Practical Intake Rules

1. Prefer official NSE / Nifty Indices sources.
2. If using a derived official source, keep the exact file or URL in `source_url_or_file`.
3. Use `notes` to explain any symbol rename, merger, or interval assumption.
4. Do not promote Old Pool A based on manual evidence alone unless the central PIT/data-integrity audits say coverage is now sufficient.
