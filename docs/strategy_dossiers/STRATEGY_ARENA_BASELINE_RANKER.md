# Strategy Arena Baseline Ranker

Research-only Strategy Arena ranking task. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Baseline ranker created: `True`
- Research ranking enabled: `True`
- Promotion ranking enabled: `False`
- Price Action 52W loaded: `True`
- Price Action 52W rank eligible: `True`
- Top ranked research candidate: `PRICE_ACTION_BREAKOUT_52W`
- Sanity-watch candidate count: `1`
- Eligible research candidate count: `3`
- Blocked candidate count: `2`
- Needs adapter count: `1`
- Missing report count: `1`
- Exact next task: `BUILD_PRICE_ACTION_52W_OOS_WALK_FORWARD_VALIDATION`

## Top Research-Comparable Baselines
| arena_rank | strategy_id | net_return_fees_slippage_pct | cagr_pct | max_drawdown_pct | return_drawdown_score | cost_proof_level | promotion_eligible | sanity_watch_flag | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | PRICE_ACTION_BREAKOUT_52W | 988.1367 | 44.9425 | -37.9308 | 26.051 | SYMBOL_LEVEL_PROOF_AVAILABLE | False | SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD | Price Action 52W rebuilt from snapshot fixed rules; prior ledger lacked entry/exit prices; SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD; promotion disabled. |
| 2 | V0_8_CORE_PLUS_LOWVOL_5 | 280.0632 | 29.0192 | -27.1707 | 10.3075 | COMPONENT_LEVEL_DERIVED | False |  | V0.8 shadow-only with Low-Vol PIT blocker caveat. |
| 3 | V0_8_SIMPLE_CORE | 271.719 | 28.4738 | -27.1612 | 10.0039 | COMPONENT_LEVEL_DERIVED | False |  | V0.8 shadow-only component-derived baseline. |

## Sanity-Watch Warning
| arena_rank | strategy_id | net_return_fees_slippage_pct | max_drawdown_pct | return_drawdown_score | sanity_watch_flag | caveat |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | PRICE_ACTION_BREAKOUT_52W | 988.1367 | -37.9308 | 26.051 | SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD | Price Action 52W rebuilt from snapshot fixed rules; prior ledger lacked entry/exit prices; SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD; promotion disabled. |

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
| SUPER_TREND_RESEARCH | TIER_4_NEEDS_ADAPTER | NEEDS_LEDGER_ADAPTER | Needs universal child-order ledger adapter. | Ranking disabled globally; candidate also needs adapter/governance clearance. |
| MEAN_REVERSION_RESEARCH | TIER_5_MISSING_REPORTS | NO_COST_LEDGER | Missing reports or confirmed source evidence. | Ranking disabled globally; candidate also needs adapter/governance clearance. |

## Caveat Ledger
| caveat_id | affected_candidates | severity | description | ranking_effect |
| --- | --- | --- | --- | --- |
| PRICE_ACTION_52W_SNAPSHOT_REBUILT_FIXED_RULES | PRICE_ACTION_BREAKOUT_52W | RESEARCH_RANKING_CAVEAT | Price Action 52W was rebuilt from validated snapshot OHLCV because the prior ledger lacked entry/exit prices. | Allowed as research-comparable after leakage PASS and child-order cost application; promotion disabled. |
| SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD | PRICE_ACTION_BREAKOUT_52W | SANITY_WATCH | Large 2020+ net return and deep drawdown require independent OOS/walk-forward validation before any promotion discussion. | Can rank as research candidate but cannot be promoted or treated as production-ready. |
| V0_8_COMPONENT_LEVEL_DERIVED_ORDERS | V0_8_SIMPLE_CORE;V0_8_CORE_PLUS_LOWVOL_5 | RANKING_CAVEAT | V0.8 rows are component-level derived proxy orders, not true symbol execution. | Allowed only as research-comparable baseline tier; promotion disabled. |
| OLD_POOL_A_CERTIFIED_ARCHIVE_REFERENCE | OLD_POOL_A_CERTIFIED_REFERENCE;OLD_POOL_A_CERTIFIED_FULL_SPAN_ARCHIVE | REFERENCE_ONLY | Old Pool A is a certified archive reference, not execution authority. | Reference tier only; not a winner or promotion candidate. |
| POOL_B_LIMITED_HISTORY_GOVERNANCE_BLOCKER | POOL_B_RESEARCH_OR_HISTORY | GOVERNANCE_BLOCKED | Pool B has limited symbol-level history proof but remains WATCH/governance blocked. | Tier 3 blocked governance; not ranked over clean baselines. |
| LOW_VOL_PIT_BLOCKER | LOW_VOL_RESEARCH;V0_8_CORE_PLUS_LOWVOL_5 | BLOCKING | Low-Vol PIT sector membership blocker remains. | Low-Vol standalone is blocked; V0.8 Low-Vol composite remains caveated. |
| PRICE_ACTION_SUPERTREND_NEED_ADAPTER | SUPER_TREND_RESEARCH | NEEDS_ADAPTER | Supertrend still needs a universal child-order ledger adapter before fair arena ranking. | Tier 4 adapter-needed. |
| MEAN_REVERSION_MISSING_REPORTS | MEAN_REVERSION_RESEARCH | MISSING_REPORTS | No confirmed mean-reversion report/script evidence found in the current arena interface. | Tier 5 missing reports. |

## Recommended Next Task
`BUILD_PRICE_ACTION_52W_OOS_WALK_FORWARD_VALIDATION`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-17T20:44:06

## Price Action 52W OOS / Walk-Forward Validation Update
- Final validation label: `PRICE_ACTION_52W_OOS_WATCH_SHADOW_RESEARCH`
- OOS status: `PASS`
- Walk-forward status: `PASS`
- Arena rank eligible after validation: `True`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_ROBUSTNESS_STRESS_TESTS`

## Price Action 52W Robustness Stress Update
- Final stress label: `PRICE_ACTION_52W_STRESS_BLOCKED`
- Arena rank eligible after stress: `False`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT`

## Price Action 52W Risk Overlay Update
- Final overlay label: `PRICE_ACTION_52W_VALIDATION_FIRST_FRONTIER_SHADOW_CANDIDATE`
- Previous conservative selected candidate: `COMBO_ATR3_PARTIAL25`
- Selected frontier candidate variant: `VOL_TOP25_SKIP`
- Selected frontier return/DD: `976.632%` / `-31.7092%`
- Selected frontier OOS/WF status: `PASS`
- Arena rank eligible: `True`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE`

## Price Action 52W Fill Realism Update
- Fill realism label: `PRICE_ACTION_52W_FILL_REALISM_BLOCKED`
- Fill realism status: `BLOCK`
- Selected candidate: `VOL_TOP25_SKIP`
- Next-open return/DD: `969.6843%` / `-32.219%`
- Promotion eligible: `False`
- Next task: `BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE`

## Price Action 52W Fill Missing Forensics Update
- Missing fill count: `52`
- Dominant reason: `END_OF_SAMPLE_BOUNDARY`
- Repaired comparable count: `92`
- Fill realism blocker status: `BLOCKER_REQUIRES_DATA_VENDOR_UPGRADE`
- Next task: `BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE`

## Price Action 52W Data Vendor OHLC Upgrade
- Data upgrade label: `PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_PASS`
- External fetch available: `True`
- Required/successful symbols: `52` / `52`
- Delayed-close missing before/after: `52` / `0`
- Arena rank eligible after data upgrade: `True`
- Promotion eligible: `False`
- Next task: `RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS`

## Price Action 52W Arena Status Recertification
- Final label: `PRICE_ACTION_52W_SHADOW_ARENA_CHAMPION_CANDIDATE_FILL_REALISM_WATCH`
- Arena rank eligible: `True`
- Shadow champion candidate: `True`
- Promotion eligible: `False`
- Main shadow-only reason: `Research-only candidate: worse-of open/close drawdown WATCH, PIT/corporate-action/live execution proof not promotion-grade.`
- Next task: `UPDATE_ARENA_RANKER_WITH_RECERTIFIED_PRICE_ACTION`

## Price Action 52W Delayed-Close Validation
- Final label: `PRICE_ACTION_52W_DELAYED_CLOSE_WATCH_CANDIDATE`
- Main delayed-close candidate allowed: `True`
- Full-sample net/DD: `1004.338%` / `-30.6668%`
- OOS/WF: `WATCH` / `WATCH`
- Concentration/stress: `WATCH` / `WATCH`
- Promotion eligible: `False`
- Next task: `UPDATE_ARENA_RANKER_WITH_DELAYED_CLOSE_PRICE_ACTION`
