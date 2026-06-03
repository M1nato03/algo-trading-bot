# Pool B Current-Universe Governance Scope

## Executive Verdict

Pool B Recovery is explicitly scoped as **current-universe research-only WATCH**.
Governance status: **WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS**.
Router permission: **shadow_or_tiny_paper_only**.

Tiny paper remains blocked without explicit approval and stronger PIT/survivorship evidence. Real paper, ACTIVE router allocation, and V0.8 Simple Core inclusion remain blocked.

## Current Evidence

| subject | canonical_variant | latest_date | return_pct | max_drawdown_pct | freshness_gate | freshness_status | corporate_action_materiality | failed_mappings_status | universe_scope | pit_evidence | survivorship_blocker | top1_removed_return_pct | top10_removed_return_pct | random30_worst_return_pct | governance_status | strategy_health_status | router_permission | tiny_paper_status | active_router_allocation | v0_8_simple_core_inclusion | reason_codes | pool_b_promoted_to_active | no_production_mutation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| POOL_B_CURRENT_UNIVERSE_GOVERNANCE_SCOPE | B_RECOVERY_TREND | 2026-05-29 | 127.44 | -15.05 | PASS | FRESH | CLEARED | NON_MATERIAL_WARN | CURRENT_UNIVERSE_DERIVED | PARTIAL_EVIDENCE_FOUND | WATCH_BLOCKER | 69.37 | 22.76 | 25.72 | WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS | WATCH | shadow_or_tiny_paper_only | BLOCKED_WITHOUT_EXPLICIT_APPROVAL_AND_ADDITIONAL_PIT_SURVIVORSHIP_EVIDENCE | BLOCKED | NOT_ALLOWED | CURRENT_UNIVERSE_DERIVED|SURVIVORSHIP_WATCH_BLOCKER|TOP_WINNER_CONCENTRATION_RISK|BSE_NS_CONCENTRATION_RISK|PIT_EVIDENCE_PARTIAL|CLOSE_BASED_REPLAY_ASSUMPTION|B_RECOVERY_TREND_RESEARCH_GRADE|A_BASELINE_PRODUCTION_FAITHFUL_DEFAULT | False | True |

## Permission Matrix

| surface | permission | condition | reason_codes |
| --- | --- | --- | --- |
| Research reports | ALLOWED | Reporting and diagnostics only. | CURRENT_UNIVERSE_DERIVED|B_RECOVERY_TREND_RESEARCH_GRADE |
| Shadow comparison | ALLOWED | Separate shadow/research reports only; no paper_trades mutation. | SURVIVORSHIP_WATCH_BLOCKER|PIT_EVIDENCE_PARTIAL |
| Tiny paper | BLOCKED_WITHOUT_EXPLICIT_APPROVAL | Requires explicit approval plus stronger PIT/survivorship evidence. | SURVIVORSHIP_WATCH_BLOCKER|CURRENT_UNIVERSE_DERIVED |
| Real paper | BLOCKED | Current-universe-derived research replay is not paper execution evidence. | PIT_EVIDENCE_PARTIAL|CLOSE_BASED_REPLAY_ASSUMPTION |
| ACTIVE router allocation | BLOCKED | Pool B remains WATCH and cannot receive normal allocation. | B_RECOVERY_TREND_RESEARCH_GRADE|A_BASELINE_PRODUCTION_FAITHFUL_DEFAULT |
| V0.8 Simple Core inclusion | NOT_ALLOWED | V0.8 Simple Core promotion path excludes Pool B. | A_BASELINE_PRODUCTION_FAITHFUL_DEFAULT|SURVIVORSHIP_WATCH_BLOCKER |

## Survivorship Warning Labels

| label | severity | evidence |
| --- | --- | --- |
| CURRENT_UNIVERSE_DERIVED | WATCH_BLOCKER | Prior Pool B PIT audit found replay universe source is current approved_universe-derived. |
| SURVIVORSHIP_WATCH_BLOCKER | WATCH_BLOCKER | All audited traded symbols remain current-universe survivors; delisted/symbol-changed representation is not proven. |
| TOP_WINNER_CONCENTRATION_RISK | WARN | Removing top 10 winners leaves approx return 22.76%. |
| BSE_NS_CONCENTRATION_RISK | WARN | Removing BSE.NS leaves approx return 69.37%. |
| PIT_EVIDENCE_PARTIAL | WATCH_BLOCKER | Some archives/audits exist, but no file proves Pool B used PIT universe membership. |
| CLOSE_BASED_REPLAY_ASSUMPTION | WATCH_BLOCKER | Canonical replay uses close-based assumptions and does not prove intraday/live fill behavior. |
| B_RECOVERY_TREND_RESEARCH_GRADE | WATCH_BLOCKER | B_RECOVERY_TREND is canonical research replay, not production-faithful default. |
| A_BASELINE_PRODUCTION_FAITHFUL_DEFAULT | INFO | A_BASELINE remains production-faithful default while B_RECOVERY_TREND remains research-grade. |
| RANDOM_REMOVAL_RESILIENCE | INFO | Random 30% symbol removal worst case leaves approx return 25.72%. |

## PIT Reconstruction Plan

| priority | task | purpose | expected_output | status |
| --- | --- | --- | --- | --- |
| P0 | Search for historical Pool B universe snapshots | Prove whether replay membership existed before each test date. | Dated universe snapshot inventory with source, date coverage, and symbol counts. | TODO |
| P0 | Archive/index constituent reconstruction | Build historical symbol eligibility from index constituents if local snapshots are missing. | Constituent date ranges and membership rules. | TODO |
| P0 | Old approved_universe backup search | Find prior approved_universe versions or CI artifacts that can reduce current-universe bias. | Backup file map and usable PIT reconstruction candidates. | TODO |
| P1 | Symbol lifecycle and delisting map | Identify symbol changes, delistings, mergers, and unavailable tickers. | Symbol lifecycle table with current, old, delisted, changed, and missing labels. | TODO |
| P1 | Sector membership history check | Use sector history only if it affects Pool B eligibility or risk grouping. | Sector PIT status and impact note. | OPTIONAL |
| P1 | Data vendor requirement decision | If local PIT evidence is absent, define minimum vendor data needed. | Buy/build decision for PIT universe and symbol lifecycle evidence. | TODO |

## Governance Rules

- Pool B may be used for research reports and shadow comparisons only.
- `shadow_or_tiny_paper_only` is a maximum router permission, not approval for tiny paper.
- Tiny paper requires explicit approval and additional PIT/survivorship evidence.
- Pool B must not be promoted to ACTIVE from this audit.
- Pool B remains excluded from V0.8 Simple Core.

## No-Production-Mutation Disclaimer

No live trading was enabled, no orders were placed, no broker or execution router was called, no production JSON state was mutated, no `paper_trades.json`, `master_regime.json`, live Pool A/Pool B execution logic, or `approved_universe.json` was modified.
