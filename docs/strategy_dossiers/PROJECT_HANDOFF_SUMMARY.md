# Project Handoff Summary

Date: 2026-05-30  
Purpose: Short pasteable handoff for another AI/tooling environment.

## Hard Rules

- Do not enable live trading.
- Do not place orders.
- Do not call broker or `execution_router`.
- Do not mutate `paper_trades.json`, `master_regime.json`, production JSON state, or `approved_universe.json` unless explicitly approved.
- Preserve Old Pool A as a provisional benchmark with survivorship/PIT warnings.
- Router permits edge; it must never force trades.
- Shadow systems must stay shadow-only until promoted by evidence.

## Current Architecture

- Old Pool A Champion: preserved as `PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS`, not a clean production-ready champion.
- C466 Challenger: research/shadow challenger; not better than old champion on return.
- Pool B Recovery: promising recovery/dip engine, currently `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS` and `RESEARCH_ONLY_NOT_PROMOTABLE`.
- Defensive Sleeve: active risk-off sleeve; treat as risk asset, not cash.
- Low-Vol Sector Rotation: useful research satellite, but PIT sector-membership blocker keeps it out of promotion.
- HMM Regime Detector: `SHADOW_ONLY / HARD_GATE_BLOCKED`. HMM_3_TRAIN_EXPANDING was reproduced and persisted, but validation blocks advisor/scaler status because freshness is STALE, central integrity is FAIL, leakage is WARN, and switching stability is WARN. Current refreshed posture remains `RISK_OFF`.
- Strategy Health Monitor: research governance layer; needs rolling/cost/freshness rules.
- Daily GitHub Workflow: cron is `50 9 * * 1-5` = 3:20 PM IST weekdays. Reliability patch exists, manual Actions verification still needed.
- Dashboard/accounting: audit found mixed source-of-truth risk between runtime pool accounting and actual paper ledger.
- Data/corporate guards: utilities and reports exist, but all major modules remain blocked from production-promotion labels until the central checklist clears them.

## Completed Work

- Old Pool A vs C466 comparison completed; C466 is not a replacement.
- v0.7 and v0.8 full-system research replays completed.
- v0.8 Simple Core identified as cleaner shadow candidate with restrictions.
- HMM_3_TRAIN_EXPANDING daily state/posture/equity persistence completed.
- HMM regime validation completed; final role is `SHADOW_ONLY`, not advisor/scaler.
- HMM current posture refresh completed; old 2026-05-15 posture was stale, latest 2026-05-27 remains `RISK_OFF`.
- Turnover/cost sensitivity report completed, but exact cost ledger is still needed.
- Data freshness guard and rollout exist.
- Corporate-action data guard and promotion checklist exist.
- Pool B swing-low full exits rejected; stop-add gate remains shadow-only.
- Dashboard reconciliation audit completed.
- Workflow reliability patch documented.
- Old Pool A survivorship/PIT stress audit completed: base return 251.40%, top-10-winner removal return 82.00%, random 30% removal worst run 99.06%, PIT evidence partial, central checklist still FAIL / RESEARCH_ONLY_NOT_PROMOTABLE.

## Top P0 Blockers

1. Manually verify the patched GitHub Actions workflow.
2. Prove diagnostic Pool A fallback rows cannot become tradable signals.
3. Investigate/fix `test_vault_logic.py` safely.
4. Add a 3:20 PM stale-signal pre-execution validator.
5. Resolve stale data warnings for HMM, Pool B, and full-system chains.
6. Close corporate-action/data-integrity promotion blockers.
7. Prove Old Pool A OOS universe includes delisted/symbol-change representation and PIT membership, or keep it provisional benchmark only.
8. Complete HMM leakage/freshness approval checklist.
9. Complete Pool B A_BASELINE vs B_RECOVERY_TREND certification.
10. Verify dashboard source-of-truth labels and accounting totals.

## Next 10 Actions

1. Run/inspect GitHub Actions manually after reliability patch.
2. Audit diagnostic Pool A fallback path from scanner JSON to dashboard/router.
3. Create stale-signal validator for 3:20 PM workflow.
4. Fix/safely validate `test_vault_logic.py`.
5. Rerun data freshness rollout after latest chain refresh.
6. Rerun corporate-action promotion checklist and close blockers.
7. Collect Old Pool A delisted/symbol-change and date-by-date PIT universe evidence.
8. Refresh HMM chain and rerun validation; current result blocks advisor/scaler status.
9. Re-run v0.8 Simple Core readiness after blockers.
10. Complete Pool B production recovery certification.

## Short Verdict

The project should not chase more models yet. The hard edge now is governance: freshness, corporate actions, PIT/survivorship, source-of-truth accounting, no-shadow-leakage, and exact cost realism. Keep raw Old Pool A as a provisional benchmark, compare new strategies against NIFTY plus raw/haircut/stressed Old Pool A, keep Pool B and C466 under controlled shadow/research, and keep HMM shadow-only until freshness, integrity, leakage, and switching stability are clean.
