# Project Handoff Summary

Date: 2026-06-15
Purpose: Short pasteable handoff for another AI/tooling environment.

## Hard Rules

- Do not enable live trading.
- Do not place orders.
- Do not call broker or `execution_router`.
- Do not mutate `paper_trades.json`, `master_regime.json`, production JSON state, or `approved_universe.json` unless explicitly approved.
- Preserve Old Pool A as `CERTIFIED_ARCHIVE_REFERENCE_ONLY`.
- V0.8 is locked as `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`.
- Router permits edge; it must never force trades.
- Shadow systems must stay shadow-only until promoted by evidence.
- Do not reopen Old Pool A snapshot-native replay for V0.8 unless explicitly approved and supplied with a certified scaler/model contract plus a side-effect-free simulator wrapper.

## Current Architecture

- Old Pool A Champion: certified archive reference only. It can be used for shadow/research comparison, not execution authority or snapshot-native claims.
- C466 Challenger: research/shadow challenger; not better than old champion on return.
- Pool B Recovery: promising recovery/dip engine, currently `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS` and `RESEARCH_ONLY_NOT_PROMOTABLE`.
- Defensive Sleeve: active risk-off sleeve; treat as risk asset, not cash.
- Low-Vol Sector Rotation: useful research satellite, but PIT sector-membership blocker keeps it out of promotion.
- HMM Regime Detector: `PERSISTED_OR_SHADOW_ONLY_REQUIRES_RETRAIN_WRAPPER`. HMM_3_TRAIN_EXPANDING was reproduced and persisted, but advisor/scaler work needs a separate retrain wrapper and governance recertification.
- V0.8 Simple Core / Full-System Governance: final label is `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`. Dashboard shadow comparison and research comparison are allowed. Tiny paper, production, live router, broker/execution, treating Old Pool A as snapshot-native, and treating V0.8/full-system as promotable are blocked.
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
- Old Pool A PIT-clean shadow baseline certification completed; accepted as archive reference only.
- Old Pool A snapshot feature-builder adapter completed; feature sample emitted, but final decision is to stop at certified archive reference because scaler contract and side-effect-free simulator are missing.
- V0.8 final shadow governance lock completed: `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`.

## Top P0 Blockers

1. Manually verify the patched GitHub Actions workflow.
2. Prove diagnostic Pool A fallback rows cannot become tradable signals.
3. Investigate/fix `test_vault_logic.py` safely.
4. Add a 3:20 PM stale-signal pre-execution validator.
5. Keep V0.8 final lock intact; do not reopen tiny-paper/live-routing without explicit approval.
6. Close corporate-action/data-integrity promotion blockers.
7. Treat Old Pool A as certified archive reference only unless a future explicit task reopens snapshot-native work.
8. Build HMM retrain wrapper only as a separate research branch if HMM is pursued.
9. Complete child-order execution ledger proof for V0.8/component costs if capital-routing certification is ever pursued.
10. Verify dashboard source-of-truth labels and accounting totals.

## Next 10 Actions

1. Run/inspect GitHub Actions manually after reliability patch.
2. Audit diagnostic Pool A fallback path from scanner JSON to dashboard/router.
3. Create stale-signal validator for 3:20 PM workflow.
4. Fix/safely validate `test_vault_logic.py`.
5. Rerun data freshness rollout after latest chain refresh.
6. Rerun corporate-action promotion checklist and close blockers.
7. Do not reopen Old Pool A snapshot-native replay for V0.8 without explicit approval.
8. Choose next branch: HMM retrain wrapper, child-order execution ledger, next strategy/module, or Pool B/Low-Vol cleanup.
9. If HMM is chosen, build the retrain wrapper as research-only and keep it out of live routing.
10. If cost certification is chosen, build child-order execution proof without broker/execution calls.

## Git Hygiene

- Commit only source, tests, curated docs, roadmap, and architecture docs.
- Do not commit `reports/`, runtime JSON, logs, caches, parquet files, model binaries, or generated artifacts by default.
- Do not use `git add .` or `git add -A`.
- Stage files explicitly and run `git diff --check` before commit.

## Short Verdict

The project should not chase V0.8 promotion now. V0.8 is final-locked as a shadow-only comparator with a certified archive-reference caveat. Old Pool A should not be chased further as snapshot-native for V0.8. The clean next choices are: build an HMM retrain wrapper as separate research, prove child-order execution costs, move to the next strategy/module, or clean Pool B/Low-Vol blockers.
