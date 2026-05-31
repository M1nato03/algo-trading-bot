# Pool B Canonical Replay Adoption Review

## Purpose
This dossier records the review gate for deciding whether refreshed staged Pool B replay outputs should replace the canonical Pool B research replay files under `reports/pool_b_production_replay/`.

The review is research-only. It does not copy files, place orders, mutate runtime JSON, modify live Pool B execution logic, or change `approved_universe.json`.

## Context
The first refreshed staged chain extended through the latest available OHLCV date but used the production-faithful `A_BASELINE` exit mode. The canonical chain used `B_RECOVERY_TREND`, so direct adoption was rejected because of material variant mismatch.

A follow-up rebuild reconstructed the exact canonical research variant by importing `research.pool_b_production_historical_simulator` with `exit_variant=B_RECOVERY_TREND`. That rebuild extended the canonical research variant through 2026-05-29 and produced a same-variant adoption recommendation.

## Review Questions
1. Is the staged chain fresher than the canonical chain?
2. Are output schemas compatible with the canonical replay files?
3. Are failed symbol mappings documented?
4. Are corporate-action, PIT universe, survivorship, and close-based replay risks still visible?
5. Would adoption materially change headline Pool B metrics?

## Allowed Decisions
- `ADOPT_REBUILT_AS_CANONICAL_RESEARCH_REPLAY`
- `ADOPT_REBUILT_B_TREND_AS_CANONICAL_RESEARCH`
- `KEEP_STAGED_PENDING_REVIEW`
- `PARTIAL_ADOPT_EQUITY_ONLY`
- `REJECT_REBUILT_CHAIN`

## Adoption Procedure If Approved
1. Back up the existing canonical `reports/pool_b_production_replay/` files.
2. Copy staged rebuilt equity, trades, and positions to canonical names.
3. Regenerate canonical summary, yearly returns, and report for the adopted variant.
4. Rerun Pool B certification, variant/cap audit, PIT/data-guard audit, Data Freshness Guard, and Strategy Health Monitor.
5. Confirm no runtime JSON, broker/execution code, live Pool B logic, or `approved_universe.json` changed.

## Adoption Applied
The approved research adoption path is now:

- Adopt staged `pool_b_recovery_trend_rebuilt_*` files, not staged `A_BASELINE` files.
- Mark canonical replay variant as `B_RECOVERY_TREND`.
- Keep `B_RECOVERY_TREND` as research-grade.
- Keep `A_BASELINE` as the production-faithful default.
- Keep Pool B at `WATCH`; do not promote to `ACTIVE`.

The adoption apply script is `research/pool_b_canonical_replay_adoption_apply.py`. It backs up existing canonical replay outputs, copies only the rebuilt `B_RECOVERY_TREND` files, regenerates canonical derived outputs, and writes an adoption audit trail under `reports/pool_b_certification/`.

## Safety
This review must not enable live trading, place orders, call broker or execution modules, mutate `paper_trades.json`, mutate `master_regime.json`, modify Pool A/Pool B live execution logic, or modify `approved_universe.json`.
