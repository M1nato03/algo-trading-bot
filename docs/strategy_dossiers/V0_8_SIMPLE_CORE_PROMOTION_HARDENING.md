# V0.8 Simple Core Promotion Hardening

## Role
`V0_8_SIMPLE_CORE` is the cleaner promotion candidate for a future paper-shadow baseline because it excludes Low-Vol and Pool B while retaining Old Pool A, HMM_3_TRAIN_EXPANDING, and Defensive Sleeve.

## Current Verdict
Promotion verdict: **SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS**.

## PIT Universe Update
Archived OOS signal parquet reduces current-universe dependency, but delisted/symbol-change representation is not proven. The only allowed action remains `SHADOW_ONLY`; no tiny paper, no `paper_trades.json` mutation, and no executor replacement.

## Hard Rules
- Research baseline status does not imply paper mutation permission.
- Paper-shadow promotion requires cleared data freshness, corporate-action, dividend, survivorship, PIT universe, benchmark, and HMM persistence checks.
- `paper_trades.json`, `master_regime.json`, execution code, and `approved_universe.json` must remain untouched until a separate explicit promotion task approves otherwise.

## Next Task
Collect delisted/symbol-change representation evidence for Old Pool A OOS universe, then rerun Simple Core readiness.