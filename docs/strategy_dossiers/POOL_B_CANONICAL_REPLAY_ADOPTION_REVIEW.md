# Pool B Canonical Replay Adoption Review

## Purpose
This dossier records the review gate for deciding whether the refreshed staged Pool B `A_BASELINE` replay should replace the current canonical Pool B research replay files under `reports/pool_b_production_replay/`.

The review is research-only. It does not copy files, place orders, mutate runtime JSON, modify live Pool B execution logic, or change `approved_universe.json`.

## Context
The refreshed staged chain extends through the latest available OHLCV date and uses the production-faithful `A_BASELINE` exit mode. The current canonical chain is still `B_RECOVERY_TREND`, which has stronger historical headline return but is research-grade rather than production-faithful.

## Review Questions
1. Is the staged chain fresher than the canonical chain?
2. Are output schemas compatible with the canonical replay files?
3. Are failed symbol mappings documented?
4. Are corporate-action, PIT universe, survivorship, and close-based replay risks still visible?
5. Would adoption materially change headline Pool B metrics?

## Allowed Decisions
- `ADOPT_REBUILT_AS_CANONICAL_RESEARCH_REPLAY`
- `KEEP_STAGED_PENDING_REVIEW`
- `PARTIAL_ADOPT_EQUITY_ONLY`
- `REJECT_REBUILT_CHAIN`

## Adoption Procedure If Approved
1. Back up the existing canonical `reports/pool_b_production_replay/` files.
2. Copy staged rebuilt equity, trades, and positions to canonical names.
3. Regenerate canonical summary, yearly returns, and report for `A_BASELINE`.
4. Rerun Pool B certification, variant/cap audit, PIT/data-guard audit, Data Freshness Guard, and Strategy Health Monitor.
5. Confirm no runtime JSON, broker/execution code, live Pool B logic, or `approved_universe.json` changed.

## Safety
This review must not enable live trading, place orders, call broker or execution modules, mutate `paper_trades.json`, mutate `master_regime.json`, modify Pool A/Pool B live execution logic, or modify `approved_universe.json`.
