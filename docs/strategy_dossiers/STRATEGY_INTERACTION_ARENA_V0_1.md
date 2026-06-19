# Strategy Interaction Arena v0.1

Research-only interaction and regime-routing study. No live trading, broker call, order placement, production-state mutation, archive overwrite, or root `data_cache` overwrite occurred.

## Executive Verdict
- Final label: `STRATEGY_INTERACTION_ARENA_V0_1_WATCH`
- Top individual: `SUPERTREND_ST_7_3`
- Top pair: `PAIR_ST50_OLD50`
- Best PA/Supertrend interaction: `PAIR_PA50_ST50`
- Best Supertrend role: `ROLE_PA_ST_VETO_FILTER`
- Top causal router: `ROUTER_RISK_ON_OFF`
- Top overall research candidate: `SUPERTREND_ST_7_3` at score `65.2672`

## What Was Tested
Individual strategy evidence, capital-safe static blends, causal Supertrend confirmation/veto/exit/sizing roles, prior-close NIFTY regime routers, prior-equity drawdown response, and a quarantined yearly oracle upper bound.

## Strategy Profile Cards
| strategy_id | source | best_known_return | best_known_drawdown | interaction_return | interaction_drawdown | interaction_trade_count | OOS_status | WF_status | stress_status | concentration_status | fill_realism_status | capital_exposure_caveat | main_strength | main_weakness | suitable_roles | blocked_roles | final_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PRICE_ACTION_52W_POST_SIZING | reports/strategy_arena/price_action_breakout_52w_post_sizing_recertification/price_action_52w_post_sizing_candidate_status.csv | 975.1628 | -30.4032 | 192.5679 | -30.0743 | 45.0 | WATCH | PASS | PASS | WATCH | WATCH | INR 10L shared-capital gate retained 45 of 144 source trades; deterministic symbol tie-break needs sensitivity testing. | High-return breakout alpha. | OOS, concentration and drawdown WATCH. | CORE_ALPHA/ENTRY_SIGNAL | REGIME_ROUTER/EXIT_OVERLAY | PRICE_ACTION_52W_POST_SIZING_SHADOW_ARENA_CHAMPION_WATCH |
| SUPERTREND_ST_7_3_UNLEVERED | reports/strategy_arena/supertrend_adapter_v2/supertrend_v2_trade_ledger.csv | 187.8077 | -13.0974 | 187.8077 | -13.0974 | 676.0 | WATCH | WATCH | PASS | PASS | PASS | INR 10L/20-position adapter ledger; daily MTM. | Low drawdown and causal trend state. | Lower return and capacity sensitivity. | EXIT_OVERLAY/VETO_FILTER/CONFIRMATION_FILTER/SIZING_OR_REGIME_HELPER/STANDALONE_ALPHA | CORE_ALPHA_DOMINANT | SUPERTREND_V2_STANDALONE_SHADOW_CANDIDATE |
| SUPERTREND_ST_14_3_CAPACITY | reports/strategy_arena/supertrend_v2_capacity_frontier/supertrend_capacity_champion_candidates.csv | 163.5789 | -9.2015 |  |  |  | PASS | PASS | PASS | PASS | PASS | INR 20L/40-position unlevered; no published trade ledger for interaction replay. | Best deployable capacity-adjusted efficiency. | Summary-only interaction evidence. | STANDALONE_ALPHA/REGIME_HELPER | TRADE_LEVEL_ROLE_PERMUTATION | SUPERTREND_V2_CAPACITY_FRONTIER_UNLEVERED_SHADOW_CANDIDATE |
| OLD_POOL_A_CERTIFIED_REFERENCE | reports/pool_a_champion_adapter/old_pool_a_champion_replay_summary.csv | 251.4024 | -25.6246 |  |  |  | CERTIFIED_ARCHIVE | CERTIFIED_ARCHIVE | REFERENCE_ONLY | WATCH | ARCHIVED_EXACT_REPLAY | Certified archive reference with archived friction; not execution authority. | Higher common-period return and exact archived replay. | PIT blocker and deeper drawdown. | REFERENCE_ALPHA/CAPITAL_ALLOCATOR | LIVE_ROUTER | ACCEPT_AS_SHADOW_BASELINE_ONLY |
| V0_8_SIMPLE_CORE | reports/full_system_replay_snapshot_components/v0_8_component_snapshot_metrics.csv | 346.9321 | -23.0639 |  |  |  | REFERENCE | REFERENCE | WATCH | WATCH | COMPONENT_DERIVED | PARTIAL_SNAPSHOT_REBUILT_WITH_CERTIFIED_REFERENCE | Diversified core reference. | Partially reconstructed component curve. | REFERENCE_ALPHA/CAPITAL_ALLOCATOR | TRADE_LEVEL_ROLE_PERMUTATION | V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT |

## Top Scorecard
| candidate_id | candidate_type | period_start | period_end | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | average_exposure_pct | max_exposure_pct | max_concurrent_positions | win_rate | worst_trade_return | turnover | cost_drag_pct | return_drawdown_score | concentration_pct | complexity_score | leakage_status | exposure_audit_status | promotion_eligible | caveat | OOS_status | walkforward_status | stress_status | fill_realism_status | return_score | drawdown_score | OOS_score | WF_score | stress_score | concentration_score | cost_score | fill_realism_score | complexity_penalty | governance_score | final_interaction_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SUPERTREND_ST_7_3 | INDIVIDUAL | 2020-01-01 | 2026-06-11 | 187.8077 | 17.8325 | -13.0974 | 676 | 1352 | 84.7615 | 100.0001 | 20.0 | 43.4911 | -27.8634 | 69627056.14 | 14.9889 | 14.3393 | 32.2316 | 1 | PASS | PASS | False |  | PASS | PASS | PASS | PASS | 18.78077 | 67.2565 | 90 | 90 | 90 | 67.7684 | 70.0222 | 90 | 3.0 | 80 | 65.2672 |
| SUPERTREND_ST_14_3_CAPACITY | INDIVIDUAL_SUMMARY | 2020-01-01 | 2026-06-12 | 163.5789 | 16.2276 | -9.2015 | 1133 | 2266 | 75.2556 | 100.0 | 40.0 | 43.8658 | -31.3996 | 116834713.07 | 13.1567 | 17.7775 |  | 1 | PASS | PASS | False | Summary-only capacity champion; excluded from trade-level role permutations. | PASS | PASS | PASS | PASS | 16.35789 | 76.99625 | 90 | 90 | 90 | 50.0 | 73.6866 | 90 | 3.0 | 80 | 65.0053 |
| PAIR_ST50_OLD50 | PAIR | 2020-01-01 | 2026-04-30 | 224.9091 | 20.4712 | -16.3336 | 0 | 0 | 92.6851 | 100.0 |  |  |  | 0.0 | 0.0 | 13.7697 |  | 3 | PASS | PASS | False | Daily-rebalanced shared-capital blend; source costs included, inter-sleeve rebalancing costs not separately modeled. | PASS | PASS | PASS | WATCH | 22.49091 | 59.166 | 90 | 90 | 90 | 50.0 | 100.0 | 60 | 9.0 | 80 | 57.3731 |
| PRICE_ACTION_52W_POST_SIZING | INDIVIDUAL | 2020-01-07 | 2026-06-12 | 192.5679 | 18.1749 | -30.0743 | 45 | 90 | 89.0487 | 100.0 | 22.0 | 48.8889 | -27.6923 | 6182526.06 | 1.3605 | 6.4031 | 60.7737 | 1 | PASS | PASS | False |  | PASS | PASS | PASS | WATCH | 19.256790000000002 | 24.81425 | 90 | 90 | 90 | 39.2263 | 97.279 | 60 | 3.0 | 80 | 56.5755 |
| PAIR_PA50_ST50 | PAIR | 2020-01-07 | 2026-06-11 | 190.4369 | 18.0489 | -18.1618 | 0 | 0 | 86.987 | 100.0 |  |  |  | 0.0 | 0.0 | 10.4856 |  | 3 | PASS | PASS | False | Daily-rebalanced shared-capital blend; source costs included, inter-sleeve rebalancing costs not separately modeled. | PASS | PASS | PASS | WATCH | 19.04369 | 54.5955 | 90 | 90 | 90 | 50.0 | 100.0 | 60 | 9.0 | 80 | 55.9981 |
| OLD_POOL_A_CERTIFIED_REFERENCE | INDIVIDUAL_REFERENCE | 2017-01-02 | 2026-04-30 | 251.4024 | 14.4321 | -25.6246 | 0 | 0 |  |  |  |  |  | 0.0 | 0.0 | 9.811 |  | 1 | PASS | PASS | False | Certified archive reference; archived friction. | CERTIFIED_ARCHIVE | CERTIFIED_ARCHIVE | REFERENCE | PASS | 25.14024 | 35.938500000000005 | 70 | 70 | 55 | 50.0 | 100.0 | 90 | 3.0 | 80 | 53.6188 |
| V0_8_SIMPLE_CORE | INDIVIDUAL_REFERENCE | 2021-02-01 | 2026-04-30 | 346.9321 | 33.0718 | -23.0639 | 0 | 0 |  |  |  |  |  | 0.0 | 0.0 | 15.0422 |  | 1 | PASS | PASS | False | Partially reconstructed component curve. | REFERENCE | REFERENCE | WATCH | WATCH | 34.69321 | 42.34025 | 55 | 55 | 60 | 50.0 | 100.0 | 60 | 3.0 | 80 | 51.8897 |
| PAIR_PA70_ST30 | PAIR | 2020-01-07 | 2026-06-11 | 189.6306 | 17.9979 | -22.7368 | 0 | 0 | 87.8081 | 100.0 |  |  |  | 0.0 | 0.0 | 8.3403 |  | 3 | PASS | PASS | False | Daily-rebalanced shared-capital blend; source costs included, inter-sleeve rebalancing costs not separately modeled. | PASS | PASS | WATCH | WATCH | 18.96306 | 43.158 | 90 | 90 | 60 | 50.0 | 100.0 | 60 | 9.0 | 80 | 51.2663 |
| PAIR_PA70_OLD30 | PAIR | 2020-01-07 | 2026-04-30 | 206.2217 | 19.4035 | -24.3906 | 0 | 0 | 92.2532 | 100.0 |  |  |  | 0.0 | 0.0 | 8.455 |  | 3 | PASS | PASS | False | Daily-rebalanced shared-capital blend; source costs included, inter-sleeve rebalancing costs not separately modeled. | PASS | PASS | WATCH | WATCH | 20.62217 | 39.0235 | 90 | 90 | 60 | 50.0 | 100.0 | 60 | 9.0 | 80 | 50.978 |
| PAIR_PA80_ST20 | PAIR | 2020-01-07 | 2026-06-11 | 188.5824 | 17.9313 | -25.2475 | 0 | 0 | 88.2187 | 100.0 |  |  |  | 0.0 | 0.0 | 7.4693 |  | 3 | PASS | PASS | False | Daily-rebalanced shared-capital blend; source costs included, inter-sleeve rebalancing costs not separately modeled. | PASS | PASS | WATCH | WATCH | 18.858240000000002 | 36.88125 | 90 | 90 | 60 | 50.0 | 100.0 | 60 | 9.0 | 80 | 50.3038 |
| TRIPLE_PA60_ST20_OLD20 | TRIPLE | 2020-01-07 | 2026-04-30 | 202.0643 | 19.1452 | -21.5463 | 0 | 0 | 90.4655 | 100.0 |  |  |  | 0.0 | 0.0 | 9.3781 |  | 4 | PASS | PASS | False | Daily-rebalanced shared-capital blend; source costs included, inter-sleeve rebalancing costs not separately modeled. | WATCH | WATCH | WATCH | WATCH | 20.20643 | 46.13425 | 60 | 60 | 60 | 50.0 | 100.0 | 60 | 12.0 | 80 | 41.7614 |
| ROLE_PA_ST_VETO_FILTER | ROLE_PERMUTATION | 2020-01-07 | 2026-06-12 | 192.5679 | 18.1749 | -30.0743 | 45 | 90 | 89.0487 | 100.0 | 22.0 | 48.8889 | -27.6923 | 6182526.06 | 1.3605 | 6.4031 | 60.7737 | 3 | PASS | PASS | False | Causal Supertrend state applied to fixed Price Action entries. | WATCH | WATCH | WATCH | WATCH | 19.256790000000002 | 24.81425 | 60 | 60 | 60 | 39.2263 | 97.279 | 60 | 9.0 | 80 | 40.3755 |
| ROLE_PA_ST_SIZING_HELPER | ROLE_PERMUTATION | 2020-01-07 | 2026-06-12 | 192.5679 | 18.1749 | -30.0743 | 45 | 90 | 89.0487 | 100.0 | 22.0 | 48.8889 | -27.6923 | 6182526.06 | 1.3605 | 6.4031 | 60.7737 | 3 | PASS | PASS | False | Causal Supertrend state applied to fixed Price Action entries. | WATCH | WATCH | WATCH | WATCH | 19.256790000000002 | 24.81425 | 60 | 60 | 60 | 39.2263 | 97.279 | 60 | 9.0 | 80 | 40.3755 |
| ROUTER_RISK_ON_OFF | CAUSAL_ROUTER | 2020-01-07 | 2026-06-11 | 163.2662 | 16.2582 | -16.0443 | 0 | 0 | 72.9671 | 100.0 |  |  |  | 0.0 | 0.0 | 10.1759 |  | 5 | PASS | PASS | False | Prior-close regime and prior-equity drawdown only. | WATCH | WATCH | WATCH | WATCH | 16.32662 | 59.889250000000004 | 60 | 60 | 60 | 50.0 | 100.0 | 60 | 15.0 | 80 | 40.0487 |
| ROUTER_WEAKNESS_SOLVER | CAUSAL_ROUTER | 2020-01-07 | 2026-06-11 | 166.7693 | 16.4976 | -16.6193 | 0 | 0 | 73.2618 | 100.0 |  |  |  | 0.0 | 0.0 | 10.0347 |  | 5 | PASS | PASS | False | Prior-close regime and prior-equity drawdown only. | WATCH | WATCH | WATCH | WATCH | 16.67693 | 58.451750000000004 | 60 | 60 | 60 | 50.0 | 100.0 | 60 | 15.0 | 80 | 39.9031 |
| ROLE_PA_ST_CONFIRMATION_FILTER | ROLE_PERMUTATION | 2020-01-07 | 2026-06-12 | 161.0905 | 16.1008 | -30.929 | 42 | 84 | 80.2657 | 90.0 | 20.0 | 47.619 | -27.6923 | 5567356.32 | 1.2283 | 5.2084 | 69.4693 | 3 | PASS | PASS | False | Causal Supertrend state applied to fixed Price Action entries. | WATCH | WATCH | WATCH | WATCH | 16.10905 | 22.67750000000001 | 60 | 60 | 60 | 30.530699999999996 | 97.5434 | 60 | 9.0 | 80 | 38.7431 |
| ROLE_PA_ST_EXIT_OVERLAY | ROLE_PERMUTATION | 2020-01-07 | 2025-05-02 | 35.2756 | 5.8473 | -5.167 | 45 | 90 | 7.2262 | 60.0 | 12.0 | 60.0 | -16.8729 | 4613015.8 | 1.0408 | 6.8271 | 76.1617 | 3 | PASS | PASS | False | Causal Supertrend state applied to fixed Price Action entries. | BLOCK | BLOCK | PASS | WATCH | 3.52756 | 87.0825 | 0 | 0 | 90 | 23.838300000000004 | 97.9184 | 60 | 9.0 | 80 | 33.9709 |

## Best Causal Routers
| candidate_id | candidate_type | period_start | period_end | net_return_fees_slippage_pct | CAGR | max_drawdown_pct | trade_count | order_count | average_exposure_pct | max_exposure_pct | max_concurrent_positions | win_rate | worst_trade_return | turnover | cost_drag_pct | return_drawdown_score | concentration_pct | complexity_score | leakage_status | exposure_audit_status | promotion_eligible | caveat | OOS_status | walkforward_status | stress_status | fill_realism_status | return_score | drawdown_score | OOS_score | WF_score | stress_score | concentration_score | cost_score | fill_realism_score | complexity_penalty | governance_score | final_interaction_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ROUTER_RISK_ON_OFF | CAUSAL_ROUTER | 2020-01-07 | 2026-06-11 | 163.2662 | 16.2582 | -16.0443 | 0 | 0 | 72.9671 | 100.0 |  |  |  | 0.0 | 0.0 | 10.1759 |  | 5 | PASS | PASS | False | Prior-close regime and prior-equity drawdown only. | WATCH | WATCH | WATCH | WATCH | 16.32662 | 59.889250000000004 | 60 | 60 | 60 | 50.0 | 100.0 | 60 | 15.0 | 80 | 40.0487 |
| ROUTER_WEAKNESS_SOLVER | CAUSAL_ROUTER | 2020-01-07 | 2026-06-11 | 166.7693 | 16.4976 | -16.6193 | 0 | 0 | 73.2618 | 100.0 |  |  |  | 0.0 | 0.0 | 10.0347 |  | 5 | PASS | PASS | False | Prior-close regime and prior-equity drawdown only. | WATCH | WATCH | WATCH | WATCH | 16.67693 | 58.451750000000004 | 60 | 60 | 60 | 50.0 | 100.0 | 60 | 15.0 | 80 | 39.9031 |

## Oracle Diagnostic Upper Bound
| year | chosen_strategy | chosen_return_pct | label |
| --- | --- | --- | --- |
| 2017 | OLD | 17.02466999999983 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| 2018 | OLD | -11.030741637639396 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| 2019 | OLD | -3.491632086720675 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| 2020 | ST | 59.41237240512234 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| 2021 | PA | 65.36742884536442 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| 2022 | PA | 15.149234432879343 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| 2023 | OLD | 64.84281056065836 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| 2024 | PA | 22.84323836524438 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| 2025 | OLD | 7.039326383967248 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| 2026 | PA | 0.2851294450247899 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |
| AGGREGATE | YEARLY_BEST | 563.0047 | ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE |

The oracle chooses the best strategy after observing each year. It is labelled `ORACLE_DIAGNOSTIC_NOT_DEPLOYABLE` and cannot be ranked as a causal candidate.
Its aggregate hindsight upper bound was `563.0047%`.

## Did Supertrend Help Price Action?
**No.** The best genuine PA/Supertrend interaction was `PAIR_PA50_ST50`, but it did not exceed Price Action's governance-adjusted score. The best tested role permutation was `ROLE_PA_ST_VETO_FILTER`. The veto was effectively inactive on the capital-capped PA sample, so this is a role lead for deeper testing, not proof of benefit.

## Why Some High-Return Cases Are Not Deployable
Leverage diagnostics and oracle routing remain excluded. Summary-only capacity candidates cannot enter trade-level permutations without a compatible ledger. Static blends allocate one shared capital pool and never stack full capital independently.

## Hybrid-System Outlook
WATCH: no tested causal PA/Supertrend interaction beat Price Action's governance-adjusted score. Promotion, tiny paper, production, and live routing remain disabled regardless.

## Recommended Next Task
`TEST_SUPERTREND_AS_PRICE_ACTION_FILTER_DEEP_DIVE`

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: 2026-06-19T16:35:49

## Price Action 52W Variant Family Router
- Best low-risk variant: `RISK::ATR2`.
- Best causal router: `ROUTER_C_RISK_ON_OFF`.
- Final label: `PRICE_ACTION_52W_VARIANT_ROUTER_WATCH`.
- Next task: `RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS_AFTER_VARIANT_ROUTER`.
- Promotion, tiny paper, production, and live routing remain disabled.
