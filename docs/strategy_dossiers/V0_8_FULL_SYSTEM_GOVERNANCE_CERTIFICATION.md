# V0.8 / Full System Governance Certification

Research-only governance certification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, runtime dashboard state, archive canonical files, or live strategy logic was modified.

## Executive Verdict
- Old Pool A baseline: `ACCEPT_AS_SHADOW_BASELINE_ONLY`
- V0.8 Simple Core label: `SHADOW_ONLY_DASHBOARD_COMPARATOR`
- Full System label: `RESEARCH_OR_SHADOW_ONLY_NOT_PROMOTABLE`
- Dashboard shadow comparator allowed: `True`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Hard safety warning: `This certification does not authorize live trading, production routing, or broker execution.`

## What Old Pool A Certification Means
Old Pool A is now a trusted historical shadow/reference baseline because the full-span replay exact-matches the archived simulator and late drift is `NO_MATERIAL_DRIFT`. It is not execution authority, not production-promotable, and not sufficient to approve tiny paper.

## Current V0.8 / Full-System Status
V0.8 Simple Core has strong research performance versus the certified Old Pool A reference, but still carries stale/freshness, approximate-cost, PIT, survivorship, HMM, and manual-approval blockers. Full System variants that include Pool B or Low-Vol inherit additional WATCH/BLOCKING evidence.

## Performance Comparison
| system_or_component | source_file | period | return_pct | cagr_pct | max_drawdown_pct | trade_count | cost_adjusted_return_pct | period_quality | reconstruction_replay_quality | PIT_quality | cost_quality | survivorship_risk | governance_label | tiny_paper_allowed | production_allowed | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Certified Old Pool A Shadow Baseline | reports\pit_universe\old_pool_a_shadow_baseline_certification_summary.csv | 2017-01-02 to 2026-04-30 | 251.4024 | 14.4321 | -25.6246 | 965 | not_applicable | FULL_SPAN_EXACT_ARCHIVED_REPLAY | EXACT_MATCH | PIT_BLOCKER_REMAINS_WITH_DOCUMENTATION | not_certified_for_execution | PIT_DATA_INTEGRITY_INCOMPLETE | ACCEPT_AS_SHADOW_BASELINE_ONLY | False | False | Trusted historical reference, not execution authority. |
| V0.8 Simple Core | reports\full_system_replay\full_system_v0_8_promotion_path_summary.csv | 2021-02-01 to 2026-04-30 | 304.4 | 30.56 | -20.82 | METRIC_NOT_FOUND | 234.32 | RESEARCH_REPLAY | RESEARCH_REPLAY_NOT_EXECUTION_CERTIFIED | WARN | APPROX | WARN | CLEANER_PROMOTION_CANDIDATE | False | False | Can be compared in dashboard/research; blocked for tiny paper and production until guards clear. |
| Full System Current Research Baseline | reports\full_system_replay\full_system_v0_8_promotion_path_summary.csv | 2021-02-01 to 2026-04-30 | 313.63 | 31.12 | -20.82 | METRIC_NOT_FOUND | 243.04 | RESEARCH_REPLAY | RESEARCH_REPLAY_NOT_EXECUTION_CERTIFIED | WARN | APPROX | WARN | CURRENT_RESEARCH_BASELINE | False | False | Can be compared in dashboard/research; blocked for tiny paper and production until guards clear. |
| Last 6M FULL_SYSTEM_CURRENT_GOVERNED | reports\full_system_last_6m\full_system_last_6m_summary.csv | 2025-10-30 to 2026-04-30 | 4.37 | 8.97 | -20.92 | 58 | METRIC_NOT_FOUND | LAST_6M_RESEARCH_BACKTEST | Non-HMM governed router: Pool A, Pool B watch/capped, Low-Vol, Defensive Sleeve. | FAIL | estimated | PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS | RESEARCH_ONLY_NOT_PROMOTABLE | False | False | DATA_STALE/DATA_INTEGRITY_FAIL/RESEARCH_ONLY_NOT_PROMOTABLE |
| Last 6M NIFTY_ONLY | reports\full_system_last_6m\full_system_last_6m_summary.csv | 2025-10-30 to 2026-04-30 | -7.27 | -14.05 | -15.18 | 0 | METRIC_NOT_FOUND | LAST_6M_RESEARCH_BACKTEST | Clean NIFTY benchmark. | FAIL | METRIC_NOT_FOUND | PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS | RESEARCH_ONLY_NOT_PROMOTABLE | False | False | DATA_STALE/DATA_INTEGRITY_FAIL/RESEARCH_ONLY_NOT_PROMOTABLE |
| Last 6M OLD_POOL_A_RAW_REFERENCE | reports\full_system_last_6m\full_system_last_6m_summary.csv | 2025-10-30 to 2026-04-30 | -0.23 | -0.46 | -7.13 | 40 | METRIC_NOT_FOUND | LAST_6M_RESEARCH_BACKTEST | Raw provisional Old Pool A reference. | FAIL | estimated | PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS | RESEARCH_ONLY_NOT_PROMOTABLE | False | False | DATA_STALE/DATA_INTEGRITY_FAIL/RESEARCH_ONLY_NOT_PROMOTABLE |
| Pool B Canonical B_RECOVERY_TREND | reports\pool_b_certification\pool_b_fee_adjusted_canonical_summary.csv | METRIC_NOT_FOUND | 130.37 | 16.42 | -14.88 | METRIC_NOT_FOUND | 129.17 | CANONICAL_RESEARCH_REPLAY | B_RECOVERY_TREND_CANONICAL | WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS | VERIFIED_FEES_SLIPPAGE_ASSUMPTION_ONLY | WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS | WATCH | False | False | Pool B remains not ACTIVE and not tiny-paper approved. |
| Low-Vol Sector Rotation | reports\sector_rotation_certification\low_vol_sector_certification_summary.csv | METRIC_NOT_FOUND | 151.04 | 18.87 | -22.59 | METRIC_NOT_FOUND | METRIC_NOT_FOUND | RESEARCH_REPLAY | DAILY_MTM_RECONSTRUCTED | FAIL | METRIC_NOT_FOUND | PIT_SECTOR_MEMBERSHIP_BLOCKER | RESEARCH_ONLY | False | False | PIT sector membership blocker remains. |

## Blocker Ledger
| blocker_id | affected_component | severity | current_evidence | required_resolution | tiny_paper_allowed | production_allowed |
| --- | --- | --- | --- | --- | --- | --- |
| PIT_EVIDENCE_INCOMPLETE | OLD_POOL_A;V0_8_SIMPLE_CORE;FULL_SYSTEM | BLOCKING | Old Pool A certification is shadow/reference only; PIT coverage incomplete. | Complete dated PIT universe/symbol-change/delisted evidence or keep as shadow baseline. | False | False |
| OLD_POOL_A_NOT_EXECUTION_AUTHORITY | V0_8_SIMPLE_CORE;FULL_SYSTEM | BLOCKING | Old Pool A label is ACCEPT_AS_SHADOW_BASELINE_ONLY. | Separate promotion approval and clean data-integrity evidence; certification alone is insufficient. | False | False |
| FULL_SYSTEM_FRESHNESS_WARN_STALE | V0_8_SIMPLE_CORE;FULL_SYSTEM | BLOCKING | v0.8 promotion path shows WARN_STALE freshness; last-6m reports are non-promotable when stale/integrity fail. | Refresh input chain and rerun freshness/data-integrity gates. | False | False |
| COST_MODEL_APPROX | V0_8_SIMPLE_CORE;FULL_SYSTEM | WATCH | v0.8 cost status is APPROX. | Use verified broker fee/order-intent model for candidate system before tiny paper. | False | False |
| HMM_HARD_GATE_BLOCKED | HMM;V0_8_SIMPLE_CORE | BLOCKING | HMM remains SHADOW_ONLY / HARD_GATE_BLOCKED. | Keep HMM annotation/scaler research-only; do not make it a hard gate. | False | False |
| POOL_B_SURVIVORSHIP_STRESS_WARNING | POOL_B;FULL_SYSTEM | WATCH | Pool B remains WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS and not ACTIVE. | Resolve PIT/current-universe/default-variant blockers before router inclusion. | False | False |
| LOW_VOL_PIT_SECTOR_BLOCKER | LOW_VOL;FULL_SYSTEM | BLOCKING | Low-Vol PIT sector membership remains FAIL/blocking. | Build point-in-time sector membership/constituent history or keep Low-Vol research-only. | False | False |
| DASHBOARD_RUNTIME_MISMATCH_RISK | DASHBOARD | WATCH | Recent dashboard reconciliation found derived runtime/cache mismatch risks. | Keep unified runtime views and source labels; do not present research-only modules as active. | False | False |
| BROKER_LIVE_SAFETY_NOT_AUTHORIZED | FULL_SYSTEM;ROUTER | BLOCKING | This certification is research/reporting only. | Explicit manual approval, kill-switch/reconciliation design, and clean paper stability before live design. | False | False |
| MANUAL_APPROVAL_REQUIRED | V0_8_SIMPLE_CORE;FULL_SYSTEM | BLOCKING | No separate approval for tiny paper or production. | Manual approval after blockers clear; certification alone cannot authorize capital routing. | False | False |

## What Is Allowed Now
- Use V0.8 Simple Core as a dashboard shadow comparator.
- Use certified Old Pool A as a trusted historical reference baseline.
- Continue research-only comparisons against NIFTY, raw Old Pool A, haircut Old Pool A, Pool B, Low-Vol, and defensive sleeve variants.

## What Is Not Allowed
- No tiny paper trading from this certification.
- No production trading.
- No broker/execution routing.
- No HMM hard gate.
- No capital routing based on PIT-safe or V0.8 outperformance alone.
- No dashboard label may present research-only modules as production-ready.

## Next Recommended Task
Refresh v0.8/full-system input chain, rerun freshness/data-integrity gates, then recertify V0.8 Simple Core without Low-Vol/Pool B promotion blockers.

## Artifact Inventory Summary
- Relevant artifacts inventoried: `443`
- Report/generated artifacts should remain local/ignored unless explicitly approved.
- Curated source/docs may be committed intentionally.

Generated: 2026-06-12T03:30:19
