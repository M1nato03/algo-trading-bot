# Old Pool A PIT-Clean Shadow Baseline Certification

Research-only certification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, archive canonical files, or live strategy logic was modified.

## Executive Verdict
- Final governance label: `ACCEPT_AS_SHADOW_BASELINE_ONLY`
- Archive replay match status: `EXACT_MATCH`
- Old Pool A role: `TRUSTED_HISTORICAL_REFERENCE_NOT_EXECUTION_AUTHORITY`
- Promotion status: `RESEARCH_ONLY_NOT_PROMOTABLE`
- Tiny paper status: `NOT_APPROVED`
- V0.8 Simple Core interpretation: `trusted historical reference, not execution authority`

## What Is Now Proven
- `ORIGINAL_REPLAY_FULL_SPAN` exact-matches the archived simulator.
- Archived return: `251.4024%`
- Archived final equity: `3514023.77`
- Archived max DD: `-25.6246%`
- Archived trades: `965`
- Exact trade matches from trace wrapper: `965 / 965`
- Late drift audit: `NO_MATERIAL_DRIFT`
- Archived simulator trace conclusion: `ARCHIVED_SIMULATOR_TRACE_REPRODUCED`

## PIT-Clean Result
- `PIT_SAFE_ONLY_FULL_SPAN` return: `286.9830%`
- `PIT_SAFE_ONLY_FULL_SPAN` CAGR: `15.6221%`
- `PIT_SAFE_ONLY_FULL_SPAN` max DD: `-25.9079%`
- `PIT_SAFE_ONLY_FULL_SPAN` trades: `886`
- `PIT_SAFE_ONLY_FULL_SPAN` rejected signals: `783`

## What Is Still Not Proven
- Strict PIT coverage is not complete: `84.21%`.
- Remaining unresolved PIT symbols: `12`.
- PIT blocker verdict: `PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION`.
- Corporate-action, survivorship, and point-in-time evidence blockers are not cleared for production promotion.
- The PIT-safe outperformance is a diagnostic result, not an authorization to paper trade.

## Why Shadow Baseline Is Allowed
Old Pool A can be used as a shadow/reference baseline because the archived simulator trace, full-span replay, and late-drift audit now agree on the historical archived loop. That gives V0.8 and future research a trustworthy historical comparator.

It cannot be promoted or paper traded because the PIT evidence set is still incomplete and at least one likely real timing violation remains documented.

## Hard Warning
- Do not route capital based on this certification.
- Do not enable tiny paper from this certification alone.
- Do not treat `PIT_SAFE_ONLY_FULL_SPAN` outperformance as production proof.
- Do not let Old Pool A become execution authority inside V0.8 Simple Core.

## Remaining Unresolved PIT Symbols
INDIGO, NESTLEIND, MAZDOCK, DIXON, GODFRYPHLP, BLUESTARCO, APARINDS, AIIL, MEDANTA, AIAENG, PREMIERENE, WAAREEENER

| symbol | trade_count | likely_required_evidence | priority | suggested_next_action |
| --- | --- | --- | --- | --- |
| INDIGO | 16 | IPO_OR_NEW_LISTING_MEMBERSHIP | HIGH | COLLECT_EXACT_OFFICIAL_INDEX_ENTRY_EVIDENCE_AND_VALIDATE_TIMING |
| NESTLEIND | 14 | EXTERNAL_SOURCE_REQUIRED | HIGH | COLLECT_EXACT_OFFICIAL_OR_ARCHIVED_EXTERNAL_SOURCE_AND_VALIDATE_TIMING |
| MAZDOCK | 12 | IPO_OR_NEW_LISTING_MEMBERSHIP | HIGH | COLLECT_EXACT_OFFICIAL_INDEX_ENTRY_EVIDENCE_AND_VALIDATE_TIMING |
| DIXON | 6 | IPO_OR_NEW_LISTING_MEMBERSHIP | MEDIUM | COLLECT_EXACT_OFFICIAL_INDEX_ENTRY_EVIDENCE_AND_VALIDATE_TIMING |
| GODFRYPHLP | 6 | EXTERNAL_SOURCE_REQUIRED | MEDIUM | COLLECT_EXACT_OFFICIAL_OR_ARCHIVED_EXTERNAL_SOURCE_AND_VALIDATE_TIMING |
| BLUESTARCO | 3 | EXTERNAL_SOURCE_REQUIRED | MEDIUM | COLLECT_EXACT_OFFICIAL_OR_ARCHIVED_EXTERNAL_SOURCE_AND_VALIDATE_TIMING |
| APARINDS | 2 | EXTERNAL_SOURCE_REQUIRED | MEDIUM | COLLECT_EXACT_OFFICIAL_OR_ARCHIVED_EXTERNAL_SOURCE_AND_VALIDATE_TIMING |
| AIIL | 1 | IPO_OR_NEW_LISTING_MEMBERSHIP | MEDIUM | COLLECT_EXACT_OFFICIAL_INDEX_ENTRY_EVIDENCE_AND_VALIDATE_TIMING |
| MEDANTA | 1 | IPO_OR_NEW_LISTING_MEMBERSHIP | MEDIUM | DESIGN_PIT_CLEAN_RERUN_EXCLUDING_INVALID_MEDANTA_TRADE_OR_FIND_EARLIER_OFFICIAL_MEMBERSHIP_PROOF |
| AIAENG | 0 | EXTERNAL_SOURCE_REQUIRED | LOW | COLLECT_EXACT_OFFICIAL_OR_ARCHIVED_EXTERNAL_SOURCE_AND_VALIDATE_TIMING |
| PREMIERENE | 0 | IPO_OR_NEW_LISTING_MEMBERSHIP | LOW | COLLECT_EXACT_OFFICIAL_INDEX_ENTRY_EVIDENCE_AND_VALIDATE_TIMING |
| WAAREEENER | 0 | IPO_OR_NEW_LISTING_MEMBERSHIP | LOW | COLLECT_EXACT_OFFICIAL_INDEX_ENTRY_EVIDENCE_AND_VALIDATE_TIMING |

## Known PIT Violation
MEDANTA is the known likely real timing issue: pre-2024-09-30 signals/trades are rejected as `PRE_MEMBERSHIP_TRADE`, and no post-membership MEDANTA trades survive in the PIT-clean variant.

| symbol | trade_window | candidate_membership_start | trade_count | violation_type | status | action |
| --- | --- | --- | --- | --- | --- | --- |
| MEDANTA | 2024-07-29 to 2024-08-05 | 2024-09-30 | 1 | PRE_MEMBERSHIP_TRADE | LIKELY_REAL_PIT_VIOLATION | QUARANTINE_OR_RERUN_PIT_CLEAN_VARIANT_WITHOUT_INVALID_MEDANTA_TRADES |

## Certification Summary
| archive_replay_match_status | archived_return | archived_final_equity | archived_max_dd | archived_trade_count | exact_trade_matches | trace_conclusion | late_drift_status | pit_safe_return | pit_safe_cagr | pit_safe_max_dd | pit_safe_trade_count | pit_safe_rejected_signals | unresolved_symbol_count | known_violation_count | review_required_violation_count | medanta_status | strict_pit_coverage_after_manual_pct | pit_blocker_verdict | promotion_status | tiny_paper_status | final_governance_label | old_pool_a_role | v0_8_interpretation | missing_input_count | missing_inputs | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EXACT_MATCH | 251.4024 | 3514023.77 | -25.6246 | 965 | 965 | ARCHIVED_SIMULATOR_TRACE_REPRODUCED | NO_MATERIAL_DRIFT | 286.983 | 15.6221 | -25.9079 | 886 | 783 | 12 | 1 | 4 | PRE_MEMBERSHIP_TRADE_REJECTED | 84.21 | PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION | RESEARCH_ONLY_NOT_PROMOTABLE | NOT_APPROVED | ACCEPT_AS_SHADOW_BASELINE_ONLY | TRUSTED_HISTORICAL_REFERENCE_NOT_EXECUTION_AUTHORITY | trusted historical reference, not execution authority | 0 |  | 2026-06-13T16:46:37 |

## Source Evidence
- `reports/pit_universe/old_pool_a_pit_clean_full_span_metrics.csv`
- `reports/pit_universe/old_pool_a_pit_clean_full_span_comparison.csv`
- `reports/pit_universe/old_pool_a_full_span_replay_drift_summary.csv`
- `reports/pit_universe/old_pool_a_late_drift_root_cause_summary.csv`
- `reports/pit_universe/old_pool_a_archived_sim_trace_report_summary.csv`
- `reports/pit_universe/old_pool_a_pit_final_status_summary.csv`
- `reports/pit_universe/old_pool_a_pit_unresolved_gap_ledger.csv`
- `reports/pit_universe/old_pool_a_pit_violation_ledger.csv`

## Next Recommended Path
1. Continue evidence collection for unresolved symbols if the goal is to fully clear Old Pool A PIT blockers.
2. Otherwise keep Old Pool A as a shadow/reference baseline and proceed with newer PIT-clean strategy development.

Missing input reports: `NONE`

Generated: 2026-06-13T16:46:37
