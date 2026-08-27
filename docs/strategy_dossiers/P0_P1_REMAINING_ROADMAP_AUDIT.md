# P0/P1 Remaining Roadmap Audit

> ⚠️ **SUPERSEDED 2026-05-22.** Its items live in `E:/Python/quant_panel/tasks.jsonl` and the generated `TASKS.md`, where each state has been **verified against the code** instead of trusting a claimed status. Kept for the audit trail — `MASTER_REMAINING_TASKS_LEDGER.md` replaced it, but nothing said so — its `P0-1..P0-6` are a different numbering from the ledger's `P0-01..P0-18`.

Date: 2026-05-22

Scope: documentation and research-roadmap audit only. This document does not change live trading logic, Pool A or Pool B execution, production JSON state, broker routing, or `approved_universe.json`.

## Executive Summary

Full System v0.7 is the current research baseline candidate after the HMM advisor/scaler sanity audit. The candidate is `FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10`, with 233.83% total return and -20.85% max drawdown over the common 2021-01-01 to 2026-04-30 research period. It improves materially over v0.4, Old Pool A alone, NIFTY, and Gold in the current research comparison, but it remains a research replay until turnover, cost sensitivity, data integrity rollout, Pool B certification, and HMM persistence are tightened.

Remaining roadmap focus:

| Priority | Count | Theme |
|---|---:|---|
| P0 | 6 | Items that block trustworthy routing, research truth, or production-readiness governance |
| P1 | 15 | Robustness, research infrastructure, explainability, and second-order alpha/context modules |

## 1. Current System Status

| Component | Current state | Evidence source | Current role | Current blocker |
|---|---|---|---|---|
| `OLD_POOL_A_CHAMPION` | ACTIVE | `docs/strategy_dossiers/POOL_A_CHAMPION_PRESERVATION_PLAN.md`, `docs/strategy_dossiers/OLD_POOL_A_CHAMPION_INTEGRATION_DESIGN.md`, `reports/pool_a_champion_adapter/old_pool_a_champion_replay_summary.csv` | Primary Pool A bull/momentum sleeve | Needs cost/turnover sensitivity and production-safe integration discipline before live routing changes |
| `DEFENSIVE_SLEEVE` | ACTIVE | `reports/full_system_replay/full_system_v0_7_summary.csv`, `research/full_system_historical_replay_v0.py` | Gold/Bharat Bond protection sleeve and fallback allocation | Treat as a risk asset, not cash; dividend/bond data assumptions need continued audit |
| `POOL_B_RECOVERY` | WATCH | `docs/strategy_dossiers/POOL_B_RECOVERY_CERTIFICATION_AUDIT.md`, `reports/pool_b_certification/pool_b_exit_variant_comparison.csv`, `reports/pool_b_certification/pool_b_health_cap_sweep.csv` | Bear/correction/dip-recovery specialist | B_RECOVERY_TREND is research-grade, not the current production-default exit; current-universe, corporate-action, point-in-time, and close-execution risks remain |
| `LOW_VOL_SECTOR_ROTATION` | WATCH | `docs/strategy_dossiers/LOW_VOL_SECTOR_ROTATION_CERTIFICATION_AUDIT.md`, `reports/sector_rotation_daily/low_vol_sector_daily_summary.csv`, `reports/sector_rotation_rebalance/low_vol_rebalance_summary.csv` | Choppy/leadership-rotation specialist | Daily MTM is reconstructed; point-in-time sector constituents, survivorship bias, equal-weight assumptions, and data guard coverage remain blockers |
| `HMM_REGIME_DETECTOR` | ADVISOR_CANDIDATE, research-only | `docs/strategy_dossiers/HMM_REGIME_DETECTOR_RESEARCH_PLAN.md`, `reports/hmm_regime/hmm_bull_tuning_candidate_scorecard.csv`, `reports/full_system_replay/full_system_v0_7_sanity_attribution_report.md` | Regime/routing advisor and risk scaler | HMM_3_TRAIN_EXPANDING daily curve is not persisted; HMM cannot hard-gate routing or bypass Strategy Health Monitor |
| `C466_CHALLENGER` | RESEARCH_ONLY | `docs/strategy_dossiers/CONFIG_466_BREAKOUT_DOSSIER.md`, `reports/pool_a_champion_comparison/pool_a_comparison_report.md` | Breakout challenger/satellite | Does not beat Old Pool A Champion on the common comparison period |
| Strategy Health Monitor | Implemented, research governance | `docs/strategy_dossiers/STRATEGY_HEALTH_MONITOR_DESIGN.md`, `research/strategy_health_monitor.py`, `reports/strategy_health/strategy_health_snapshot.csv` | Assigns ACTIVE/WATCH/RESEARCH_ONLY permissions | Needs rolling history, freshness integration, and cost/turnover-aware demotion rules |
| Full System v0.7 | Current research baseline candidate | `reports/full_system_replay/full_system_v0_7_summary.csv`, `reports/full_system_replay/full_system_v0_7_sanity_checks.csv` | Best current research router candidate | Must pass cost/turnover sensitivity, data guard rollout, and deeper specialist certification before governance baseline promotion |

## 2. Completed P0/P1 Items

| Item | Status | Source reference |
|---|---|---|
| Config 466 dossier and challenger status | Completed | `docs/strategy_dossiers/CONFIG_466_BREAKOUT_DOSSIER.md` |
| 2022 choppy-market complementary model design | Completed | `docs/strategy_dossiers/CHOPPY_MARKET_COMPLEMENTARY_MODEL_DESIGN.md` |
| Old walk-forward edge audit | Completed | `docs/strategy_dossiers/OLD_WALK_FORWARD_EDGE_AUDIT.md`, `reports/old_system_audit/old_system_edge_audit_report.md` |
| Pool A Champion preservation plan | Completed | `docs/strategy_dossiers/POOL_A_CHAMPION_PRESERVATION_PLAN.md` |
| Old Pool A Champion integration design | Completed | `docs/strategy_dossiers/OLD_POOL_A_CHAMPION_INTEGRATION_DESIGN.md` |
| Old Pool A Champion adapter and exact replay path | Completed as research | `research/old_pool_a_champion_adapter.py`, `research/old_pool_a_champion_replay_adapter.py`, `reports/pool_a_champion_adapter/` |
| Pool A Champion comparison | Completed | `research/pool_a_champion_comparison.py`, `reports/pool_a_champion_comparison/` |
| Full System v0.4/v0.5/v0.6/v0.7 research replay line | Completed as research | `research/full_system_historical_replay_v0.py`, `reports/full_system_replay/` |
| Strategy Health Monitor v0 | Completed as research governance | `research/strategy_health_monitor.py`, `reports/strategy_health/strategy_health_snapshot.csv` |
| Pool B production-faithful research replay and certification audit | Completed as WATCH evidence | `research/pool_b_production_historical_simulator.py`, `docs/strategy_dossiers/POOL_B_RECOVERY_CERTIFICATION_AUDIT.md`, `reports/pool_b_certification/` |
| Pool B variant/cap audit | Completed as research | `research/pool_b_recovery_variant_cap_audit.py`, `reports/pool_b_certification/pool_b_health_cap_sweep.csv` |
| Low-Vol Sector daily MTM and rebalance experiments | Completed as WATCH evidence | `research/low_vol_sector_rotation_daily_curve_builder.py`, `research/low_vol_sector_rotation_rebalance_experiment.py`, `reports/sector_rotation_daily/`, `reports/sector_rotation_rebalance/` |
| HMM research plan, experiment, forensics, posture calibration, tuning, robustness audit | Completed as ADVISOR_CANDIDATE evidence | `docs/strategy_dossiers/HMM_REGIME_DETECTOR_RESEARCH_PLAN.md`, `research/hmm_regime_detector_experiment.py`, `research/hmm_2023_forensics.py`, `research/hmm_state_posture_calibration.py`, `research/hmm_bull_confirmation_tuning_experiment.py`, `research/hmm_bull_tuning_robustness_audit.py` |
| Full System v0.7 sanity and attribution audit | Completed as research baseline validation | `research/full_system_v0_7_sanity_attribution_audit.py`, `reports/full_system_replay/full_system_v0_7_sanity_attribution_report.md` |
| Corporate Action/Data Guard research pipeline phases 1-5 | Completed as research/pre-flight guardrail | `CORPORATE_ACTION_DATA_GUARD_DESIGN.md`, `research/corporate_action_data_guard.py`, `reports/data_integrity/corporate_action_data_guard_report.md` |
| Data Freshness Guard utility and shadow report pattern | Partially completed | `docs/research_data_freshness.md`, `research/data_freshness_guard.py`, `research/pool_b_swing_low_shadow_review.py` |

## 3. Remaining P0 Tasks

P0 means the task blocks reliable full-system routing, research truth, or production-readiness governance. These are not live-trading changes.

| Rank | Task | Why it is P0 | Source / justification | Current status | Required output |
|---:|---|---|---|---|---|
| P0-1 | Turnover/cost sensitivity report across all engines | v0.7 return uplift is not complete without stress-testing costs, slippage, turnover, and rebalance drag across Old Pool A, Pool B, Low-Vol, HMM-scaled router, Defensive Sleeve, and benchmarks | `FEATURE_ROADMAP.md`, `RESEARCH_PAPER_PIPELINE.md`, `reports/full_system_replay/full_system_v0_7_summary.csv` | Incomplete as cross-engine report | `research/full_system_turnover_cost_sensitivity.py` and `reports/full_system_cost_sensitivity/` |
| P0-2 | Corporate Action/Data Guard promotion checklist | Guard exists but promotion rules, block thresholds, point-in-time assumptions, and router/report integration must be explicit before trusting broader automation | `CORPORATE_ACTION_DATA_GUARD_DESIGN.md`, `reports/data_integrity/corporate_action_data_guard_report.md` | Partially complete; checklist missing | Dossier/checklist plus report gate audit |
| P0-3 | Data Freshness Guard rollout across all reports | Stale OHLCV and stale report dates can invalidate forward windows and shadow recommendations | `docs/research_data_freshness.md`, `reports/data_quality/data_quality_report.md` | Partial utility exists; rollout incomplete | Common freshness fields in major research reports and central freshness snapshot |
| P0-4 | Pool B production-certification deeper pass | Pool B remains WATCH; B_RECOVERY_TREND is research-grade and differs from production default exit mode | `docs/strategy_dossiers/POOL_B_RECOVERY_CERTIFICATION_AUDIT.md`, `reports/pool_b_certification/pool_b_exit_variant_comparison.csv` | WATCH_CONTINUE | Production-default replay comparison, gap/stress execution audit, point-in-time/corporate-action checklist |
| P0-5 | HMM daily persistence and HMM_3_TRAIN_EXPANDING rerun | Robustness audit rejected using the stronger expanding candidate for v0.7 because daily state/posture curves were not persisted | `reports/hmm_regime/hmm_bull_tuning_candidate_scorecard.csv`, `reports/full_system_replay/full_system_v0_7_report.md` | Needed before reconsidering HMM_3_TRAIN_EXPANDING | Persisted daily curve, leakage audit, v0.7/v0.8 rerun |
| P0-6 | Full System v0.8 router pass after cost/data guard | v0.7 is a strong research baseline candidate, but the next router should include P0 cost, guard, and freshness constraints before being treated as governance baseline | `reports/full_system_replay/full_system_v0_7_sanity_attribution_report.md`, Strategy Health rules | Justified, not started | v0.8 replay with cost sensitivity, data guard gating, and health monitor integration |

## 4. Remaining P1 Tasks

P1 tasks improve robustness, explainability, or the research stack but do not block the immediate v0.7-to-v0.8 reliability pass.

| Rank | Task | Classification | Source / justification | Current blocker |
|---:|---|---|---|---|
| P1-1 | Network Momentum / MST sector map | Regime/sector structure research | `FEATURE_ROADMAP.md`, `RESEARCH_PAPER_PIPELINE.md`, user roadmap requirement | NEEDS_CONFIRMATION on MST graph construction, sector universe, and update cadence |
| P1-2 | Volatility path features / GARCH-lite regime risk module | Regime/risk research | `RESEARCH_PAPER_PIPELINE.md`, `FEATURE_ROADMAP.md` | Needs feature definitions and comparison against current HMM/SMA/vol baseline |
| P1-3 | Valuation context: Reverse DCF / comparable / deep value spread | Context/annotation, not direct alpha yet | `VALUATION_MODEL_DESIGN.md`, `FEATURE_ROADMAP.md` | Point-in-time fundamentals unavailable; current data cannot drive historical returns |
| P1-4 | Short-term abnormal-volume alpha experiment | Alpha challenger research | `FEATURE_ROADMAP.md`, research-paper pipeline theme | Needs non-lookahead volume features and turnover/cost discipline |
| P1-5 | Trade Reasoning Journal Dashboard | Explainability / research infrastructure | Existing journal/reporting direction and user roadmap requirement | Needs UI/report spec; not a trade alpha engine |
| P1-6 | Price Action Structure Engine | Explainability / pattern research | user roadmap requirement | NEEDS_CONFIRMATION on canonical pattern definitions |
| P1-7 | OHLCV Structure Tokenizer / chart-language layer | Explainability / feature infrastructure | user roadmap requirement | Needs schema and examples before modeling |
| P1-8 | Visual Research Dashboard Framework | Research infrastructure | user roadmap requirement | Needs whitelisted scripts and report index integration |
| P1-9 | AutoResearch-inspired Quant Lab | Research infrastructure | user roadmap requirement | NEEDS_CONFIRMATION on scope, automation boundaries, and allowed scripts |
| P1-10 | OxfordStrat Pattern Research Lab: Ross Hook, Gap, Smash Day | Pattern research | user roadmap requirement | NEEDS_CONFIRMATION on exact rules and sources |
| P1-11 | Risk-adjusted multi-horizon momentum ranking | Ranking/selector research | `FEATURE_ROADMAP.md` momentum and factor sections | Needs cost-aware comparison against Old Pool A and Low-Vol |
| P1-12 | Buffett Indicator / macro valuation overlay | Macro context | user roadmap requirement | NEEDS_CONFIRMATION on India-specific data source and timing |
| P1-13 | Diffusion Map Regime Detector | Regime challenger | user roadmap requirement | Should follow HMM persistence and v0.8 guard work |
| P1-14 | GARCH Volatility Dashboard | Risk visualization | user roadmap requirement, volatility paper theme | Should share feature base with P1-2 |
| P1-15 | Dashboard research runner with whitelisted scripts only | Research infrastructure / safety | user roadmap requirement | Needs allowed-script manifest and no broker/execution imports |

## 5. Research-Paper Pipeline Tasks

| Paper / idea family | Roadmap priority | Remaining task | Notes |
|---|---|---|---|
| Performance v. Turnover | P0 | Cross-engine turnover/cost sensitivity report | The standard metrics helper exists, but the full-system v0.7 router still needs a consolidated turnover/cost stress report |
| Beyond Fama-French short-term alpha | P0/P1 | Abnormal-volume and short-horizon alpha experiment | P0 only for cost/turnover framework; alpha itself is P1 until proven |
| Volatility Is Mostly Path-Dependent | P1 | Volatility path and GARCH-lite regime features | Must compare against SMA/vol/HMM baselines |
| Network Momentum | P1 | MST/sector map and sector leadership persistence | Useful for Low-Vol, Pool B activation, and sector rotation diagnostics |
| Deep Value / valuation spread | P1 | Reverse DCF/comparable/deep value context | Annotation only until point-in-time valuation data exists |
| Signature/path-dependent ideas | P1/P2 | Later-stage path features after simpler volatility path work | Do after P1-2 establishes baseline value |
| Micro-price/execution ideas | P2/later | Intraday or execution-quality research | Defer unless intraday execution becomes a priority |

## 6. Strategy Garage Status Table

| Engine | Natural talent | Best environment | Worst environment | Health state | Current blocker | Next required task |
|---|---|---|---|---|---|---|
| Old Pool A Champion | Ranked probability momentum with ATR sizing and regime-aware thresholds | Broad bull or constructive momentum | Fast crashes, extreme whipsaw, stale signal data | ACTIVE | Cost/turnover and production-safe adapter discipline | P0-1 turnover/cost sensitivity |
| C466 Challenger | 52-week breakout with low drawdown under defensive overlay | Clean breakout bull trends | Choppy weak-bull, failed breakouts, leadership rotation | RESEARCH_ONLY | Does not beat Old Pool A on common period | Keep as challenger/satellite; retest only after selector/gate improvements |
| Pool B Recovery | Dip/recovery mean reversion under correction/bear stress | Bear/correction recovery and oversold rebounds | Clean bull where dips are scarce, gap-risk stress | WATCH | B_RECOVERY_TREND research-grade; production-default gap remains | P0-4 deeper production certification |
| Low-Vol Sector Rotation | Choppy leadership capture and sector rotation | Choppy/weak-bull leadership years, sector trends | Weekly overtrade and whipsaw regimes | WATCH | Reconstructed daily curve, survivorship/sector constituent limitations | Add point-in-time/bias tracker and cost audit |
| Defensive Sleeve | Non-equity protection and fallback allocation | Equity stress, uncertain risk state, HMM risk-off | Periods where Gold/Bond draw down or equities surge | ACTIVE | Not cash; dividend/bond and drawdown assumptions need clarity | Include in P0-1 and P0-2 audits |
| HMM Regime Detector | Hidden regime/risk posture advisor | Risk filtering, stress avoidance, recovery scaling | Over-split labels, lagged bull recognition, unstable states | ADVISOR_CANDIDATE | HMM_3_TRAIN_EXPANDING not persisted; no hard-gate authority | P0-5 persistence and rerun |
| Strategy Health Monitor | Governance permission layer | Multi-engine allocation governance | Insufficient history or stale metrics | Research governance | Needs rolling history and guard/cost integration | Add rolling history and v0.8 gating inputs |

## 7. Explainability / Visualization Addendum

These items belong under explainability and research infrastructure. They should not be treated as direct trading alpha until separately tested.

| Item | Classification | Intended use | Guardrail |
|---|---|---|---|
| Trade Reasoning Journal Dashboard | Explainability / research infrastructure | Show why trades/signals were accepted, rejected, or downgraded | Must not rewrite historical decisions using current knowledge |
| Price Action Structure Engine | Explainability / pattern research | Summarize chart structure, breakouts, pullbacks, gaps, hooks, and failed patterns | Must use deterministic past-only OHLCV rules |
| OHLCV Structure Tokenizer / chart-language layer | Feature/explainability infrastructure | Encode OHLCV structure for reports and possible future models | Must document token schema and avoid future bars |
| Visual Research Dashboard Framework | Research infrastructure | Centralize reports, charts, health status, and audit outputs | Must use whitelisted scripts only; no broker/execution imports |

## 8. Data Integrity Addendum

| Area | Current status | Remaining work |
|---|---|---|
| Corporate-action guard | Research/pre-flight guard exists with report output | Create promotion checklist, block thresholds, and consistent inclusion in major research reports |
| Data freshness guard | Utility and report pattern exist | Roll out across all major research reports and block stale forward-window recommendations |
| Survivorship/current-universe bias tracker | Documented as limitation in Pool B and Low-Vol | Build explicit tracker per engine and report whether universe was point-in-time or current-list based |
| Point-in-time data limitations | Acknowledged for fundamentals, valuation, sentiment, and sector constituents | Keep current-data agents annotation-only unless point-in-time datasets exist |
| Dividend/split assumptions | Adjusted OHLCV used as proxy in several components | Audit explicit cash dividends, splits, bond ETF availability, and corporate action coverage in v0.8 |

## 9. Next 10 Tasks in Recommended Order

| Order | Task | Timing label | Why this order |
|---:|---|---|---|
| 1 | Build cross-engine turnover/cost sensitivity report | do now | v0.7 performance must survive realistic costs before further router promotion |
| 2 | Roll out Data Freshness Guard across major research reports and resolve current data-quality failures | do now | Stale data can invalidate research conclusions and forward-window diagnostics |
| 3 | Create Corporate Action/Data Guard promotion checklist | do now | Data contamination can fake or distort backtest edge |
| 4 | Run deeper Pool B production-certification pass | do after v0.7 audit | Pool B is WATCH and needs production-default/research-variant reconciliation |
| 5 | Persist HMM_3_TRAIN_EXPANDING daily state/posture curve and rerun HMM robustness | do after v0.7 audit | Stronger HMM candidate cannot be considered without persisted daily evidence |
| 6 | Build Full System v0.8 router pass with cost, freshness, corporate-action, and health constraints | do after cost/data guard | v0.8 should be the first post-audit governance candidate |
| 7 | Add rolling Strategy Health Monitor history and cost/freshness-aware health rules | do after cost/data guard | Health status should reflect stale data, drawdown, and cost drag |
| 8 | Start Network Momentum / MST sector map | later/archive | Useful P1 research, but not a blocker for v0.8 reliability |
| 9 | Build volatility path / GARCH-lite risk module and dashboard | later/archive | Good challenger to HMM/SMA regime logic after P0 guard work |
| 10 | Scope explainability dashboard framework: journal, price action structure, OHLCV tokenizer | later/archive | Helpful research infrastructure after core reliability gaps are closed |

## 10. NEEDS_CONFIRMATION Items

| Item | Why confirmation is needed |
|---|---|
| Network Momentum / MST sector map | Source docs support network/correlation themes, but MST construction details, sector universe, and rebalance cadence need confirmation |
| AutoResearch-inspired Quant Lab | Needs boundary definition: which scripts are whitelisted, what can run automatically, and what remains manual |
| OxfordStrat Pattern Research Lab | Requires exact non-proprietary definitions for Ross Hook, Gap, Smash Day, and related pattern rules |
| Beyond Fama-French short-term alpha | Needs exact paper/spec mapping and whether the first target is abnormal volume, reversal, momentum, or multi-factor interaction |
| Buffett Indicator / macro valuation overlay | Needs reliable India-specific market-cap/GDP source and point-in-time availability |
| Diffusion Map Regime Detector | Needs feature set and evaluation baseline after HMM persistence is complete |
| Micro-price/execution ideas | Should remain P2/later unless intraday execution becomes an explicit priority |

## Final Verdict

The remaining P0 roadmap is not about adding more engines. It is about making the current v0.7 research baseline harder to fool: cost sensitivity, freshness, corporate actions, Pool B certification, HMM persistence, and a v0.8 router pass that incorporates those constraints.

The P1 roadmap should stay research-heavy and modular. Network momentum, volatility path features, valuation context, explainability dashboards, and pattern research are worthwhile, but they should not distract from the P0 reliability work needed before any production-facing router change.
