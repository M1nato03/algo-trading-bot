# Strategy Arena Baseline Ranker

Research-only Strategy Arena ranking task. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Baseline ranker created: `True`
- Research ranking enabled: `True`
- Promotion ranking enabled: `False`
- Eligible research candidate count: `2`
- Blocked candidate count: `2`
- Needs adapter count: `2`
- Missing report count: `1`
- Exact next task: `BUILD_STRATEGY_ADAPTER_PRICE_ACTION`

## Top Research-Comparable Baselines
| arena_rank | strategy_id | net_return_fees_slippage_pct | cagr_pct | max_drawdown_pct | return_drawdown_score | cost_proof_level | promotion_eligible | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | V0_8_CORE_PLUS_LOWVOL_5 | 280.0632 | 29.0192 | -27.1707 | 10.3075 | COMPONENT_LEVEL_DERIVED | False | V0.8 shadow-only with Low-Vol PIT blocker caveat. |
| 2 | V0_8_SIMPLE_CORE | 271.719 | 28.4738 | -27.1612 | 10.0039 | COMPONENT_LEVEL_DERIVED | False | V0.8 shadow-only component-derived baseline. |

## Why Ranking Is Caveat-Aware
The ranker only assigns arena ranks inside `TIER_1_RESEARCH_BASELINE_COMPARABLE`. Governance-blocked modules, reference-only baselines, benchmark-only rows, and adapter-needed research labs are separated into tiers and cannot win over research-comparable baselines.

## Why No Candidate Is Promotion-Ready
Every row has `promotion_eligible=False`. V0.8 remains shadow-only, Old Pool A is a certified archive reference, Pool B remains WATCH/governance blocked, Low-Vol has PIT blockers, and older research labs need universal child-order adapters.

## Blocked Candidates
| strategy_id | tier | governance_status | reason_if_not_eligible | caveat |
| --- | --- | --- | --- | --- |
| POOL_B_RESEARCH_OR_HISTORY | TIER_3_BLOCKED_GOVERNANCE | WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS | Governance-blocked or WATCH status. | Pool B remains WATCH and not ACTIVE. |
| LOW_VOL_RESEARCH | TIER_3_BLOCKED_GOVERNANCE | LOW_VOL_PIT_SECTOR_BLOCKER | Governance-blocked or WATCH status. | Ranking disabled globally; candidate also needs adapter/governance clearance. |

## Candidates Needing Adapters Or Reports
| strategy_id | tier | cost_proof_level | reason_if_not_eligible | caveat |
| --- | --- | --- | --- | --- |
| PRICE_ACTION_BREAKOUT_52W | TIER_4_NEEDS_ADAPTER | NEEDS_LEDGER_ADAPTER | Needs universal child-order ledger adapter. | Ranking disabled globally; candidate also needs adapter/governance clearance. |
| SUPER_TREND_RESEARCH | TIER_4_NEEDS_ADAPTER | NEEDS_LEDGER_ADAPTER | Needs universal child-order ledger adapter. | Ranking disabled globally; candidate also needs adapter/governance clearance. |
| MEAN_REVERSION_RESEARCH | TIER_5_MISSING_REPORTS | NO_COST_LEDGER | Missing reports or confirmed source evidence. | Ranking disabled globally; candidate also needs adapter/governance clearance. |

## Caveat Ledger
| caveat_id | affected_candidates | severity | description | ranking_effect |
| --- | --- | --- | --- | --- |
| V0_8_COMPONENT_LEVEL_DERIVED_ORDERS | V0_8_SIMPLE_CORE;V0_8_CORE_PLUS_LOWVOL_5 | RANKING_CAVEAT | V0.8 rows are component-level derived proxy orders, not true symbol execution. | Allowed only as research-comparable baseline tier; promotion disabled. |
| OLD_POOL_A_CERTIFIED_ARCHIVE_REFERENCE | OLD_POOL_A_CERTIFIED_REFERENCE;OLD_POOL_A_CERTIFIED_FULL_SPAN_ARCHIVE | REFERENCE_ONLY | Old Pool A is a certified archive reference, not execution authority. | Reference tier only; not a winner or promotion candidate. |
| POOL_B_LIMITED_HISTORY_GOVERNANCE_BLOCKER | POOL_B_RESEARCH_OR_HISTORY | GOVERNANCE_BLOCKED | Pool B has limited symbol-level history proof but remains WATCH/governance blocked. | Tier 3 blocked governance; not ranked over clean baselines. |
| LOW_VOL_PIT_BLOCKER | LOW_VOL_RESEARCH;V0_8_CORE_PLUS_LOWVOL_5 | BLOCKING | Low-Vol PIT sector membership blocker remains. | Low-Vol standalone is blocked; V0.8 Low-Vol composite remains caveated. |
| PRICE_ACTION_SUPERTREND_NEED_ADAPTER | PRICE_ACTION_BREAKOUT_52W;SUPER_TREND_RESEARCH | NEEDS_ADAPTER | Older research labs need universal child-order ledger adapters before fair arena ranking. | Tier 4 adapter-needed. |
| MEAN_REVERSION_MISSING_REPORTS | MEAN_REVERSION_RESEARCH | MISSING_REPORTS | No confirmed mean-reversion report/script evidence found in the current arena interface. | Tier 5 missing reports. |

## Recommended Next Adapter
`BUILD_STRATEGY_ADAPTER_PRICE_ACTION`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-17T03:30:44

## Price Action Breakout 52W Adapter Update
- Adapter status: `READY_FOR_ARENA_BASELINE_RANKING`
- Source mode: `SNAPSHOT_REBUILT_FIXED_RULES`
- Promotion eligible: `False`
- Next task: `RERUN_ARENA_BASELINE_RANKER_WITH_PRICE_ACTION`
