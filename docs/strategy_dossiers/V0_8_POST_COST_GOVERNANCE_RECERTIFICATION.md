# V0.8 Post-Cost Governance Recertification

Research-only governance recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- V0.8 Simple Core label: `SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_STALE_WARNING`
- Full System label: `RESEARCH_OR_SHADOW_ONLY_VERIFIED_COMPONENT_COSTS_NOT_PROMOTABLE`
- HMM label: `SHADOW_ADVISOR_ONLY_HARD_GATE_BLOCKED`
- Old Pool A label: `ACCEPT_AS_SHADOW_BASELINE_ONLY`
- Current cost quality: `VERIFIED_COMPONENT_LEVEL_COST_MODEL`
- Cost caveat: `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING`
- Snapshot replay validated: `False`
- Component curve source mode: `DEFAULT`
- Component curve caveat: `False`
- Exact next task: `REFRESH_STALE_INPUTS_AND_RERUN_RECERTIFICATION`

## What Improved
- Previous cost blocker was `APPROXIMATE_COST_MODEL`.
- Current cost quality is `VERIFIED_COMPONENT_LEVEL_COST_MODEL`.
- V0.8 Simple Core and full-system variants now have component-level verified broker-fee cost evidence.
- Cost blocker status moved to `REDUCED_TO_CHILD_ORDER_CAVEAT`.

## Performance Table
| system | variant_name | gross_return_pct | gross_cagr_pct | gross_max_drawdown_pct | fees_only_net_return_pct | fees_only_net_cagr_pct | fees_only_net_max_drawdown_pct | fees_only_cost_drag_pct_points | fees_plus_10bps_net_return_pct | fees_plus_10bps_net_cagr_pct | fees_plus_10bps_net_max_drawdown_pct | fees_plus_10bps_cost_drag_pct_points | effective_bps_fees_only | effective_bps_fees_plus_10bps | cost_quality_label | net_equity_method | promotion_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0.8 Simple Core | V0_8_SIMPLE_CORE | 304.3966 | 30.5562 | -20.8212 | 266.124 | 28.1025 | -22.8053 | 38.2726 | 232.3849 | 25.7608 | -24.8677 | 72.0117 | 11.374 | 21.374 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | RESEARCH_ONLY_NOT_PROMOTABLE |
| Full System V0_8_CORE_PLUS_LOWVOL_5 | V0_8_CORE_PLUS_LOWVOL_5 | 313.6343 | 31.1201 | -20.8215 | 273.9647 | 28.6215 | -22.8334 | 39.6696 | 239.8191 | 26.2927 | -24.8784 | 73.8152 | 11.6458 | 21.6458 | VERIFIED_COMPONENT_LEVEL_COST_MODEL | NET_EQUITY_APPROX_COMPONENT_LEVEL | RESEARCH_ONLY_NOT_PROMOTABLE |

## Blocker Ledger
| blocker_id | affected_system | severity | current_status | evidence | required_resolution | dashboard_shadow_allowed | tiny_paper_allowed | production_allowed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WARN_STALE | V0_8_SIMPLE_CORE;FULL_SYSTEM;HMM | BLOCKING_FOR_TINY_PAPER | OPEN | reports/governance/hmm_v0_8_freshness_cost_recertification_summary.csv | Refresh stale inputs and rerun freshness/data-integrity recertification. | True | False | False |
| CHILD_ORDER_EXECUTION_COST_PROOF_MISSING | V0_8_SIMPLE_CORE;FULL_SYSTEM | BLOCKING_FOR_EXECUTION_CERTIFICATION | OPEN | reports/governance/v0_8_verified_component_cost_blocker_update.csv | Build child-order execution ledger for underlying component symbols. | True | False | False |
| HMM_HARD_GATE_BLOCKED | HMM;V0_8_SIMPLE_CORE;FULL_SYSTEM | BLOCKING | OPEN | reports/governance/hmm_v0_8_freshness_cost_recertification_summary.csv | Keep HMM shadow/advisor only until freshness, leakage, and stability are cleared. | True | False | False |
| LOW_VOL_PIT_SECTOR_BLOCKER | FULL_SYSTEM_V0_8_CORE_PLUS_LOWVOL_5 | BLOCKING_FOR_PROMOTION | OPEN | reports/governance/v0_8_verified_component_cost_blocker_update.csv | Resolve Low-Vol PIT sector membership/data-integrity evidence. | True | False | False |
| POOL_B_SURVIVORSHIP_WARNING | POOL_B;FULL_SYSTEM_CONTEXT | WATCH | OPEN | Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS in current governance. | Resolve Pool B PIT/current-universe/default-variant blockers before activation. | True | False | False |
| LIVE_ROUTER_BLOCKED | ALL | BLOCKING | OPEN | No live-router approval requested or granted. | Separate explicit approval and live safety design. | True | False | False |
| TINY_PAPER_NOT_APPROVED | V0_8_SIMPLE_CORE;FULL_SYSTEM | BLOCKING | OPEN | Verified component costs do not authorize capital routing. | Clear freshness and child-order proof, then seek explicit tiny-paper approval. | True | False | False |
| PRODUCTION_NOT_APPROVED | ALL | BLOCKING | OPEN | Research-only governance recertification. | Production safety design, live controls, reconciliation, and explicit approval. | True | False | False |

## Allowed Actions
- Dashboard shadow comparator: `True`
- Research comparison: `True`
- Tiny paper: `False`
- Production: `False`
- Live router: `False`
- HMM hard gate: `False`

## Why Costs Do Not Authorize Capital Routing
Verified component-level costs reduce one blocker, but they do not prove child-order execution costs, refresh stale inputs, clear HMM hard-gate status, resolve Low-Vol PIT sector evidence, or approve live routing. Component-level cost certification is research evidence, not capital-routing authority.

## Symbol-Level Cost Recertification Update
This dossier is superseded for the execution-cost blocker by `docs/strategy_dossiers/V0_8_EXECUTION_COST_BLOCKER_RECERTIFICATION.md`.

The blocker is no longer simply `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING`; it is now `CHILD_ORDER_COST_PROOF_PARTIALLY_REDUCED_SYMBOL_LEVEL_FOR_SOME_COMPONENTS`. Old Pool A has symbol-level proof from certified replay trades and Pool B has limited symbol-level proof from history, but V0.8 Simple Core and V0.8 Full/Low-Vol remain component-level derived rather than true symbol-level execution.

## HMM Snapshot Retrain Update
This dossier is superseded for HMM retrain-wrapper status by `docs/strategy_dossiers/V0_8_HMM_SNAPSHOT_RETRAIN_RECERTIFICATION.md`.

The HMM retrain wrapper now exists and emitted fresh snapshot posture, but the HMM label remains `SHADOW_ADVISOR_ONLY_STABILITY_WATCH`. HMM is still not a hard gate or soft scaler, and V0.8 remains shadow-only.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-15T03:22:48

<!-- V0_8_FINAL_SHADOW_GOVERNANCE_LOCK_START -->
## Final Shadow Governance Lock
- Final label: `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`
- Old Pool A status: `CERTIFIED_ARCHIVE_REFERENCE_ONLY`
- Old Pool A snapshot-native: `False`
- Dashboard shadow allowed: `True`
- Research comparison allowed: `True`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `MOVE_TO_NEXT_PROJECT_MODULE_OR_BUILD_HMM_RETRAIN_WRAPPER`

This dossier is superseded by `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md` for V0.8 governance. Stop chasing Old Pool A snapshot-native status unless a future explicit task provides a certified scaler/model contract and a side-effect-free simulator wrapper.
<!-- V0_8_FINAL_SHADOW_GOVERNANCE_LOCK_END -->
