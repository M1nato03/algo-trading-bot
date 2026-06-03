# Low-Vol PIT Sector Membership Audit

## Executive Verdict

Low-Vol sector source verdict: **STATIC_CURRENT_SECTOR_MAP**.
PIT sector blocker status: **BLOCKING**.
Low-Vol remains WATCH with PIT sector warnings and is not promotion-ready.

V0_8_CORE_PLUS_LOWVOL_5 can remain a research baseline because the Low-Vol 5% satellite adds material research value, but it remains blocked from the cleaner promotion path until PIT sector membership and survivorship evidence improve.

## Sector Source Verdict

| subject | sector_source_verdict | source_reason | selected_constituents | rebalance_periods | missing_from_current_universe_count | sector_membership_change_count | standalone_return_pct | standalone_max_drawdown_pct | v0_8_contribution_vs_simple_core_pct_points | pit_sector_blocker_status | updated_strategy_health_recommendation | promotion_decision | v0_8_core_plus_lowvol_5_status | low_vol_allowed_in_promotion_path | no_production_mutation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LOW_VOL_PIT_SECTOR_MEMBERSHIP_AUDIT | STATIC_CURRENT_SECTOR_MAP | Low-Vol rebalance experiment loads sector metadata from reports/fundamental_scorecard/fundamental_scorecard_v2.csv; no dated sector membership file is wired into the Low-Vol selection path. | 132 | 64 | 97 | 0 | 151.04 | -23.87 | 9.23 | BLOCKING | WATCH_WITH_PIT_SECTOR_WARNINGS | BLOCKED_FOR_PROMOTION | CURRENT_RESEARCH_BASELINE_RESEARCH_ONLY | False | True |

## Source Inventory

| file_path | exists | role | rows | min_date | max_date | expected_freshness_class | sector_source_verdict | source_reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reports\fundamental_scorecard\fundamental_scorecard_v2.csv | True | STATIC_SECTOR_METADATA_SOURCE | 168 |  |  | WEEKLY_RESEARCH | STATIC_CURRENT_SECTOR_MAP | Low-Vol rebalance experiment loads sector metadata from reports/fundamental_scorecard/fundamental_scorecard_v2.csv; no dated sector membership file is wired into the Low-Vol selection path. |
| reports\sector_rotation\sector_rotation_trades.csv | True | MONTHLY_LOW_VOL_TRADE_LOG_WITH_SECTOR_LABELS | 2679 | 2021-01-01 | 2026-04-01 | HISTORICAL_REPLAY_STATIC | STATIC_CURRENT_SECTOR_MAP | Low-Vol rebalance experiment loads sector metadata from reports/fundamental_scorecard/fundamental_scorecard_v2.csv; no dated sector membership file is wired into the Low-Vol selection path. |
| reports\sector_rotation_daily\low_vol_sector_daily_rebalance_log.csv | True | DAILY_MTM_REBALANCE_MEMBERSHIP_OUTPUT | 64 | 2020-12-31 | 2026-03-30 | MONTHLY_REBALANCE | STATIC_CURRENT_SECTOR_MAP | Low-Vol rebalance experiment loads sector metadata from reports/fundamental_scorecard/fundamental_scorecard_v2.csv; no dated sector membership file is wired into the Low-Vol selection path. |
| reports\sector_rotation_daily\low_vol_sector_daily_positions.csv | True | DAILY_MTM_CONSTITUENT_POSITION_OUTPUT | 11844 | 2021-01-01 | 2026-04-30 | MONTHLY_REBALANCE | STATIC_CURRENT_SECTOR_MAP | Low-Vol rebalance experiment loads sector metadata from reports/fundamental_scorecard/fundamental_scorecard_v2.csv; no dated sector membership file is wired into the Low-Vol selection path. |
| reports\sector_rotation_rebalance\low_vol_rebalance_summary.csv | True | REBALANCE_FREQUENCY_EXPERIMENT_SUMMARY | 5 |  |  | HISTORICAL_REPLAY_STATIC | STATIC_CURRENT_SECTOR_MAP | Low-Vol rebalance experiment loads sector metadata from reports/fundamental_scorecard/fundamental_scorecard_v2.csv; no dated sector membership file is wired into the Low-Vol selection path. |
| reports\sector_rotation_certification\low_vol_sector_certification_summary.csv | True | LOW_VOL_CERTIFICATION_SUMMARY | 1 | 2021-01-01 | 2021-01-01 | HISTORICAL_REPLAY_STATIC | STATIC_CURRENT_SECTOR_MAP | Low-Vol rebalance experiment loads sector metadata from reports/fundamental_scorecard/fundamental_scorecard_v2.csv; no dated sector membership file is wired into the Low-Vol selection path. |
| approved_universe.json | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| archive\build_universe_metadata.py | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| archive\universe_metadata.json | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| config\research_universe_candidates.csv | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| docs\strategy_dossiers\LOW_VOL_SECTOR_ROTATION_CERTIFICATION_AUDIT.md | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| docs\strategy_dossiers\OLD_POOL_A_PIT_UNIVERSE_SURVIVORSHIP_AUDIT.md | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| docs\strategy_dossiers\POOL_B_CURRENT_UNIVERSE_GOVERNANCE_SCOPE.md | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| docs\universe_reviews\BATCH_1_UNIVERSE_REVIEW_DECISIONS.md | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| docs\universe_reviews\RESEARCH_UNIVERSE_CANDIDATE_POLICY.md | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| dynamic_universe.py | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| extended_data_cache\sector_strength.parquet | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| filtered_universe.json | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| logs\universe_coverage_audit.log | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| logs\universe_promotion_review_sheet.log | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| logs\universe_shortlist_builder.log | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| pending_universe.json | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| POOL_B_SECTOR_ACTIVATION_DESIGN.md | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| reports\data_integrity\old_pool_a_pit_universe_summary.csv | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| reports\data_integrity\old_pool_a_pit_universe_survivorship_report.md | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| reports\data_integrity\old_pool_a_universe_source_inventory.csv | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| reports\fundamental_scorecard\sector_metric_summary.csv | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| reports\pool_b_certification\pool_b_current_universe_governance_report.md | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| reports\pool_b_certification\pool_b_current_universe_scope_summary.csv | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |
| reports\pool_b_certification\pool_b_universe_source_inventory.csv | True | SUPPORTING_FILE_NOT_PIT_PROOF |  |  |  | UNKNOWN | STATIC_CURRENT_SECTOR_MAP | Discovered by filename scan; not proof unless linked to Low-Vol rebalance membership. |

## Rebalance Membership Findings

| period_id | rebalance_date | score_date | exit_date | selected_sectors | selected_constituents | constituent_count | priced_constituent_count | membership_source | historical_membership_proven | delisted_or_changed_symbol_observed | membership_evidence_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 2021-01-01 | 2020-12-31 | 2021-01-29 | Consumer Cyclical; Consumer Defensive; Energy | BOSCHLTD.NS; BRITANNIA.NS; COALINDIA.NS; COLPAL.NS; GODREJCP.NS; HEROMOTOCO.NS; IOC.NS; PETRONET.NS; TVSMOTOR.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 2 | 2021-02-01 | 2021-01-29 | 2021-02-26 | Basic Materials; Energy; Healthcare | ALKEM.NS; COALINDIA.NS; COROMANDEL.NS; GLENMARK.NS; IOC.NS; JKCEMENT.NS; LUPIN.NS; NAVINFLUOR.NS; PETRONET.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 3 | 2021-03-01 | 2021-02-26 | 2021-03-31 | Consumer Cyclical; Consumer Defensive; Healthcare | BATAINDIA.NS; COLPAL.NS; DABUR.NS; EXIDEIND.NS; INDHOTEL.NS; IPCALAB.NS; NESTLEIND.NS; SYNGENE.NS; ZYDUSLIFE.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 4 | 2021-04-01 | 2021-03-31 | 2021-04-30 | Consumer Cyclical; Consumer Defensive; Healthcare | BALKRISIND.NS; DABUR.NS; EXIDEIND.NS; GODREJCP.NS; INDHOTEL.NS; NESTLEIND.NS; SYNGENE.NS; TORNTPHARM.NS; ZYDUSLIFE.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 5 | 2021-05-03 | 2021-04-30 | 2021-05-31 | Consumer Cyclical; Consumer Defensive; Technology | BAJAJ-AUTO.NS; BSOFT.NS; EICHERMOT.NS; GODREJCP.NS; INDHOTEL.NS; MARICO.NS; OFSS.NS; TCS.NS; UBL.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 6 | 2021-06-01 | 2021-05-31 | 2021-06-30 | Communication Services; Consumer Cyclical; Energy | BOSCHLTD.NS; COALINDIA.NS; EXIDEIND.NS; INDUSTOWER.NS; MRF.NS; NAUKRI.NS; ONGC.NS; PETRONET.NS; SUNTV.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 7 | 2021-07-01 | 2021-06-30 | 2021-07-30 | Communication Services; Consumer Cyclical; Financial Services | BOSCHLTD.NS; CANBK.NS; CANFINHOME.NS; EICHERMOT.NS; IDEA.NS; INDUSTOWER.NS; MRF.NS; NAM-INDIA.NS; SUNTV.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 8 | 2021-08-02 | 2021-07-30 | 2021-08-31 | Communication Services; Consumer Cyclical; Utilities | ADANIGREEN.NS; ADANIPOWER.NS; BHARTIARTL.NS; INDUSTOWER.NS; MGL.NS; NAUKRI.NS; PAGEIND.NS; TVSMOTOR.NS; WHIRLPOOL.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 9 | 2021-09-01 | 2021-08-31 | 2021-09-30 | Energy; Financial Services; Real Estate | ADANIENT.NS; CHOLAFIN.NS; COALINDIA.NS; FEDERALBNK.NS; GODREJPROP.NS; INDIANB.NS; OBEROIRLTY.NS; PETRONET.NS; PHOENIXLTD.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 10 | 2021-10-01 | 2021-09-30 | 2021-10-29 | Consumer Cyclical; Financial Services; Healthcare | BAJAJ-AUTO.NS; BOSCHLTD.NS; CIPLA.NS; FEDERALBNK.NS; INDIANB.NS; MOTHERSON.NS; TORNTPHARM.NS; UNIONBANK.NS; ZYDUSLIFE.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 11 | 2021-11-01 | 2021-10-29 | 2021-11-30 | Communication Services; Healthcare; Utilities | AUROPHARMA.NS; GLAND.NS; INDUSTOWER.NS; MGL.NS; POWERGRID.NS; SUNTV.NS; TATACOMM.NS; TORNTPHARM.NS; TORNTPOWER.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 12 | 2021-12-01 | 2021-11-30 | 2021-12-31 | Consumer Cyclical; Financial Services; Healthcare | BALKRISIND.NS; CROMPTON.NS; CUB.NS; GLAND.NS; ICICIGI.NS; JUBLFOOD.NS; NAM-INDIA.NS; SYNGENE.NS; TORNTPHARM.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 13 | 2022-01-03 | 2021-12-31 | 2022-01-31 | Energy; Financial Services; Healthcare | ALKEM.NS; CANFINHOME.NS; COALINDIA.NS; CUB.NS; GLAND.NS; IOC.NS; IPCALAB.NS; NAM-INDIA.NS; ONGC.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 14 | 2022-02-01 | 2022-01-31 | 2022-02-28 | Consumer Defensive; Financial Services; Healthcare | ALKEM.NS; CANFINHOME.NS; CUB.NS; DMART.NS; GLAND.NS; INDIANB.NS; MARICO.NS; UBL.NS; ZYDUSLIFE.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 15 | 2022-03-02 | 2022-02-28 | 2022-03-31 | Communication Services; Financial Services; Healthcare | APOLLOHOSP.NS; CUB.NS; IDEA.NS; IEX.NS; INDUSTOWER.NS; LUPIN.NS; NAM-INDIA.NS; ZEEL.NS; ZYDUSLIFE.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 16 | 2022-04-01 | 2022-03-31 | 2022-04-29 | Consumer Cyclical; Consumer Defensive; Financial Services | BOSCHLTD.NS; GODREJCP.NS; IEX.NS; INDIANB.NS; KALYANKJIL.NS; MANAPPURAM.NS; MARICO.NS; NESTLEIND.NS; TVSMOTOR.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 17 | 2022-05-02 | 2022-04-29 | 2022-05-31 | Communication Services; Consumer Cyclical; Technology | BATAINDIA.NS; BOSCHLTD.NS; COFORGE.NS; EICHERMOT.NS; INDUSTOWER.NS; KPITTECH.NS; NAUKRI.NS; PERSISTENT.NS; SUNTV.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 18 | 2022-06-01 | 2022-05-31 | 2022-06-30 | Basic Materials; Financial Services; Healthcare | CANFINHOME.NS; GLENMARK.NS; JSL.NS; LUPIN.NS; MANAPPURAM.NS; MAXHEALTH.NS; MUTHOOTFIN.NS; NATIONALUM.NS; NMDC.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 19 | 2022-07-01 | 2022-06-30 | 2022-07-29 | Communication Services; Financial Services; Technology | CANFINHOME.NS; KPITTECH.NS; MANAPPURAM.NS; MPHASIS.NS; NAM-INDIA.NS; SUNTV.NS; TATACOMM.NS; TECHM.NS; ZEEL.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |
| 20 | 2022-08-01 | 2022-07-29 | 2022-08-30 | Communication Services; Healthcare; Utilities | ADANIGREEN.NS; AUROPHARMA.NS; BHARTIARTL.NS; GAIL.NS; LUPIN.NS; MAXHEALTH.NS; POWERGRID.NS; SUNTV.NS; ZEEL.NS | 9 | 9 | STATIC_CURRENT_SECTOR_MAP | False | False | PIT_SECTOR_NOT_PROVEN |

## Survivorship/Data-Bias Findings

| symbol | base_symbol | sector_labels_seen | first_seen_date | last_seen_date | daily_position_rows | rebalance_period_count | still_in_current_approved_universe | missing_from_current_universe | sector_membership_changed_over_time | survivorship_status | evidence_note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ABB.NS | ABB | Industrials | 2025-02-01 | 2025-04-30 | 39 | 2 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| ACC.NS | ACC | Basic Materials | 2022-10-03 | 2023-12-29 | 39 | 2 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| ADANIENT.NS | ADANIENT | Energy | 2021-09-01 | 2025-10-31 | 106 | 5 | True | False | False | SURVIVORSHIP_RISK_MEDIUM | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| ADANIGREEN.NS | ADANIGREEN | Utilities | 2021-08-02 | 2026-01-30 | 81 | 4 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| ADANIPOWER.NS | ADANIPOWER | Utilities | 2021-08-02 | 2026-02-27 | 63 | 3 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| ALKEM.NS | ALKEM | Healthcare | 2021-02-01 | 2024-08-30 | 122 | 6 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| AMBUJACEM.NS | AMBUJACEM | Basic Materials | 2023-11-01 | 2024-05-31 | 41 | 2 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| APOLLOHOSP.NS | APOLLOHOSP | Healthcare | 2022-03-02 | 2023-06-30 | 42 | 2 | True | False | False | SURVIVORSHIP_RISK_MEDIUM | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| ASTRAL.NS | ASTRAL | Industrials | 2023-12-01 | 2025-05-30 | 81 | 4 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| AUROPHARMA.NS | AUROPHARMA | Healthcare | 2021-11-01 | 2022-08-30 | 40 | 2 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BAJAJ-AUTO.NS | BAJAJ-AUTO | Consumer Cyclical | 2021-05-03 | 2025-12-31 | 104 | 5 | True | False | False | SURVIVORSHIP_RISK_MEDIUM | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BALKRISIND.NS | BALKRISIND | Consumer Cyclical | 2021-04-01 | 2025-08-29 | 83 | 4 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BATAINDIA.NS | BATAINDIA | Consumer Cyclical | 2021-03-01 | 2026-04-30 | 182 | 9 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BERGEPAINT.NS | BERGEPAINT | Basic Materials | 2024-02-01 | 2025-11-28 | 81 | 4 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BHARTIARTL.NS | BHARTIARTL | Communication Services | 2021-08-02 | 2025-06-30 | 102 | 5 | True | False | False | SURVIVORSHIP_RISK_MEDIUM | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BHEL.NS | BHEL | Industrials | 2025-09-01 | 2025-09-30 | 22 | 1 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BIOCON.NS | BIOCON | Healthcare | 2024-01-01 | 2024-01-31 | 21 | 1 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BOSCHLTD.NS | BOSCHLTD | Consumer Cyclical | 2021-01-01 | 2026-01-30 | 272 | 13 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BRITANNIA.NS | BRITANNIA | Consumer Defensive | 2021-01-01 | 2024-02-29 | 104 | 5 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| BSOFT.NS | BSOFT | Technology | 2021-05-03 | 2025-09-30 | 202 | 10 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| CANBK.NS | CANBK | Financial Services | 2021-07-01 | 2024-10-31 | 43 | 2 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| CANFINHOME.NS | CANFINHOME | Financial Services | 2021-07-01 | 2024-10-31 | 168 | 8 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| CHOLAFIN.NS | CHOLAFIN | Financial Services | 2021-09-01 | 2024-05-31 | 62 | 3 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| CIPLA.NS | CIPLA | Healthcare | 2021-10-01 | 2021-10-29 | 20 | 1 | True | False | False | SURVIVORSHIP_RISK_MEDIUM | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| COALINDIA.NS | COALINDIA | Energy | 2021-01-01 | 2025-02-28 | 267 | 13 | True | False | False | SURVIVORSHIP_RISK_MEDIUM | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| COFORGE.NS | COFORGE | Technology | 2022-05-02 | 2025-04-30 | 117 | 6 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| COLPAL.NS | COLPAL | Consumer Defensive | 2021-01-01 | 2026-03-30 | 162 | 8 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| CONCOR.NS | CONCOR | Industrials | 2025-02-01 | 2025-09-30 | 42 | 2 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| COROMANDEL.NS | COROMANDEL | Basic Materials | 2021-02-01 | 2023-08-31 | 103 | 5 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |
| CROMPTON.NS | CROMPTON | Consumer Cyclical | 2021-12-01 | 2021-12-31 | 23 | 1 | False | True | False | SURVIVORSHIP_RISK_HIGH_OR_SYMBOL_CHANGED | Current survivor if still in approved universe; absence of delisted representation is not proven. |

## Blockers Cleared/Reduced/Remaining

| blocker | status | evidence | promotion_impact |
| --- | --- | --- | --- |
| PIT_sector_membership | BLOCKING | Low-Vol uses static/current sector metadata; no dated sector membership file is linked to rebalance dates. | Blocks paper-shadow/promotion path inclusion. |
| current_universe_sector_bias | WATCH_BLOCKER | Sector metadata source is static/current and current-universe limitations are documented. | Keep Low-Vol WATCH and research-only for v0.8 baseline. |
| constituent_survivorship_risk | WATCH_BLOCKER | Selected constituents are mostly/current survivors; delisted/symbol-changed representation is not proven. | Blocks promotion until lifecycle evidence improves. |
| monthly_daily_curve_quality | CLEARED | Daily MTM reconstructed and monthly baseline validated; weekly overtrade rejected. | Supports WATCH, not ACTIVE. |
| corporate_action_data_guard | WATCH_BLOCKER | Existing Low-Vol reports classify corporate-action/data guard as partial. | Requires symbol-level guard before promotion. |
| promotion_eligibility | BLOCKING | PIT sector membership is not proven, so Low-Vol cannot enter promotion path despite positive v0.8 contribution. | V0_8_CORE_PLUS_LOWVOL_5 remains research-only baseline. |

## Exact Next Task

Build a dated sector membership reconstruction plan for Low-Vol: locate historical sector maps or index/industry constituent snapshots, then rerun the monthly selections with explicit PIT membership labels.

## No-Production-Mutation Disclaimer

No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, Pool A/Pool B/Low-Vol live execution logic, or `approved_universe.json` was modified.
