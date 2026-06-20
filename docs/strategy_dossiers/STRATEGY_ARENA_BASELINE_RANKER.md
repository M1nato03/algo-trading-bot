# Strategy Arena Baseline Ranker

Research-only Strategy Arena ranking task. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Baseline ranker created: `True`
- Research ranking enabled: `True`
- Promotion ranking enabled: `False`
- Price Action 52W loaded: `True`
- Price Action 52W rank eligible: `True`
- Delayed-close Price Action loaded: `True`
- Delayed-close Price Action rank eligible: `True`
- Post-sizing Price Action loaded: `True`
- Post-sizing Price Action rank eligible: `True`
- Router C WATCH alternate registered: `True`
- Router B concentration blocked: `True`
- Oracle diagnostic registered: `True`
- Top ranked research candidate: `PRICE_ACTION_BREAKOUT_52W`
- Top ranked final label: `PRICE_ACTION_52W_POST_SIZING_SHADOW_ARENA_CHAMPION_WATCH`
- Sanity-watch candidate count: `1`
- Eligible research candidate count: `3`
- Blocked candidate count: `4`
- WATCH candidate count: `3`
- Needs adapter count: `1`
- Missing report count: `1`
- Exact next task: `BUILD_PRICE_ACTION_52W_ROUTER_C_TRUE_OOS_RECERTIFICATION`

## Top Research-Comparable Baselines
| arena_rank | strategy_id | primary_variant | primary_fill_scenario | primary_sizing_variant | final_label | net_return_fees_slippage_pct | cagr_pct | max_drawdown_pct | return_drawdown_score | caveat_aware_research_score | governance_status | promotion_eligible | caveat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | PRICE_ACTION_BREAKOUT_52W | VOL_TOP25_SKIP | NEXT_CLOSE_DELAYED | D_NIFTY_HALF_BELOW200 | PRICE_ACTION_52W_POST_SIZING_SHADOW_ARENA_CHAMPION_WATCH | 975.1628 | 44.627 | -30.4032 | 32.0743 | 28.8669 | RESEARCH_ONLY_SHADOW_CHAMPION_WATCH | False | OOS_WATCH; WALK_FORWARD_PASS; STRESS_PASS; CONCENTRATION_WATCH; DRAWDOWN_WATCH; WORSE_OF_OPEN_CLOSE_DRAWDOWN_WATCH; PIT_CORPORATE_ACTION_EVIDENCE_PENDING; LIVE_EXECUTION_PROOF_MISSING; POSITION_SIZING_GOVERNANCE_IMPROVED; NOT_PROMOTION_READY; NO_TINY_PAPER; NO_LIVE_ROUTING; SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD |
| 2 | V0_8_CORE_PLUS_LOWVOL_5 | V0_8_CORE_PLUS_LOWVOL_5 |  |  |  | 280.0632 | 29.0192 | -27.1707 | 10.3075 | 10.3075 | V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT | False | V0.8 shadow-only with Low-Vol PIT blocker caveat. |
| 3 | V0_8_SIMPLE_CORE | V0_8_SIMPLE_CORE |  |  |  | 271.719 | 28.4738 | -27.1612 | 10.0039 | 10.0039 | V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT | False | V0.8 shadow-only component-derived baseline. |

## Why Post-Sizing Price Action Replaced Raw Delayed Close
`PRICE_ACTION_BREAKOUT_52W / VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED / D_NIFTY_HALF_BELOW200` is loaded from the post-sizing recertification because `arena_rank_eligible=True`, `shadow_champion_candidate=True`, and `promotion_eligible=False`. Its net return after fees plus 10 bps slippage is `975.1628%`, CAGR is `44.627%`, and max drawdown is `-30.4032%`.

The sized candidate preserves about `97.10%` of the raw delayed-close return, modestly improves drawdown, and upgrades walk-forward and stress evidence to `PASS`. It remains WATCH-grade because OOS, concentration, drawdown, inherited worse-of-open/close fill risk, and PIT/corporate-action evidence are unresolved. The caveat-aware score retains a transparent 10% WATCH penalty and grants no promotion authority.

## Price Action Variant-Router Registrations
| arena_rank | strategy_id | tier | primary_variant | final_label | net_return_fees_slippage_pct | max_drawdown_pct | governance_status | ranking_eligible | promotion_eligible | reason_if_not_eligible |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|  | PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC | TIER_2_REFERENCE_ONLY | ORACLE_YEAR_REGIME_BEST | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE | 643.528 | nan | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE | False | False | Hindsight year/regime upper-bound diagnostic; not deployable. |
|  | PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | TIER_3_BLOCKED_GOVERNANCE | ROUTER_C_RISK_ON_OFF | PRICE_ACTION_52W_ROUTER_C_WATCH_ALTERNATE | 465.9902 | -17.9299 | PRICE_ACTION_52W_ROUTER_C_WATCH_ALTERNATE | False | False | WATCH alternate only; full-sample-selected annual stability is not true held-out OOS certification. |
|  | PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH | TIER_3_BLOCKED_GOVERNANCE | ROUTER_B_RISK_OFF_SWITCH | PRICE_ACTION_52W_ROUTER_B_BLOCKED_CONCENTRATION | 731.8198 | -22.0554 | PRICE_ACTION_52W_ROUTER_B_BLOCKED_CONCENTRATION | False | False | Blocked because positive-P&L concentration is 74.1285%. |

Router C is an unranked WATCH alternate pending true OOS recertification. Router B is blocked for concentration. The oracle is a hindsight-only reference diagnostic. The primary 975.1628% source-study headline and common-capital router returns use different capital conventions and are not directly comparable.

## Sanity-Watch Warning
| arena_rank | strategy_id | net_return_fees_slippage_pct | max_drawdown_pct | return_drawdown_score | sanity_watch_flag | caveat |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | PRICE_ACTION_BREAKOUT_52W | 975.1628 | -30.4032 | 32.0743 | SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD | OOS_WATCH; WALK_FORWARD_PASS; STRESS_PASS; CONCENTRATION_WATCH; DRAWDOWN_WATCH; WORSE_OF_OPEN_CLOSE_DRAWDOWN_WATCH; PIT_CORPORATE_ACTION_EVIDENCE_PENDING; LIVE_EXECUTION_PROOF_MISSING; POSITION_SIZING_GOVERNANCE_IMPROVED; NOT_PROMOTION_READY; NO_TINY_PAPER; NO_LIVE_ROUTING; SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD |

## Why Ranking Is Caveat-Aware
The ranker only assigns arena ranks inside `TIER_1_RESEARCH_BASELINE_COMPARABLE`. Governance-blocked modules, reference-only baselines, benchmark-only rows, and adapter-needed research labs are separated into tiers and cannot win over research-comparable baselines.

## Why No Candidate Is Promotion-Ready
Every row has `promotion_eligible=False`. V0.8 remains shadow-only, Old Pool A is a certified archive reference, Pool B remains WATCH/governance blocked, Low-Vol has PIT blockers, and older research labs need universal child-order adapters.

Price Action 52W records improvements `WALK_FORWARD_PASS`, `STRESS_PASS`, and `POSITION_SIZING_GOVERNANCE_IMPROVED`. It retains `OOS_WATCH`, `CONCENTRATION_WATCH`, `DRAWDOWN_WATCH`, `WORSE_OF_OPEN_CLOSE_DRAWDOWN_WATCH`, `PIT_CORPORATE_ACTION_EVIDENCE_PENDING`, `LIVE_EXECUTION_PROOF_MISSING`, `NOT_PROMOTION_READY`, `NO_TINY_PAPER`, and `NO_LIVE_ROUTING`.

## Blocked Candidates
| strategy_id | tier | governance_status | reason_if_not_eligible | caveat |
| --- | --- | --- | --- | --- |
| POOL_B_RESEARCH_OR_HISTORY | TIER_3_BLOCKED_GOVERNANCE | WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS | Governance-blocked or WATCH status. | Pool B remains WATCH and not ACTIVE. |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | TIER_3_BLOCKED_GOVERNANCE | PRICE_ACTION_52W_ROUTER_C_WATCH_ALTERNATE | WATCH alternate only; full-sample-selected annual stability is not true held-out OOS certification. | WATCH alternate only; full-sample-selected annual stability is not true held-out OOS certification. Promotion, tiny paper, production, and live routing remain disabled. |
| PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH | TIER_3_BLOCKED_GOVERNANCE | PRICE_ACTION_52W_ROUTER_B_BLOCKED_CONCENTRATION | Blocked because positive-P&L concentration is 74.1285%. | Blocked because positive-P&L concentration is 74.1285%. Promotion, tiny paper, production, and live routing remain disabled. |
| LOW_VOL_RESEARCH | TIER_3_BLOCKED_GOVERNANCE | LOW_VOL_PIT_SECTOR_BLOCKER | Governance-blocked or WATCH status. | Ranking disabled globally; candidate also needs adapter/governance clearance. |

## Candidates Needing Adapters Or Reports
| strategy_id | tier | cost_proof_level | reason_if_not_eligible | caveat |
| --- | --- | --- | --- | --- |
| SUPER_TREND_RESEARCH | TIER_4_NEEDS_ADAPTER | NEEDS_LEDGER_ADAPTER | Needs universal child-order ledger adapter. | Ranking disabled globally; candidate also needs adapter/governance clearance. |
| MEAN_REVERSION_RESEARCH | TIER_5_MISSING_REPORTS | NO_COST_LEDGER | Missing reports or confirmed source evidence. | Ranking disabled globally; candidate also needs adapter/governance clearance. |

## Caveat Ledger
| caveat_id | affected_candidates | severity | description | ranking_effect |
| --- | --- | --- | --- | --- |
| OOS_WATCH | PRICE_ACTION_BREAKOUT_52W | WATCH | Recent OOS windows remain weak despite strong full-sample performance. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| WALK_FORWARD_PASS | PRICE_ACTION_BREAKOUT_52W | PASS_EVIDENCE | Post-sizing fixed-rule walk-forward status improved to PASS. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| STRESS_PASS | PRICE_ACTION_BREAKOUT_52W | PASS_EVIDENCE | Post-sizing stress status improved to PASS. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| CONCENTRATION_WATCH | PRICE_ACTION_BREAKOUT_52W | WATCH | Top-five positive-P&L concentration remains approximately 57.01%. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| DRAWDOWN_WATCH | PRICE_ACTION_BREAKOUT_52W | WATCH | Post-sizing max drawdown remains approximately -30.40%. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| WORSE_OF_OPEN_CLOSE_DRAWDOWN_WATCH | PRICE_ACTION_BREAKOUT_52W | WATCH | Inherited worse-of-open/close drawdown reaches approximately -38.62%; not rerun under sizing. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| PIT_CORPORATE_ACTION_EVIDENCE_PENDING | PRICE_ACTION_BREAKOUT_52W | WATCH | PIT and corporate-action evidence remains below promotion grade. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| LIVE_EXECUTION_PROOF_MISSING | PRICE_ACTION_BREAKOUT_52W | BLOCKING_GOVERNANCE | Research child-order proof is not live execution proof. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| POSITION_SIZING_GOVERNANCE_IMPROVED | PRICE_ACTION_BREAKOUT_52W | PASS_EVIDENCE | NIFTY SMA200 half-size preserves about 97.10% of return and improves WF/stress posture. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| NOT_PROMOTION_READY | PRICE_ACTION_BREAKOUT_52W | BLOCKING_GOVERNANCE | Validated as a research shadow candidate only. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| NO_TINY_PAPER | PRICE_ACTION_BREAKOUT_52W | BLOCKING_GOVERNANCE | Tiny-paper permission is explicitly false. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| NO_LIVE_ROUTING | PRICE_ACTION_BREAKOUT_52W | BLOCKING_GOVERNANCE | Live-router permission is explicitly false. | Research ranking allowed with WATCH penalty; promotion, tiny paper, production, and live routing remain disabled. |
| PRICE_ACTION_ROUTER_C_TRUE_OOS_PENDING | PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF | WATCH | Router C is common-capital-safe but role selection used full-sample evidence; annual windows are stability proxies. | Registered as an unranked Tier 3 WATCH alternate; true OOS recertification required. |
| PRICE_ACTION_ROUTER_B_CONCENTRATION_BLOCK | PRICE_ACTION_BREAKOUT_52W_ROUTER_B_RISK_OFF_SWITCH | BLOCKING | Router B positive-P&L concentration is 74.1285%. | Unranked Tier 3 concentration-blocked candidate. |
| PRICE_ACTION_ORACLE_NON_DEPLOYABLE | PRICE_ACTION_BREAKOUT_52W_ORACLE_DIAGNOSTIC | REFERENCE_ONLY | Oracle selects the best year/regime variant after outcomes are known. | Tier 2 diagnostic/reference only; never rank or deploy. |
| PRICE_ACTION_52W_SNAPSHOT_REBUILT_FIXED_RULES | PRICE_ACTION_BREAKOUT_52W | RESEARCH_RANKING_CAVEAT | Price Action 52W was rebuilt from validated snapshot OHLCV because the prior ledger lacked entry/exit prices. | Allowed as research-comparable after leakage PASS and child-order cost application; promotion disabled. |
| SANITY_WATCH_HIGH_RETURN_REQUIRES_OOS_AND_WALK_FORWARD | PRICE_ACTION_BREAKOUT_52W | SANITY_WATCH | Large 2020+ net return and deep drawdown require independent OOS/walk-forward validation before any promotion discussion. | Can rank as research candidate but cannot be promoted or treated as production-ready. |
| V0_8_COMPONENT_LEVEL_DERIVED_ORDERS | V0_8_SIMPLE_CORE;V0_8_CORE_PLUS_LOWVOL_5 | RANKING_CAVEAT | V0.8 rows are component-level derived proxy orders, not true symbol execution. | Allowed only as research-comparable baseline tier; promotion disabled. |
| OLD_POOL_A_CERTIFIED_ARCHIVE_REFERENCE | OLD_POOL_A_CERTIFIED_REFERENCE;OLD_POOL_A_CERTIFIED_FULL_SPAN_ARCHIVE | REFERENCE_ONLY | Old Pool A is a certified archive reference, not execution authority. | Reference tier only; not a winner or promotion candidate. |
| POOL_B_LIMITED_HISTORY_GOVERNANCE_BLOCKER | POOL_B_RESEARCH_OR_HISTORY | GOVERNANCE_BLOCKED | Pool B has limited symbol-level history proof but remains WATCH/governance blocked. | Tier 3 blocked governance; not ranked over clean baselines. |
| LOW_VOL_PIT_BLOCKER | LOW_VOL_RESEARCH;V0_8_CORE_PLUS_LOWVOL_5 | BLOCKING | Low-Vol PIT sector membership blocker remains. | Low-Vol standalone is blocked; V0.8 Low-Vol composite remains caveated. |
| PRICE_ACTION_SUPERTREND_NEED_ADAPTER | SUPER_TREND_RESEARCH | NEEDS_ADAPTER | Supertrend still needs a universal child-order ledger adapter before fair arena ranking. | Tier 4 adapter-needed. |
| MEAN_REVERSION_MISSING_REPORTS | MEAN_REVERSION_RESEARCH | MISSING_REPORTS | No confirmed mean-reversion report/script evidence found in the current arena interface. | Tier 5 missing reports. |

## Recommended Next Task
`BUILD_PRICE_ACTION_52W_ROUTER_C_TRUE_OOS_RECERTIFICATION`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-19T22:40:26
