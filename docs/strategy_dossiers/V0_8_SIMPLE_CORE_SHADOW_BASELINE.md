# V0.8 Simple Core Shadow Baseline

## Purpose
Run `V0_8_SIMPLE_CORE` as a formal side-by-side shadow baseline only.

## Architecture
- Old Pool A Champion
- HMM_3_TRAIN_EXPANDING strict scaler
- Defensive Sleeve: 70% Gold/GOLDBEES, 30% Bharat Bond/EBBETF0430

## Current Permission
`SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS`; allowed action is `SHADOW_ONLY`.

## Hard Prohibitions
- No live trading.
- No orders.
- No broker/execution_router calls.
- No `paper_trades.json` mutation.
- No `master_regime.json` mutation.
- No Pool A or Pool B execution logic changes.
- No `approved_universe.json` changes.

## Promotion Boundary
This runner can generate shadow evidence, but it cannot approve tiny paper or replace the current paper executor.