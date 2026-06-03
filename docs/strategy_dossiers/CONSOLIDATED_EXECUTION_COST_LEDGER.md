# Consolidated Execution Cost Ledger

This dossier records the governance scope for `research/consolidated_execution_cost_ledger.py`.

## Purpose
Create one research-only ledger that separates component turnover, router allocation churn, rebalance turnover, incremental friction, and double-count risk.

## Safety Scope
- No live trading.
- No broker or execution-router calls.
- No mutation of `paper_trades.json`, `master_regime.json`, production JSON state, live strategy logic, or `approved_universe.json`.
- Outputs are research/reporting artifacts only.

## Default Cost Stance
The current recommended scenario is `CONSERVATIVE_HALF_TURNOVER_25BPS_SEPARATED_REVIEW`. It is a conservative reporting assumption, not broker-verified cost truth.

## Governance
- `V0_8_SIMPLE_CORE` remains `SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS`.
- `V0_8_CORE_PLUS_LOWVOL_5` remains research-only because Low-Vol has PIT sector warnings.
- `POOL_B_RECOVERY` remains `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS`.
- Tiny paper is not approved by this ledger.

## Next Step
Build a verified broker/statutory fee configuration and a netted portfolio-level order-intent ledger.
