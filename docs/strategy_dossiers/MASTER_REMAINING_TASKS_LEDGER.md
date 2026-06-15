# Master Remaining Tasks Ledger

Date: 2026-06-15
Scope: Algo trading project audit before subscription/tooling changes.  
Mode: Documentation and audit only.

## Latest Closeout: V0.8 Final Shadow Governance Lock

V0.8 governance is now finalized as `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`.

- Dashboard shadow comparison: allowed.
- Research comparison: allowed.
- Tiny paper: blocked.
- Production: blocked.
- Live router: blocked.
- Old Pool A: `CERTIFIED_ARCHIVE_REFERENCE_ONLY`, not snapshot-native.
- Stop chasing Old Pool A snapshot-native replay for V0.8 unless a future explicit task supplies a certified scaler/model contract and a side-effect-free simulator wrapper.
- Final blockers: `OLD_POOL_A_CERTIFIED_REFERENCE_NOT_SNAPSHOT_NATIVE`, `HMM_REQUIRES_RETRAIN_WRAPPER`, `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING`, `LOW_VOL_PIT_SECTOR_BLOCKER`, `POOL_B_WATCH_OR_GOVERNANCE_BLOCKER`.
- Evidence: `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md`.

## Safety Rules

- No live trading was enabled.
- No orders were placed.
- No broker or `execution_router` script was run.
- No production JSON state was intentionally mutated.
- `approved_universe.json` was not modified.
- Any status that could not be proven from local files or reports is marked `NEEDS_CONFIRMATION`.

## Evidence Inspected

Primary files inspected:

- `FEATURE_ROADMAP.md`
- `MULTI_MODEL_ARCHITECTURE.md`
- `SYSTEM_AUDIT.md`
- `README.md`
- `quant_sniper_master_backlog.md`
- `.github/workflows/trading_bot.yml`
- `scripts/run_daily_paper_bot_ci.py`
- `scripts/refresh_runtime_prices.py`
- `test_vault_logic.py`
- `docs/`
- `docs/strategy_dossiers/`
- `docs/ops/`
- `research/`
- `reports/` summary reports only

Backlog files checked:

| File | Status |
|---|---|
| `quant_sniper_master_backlog.md` | Found |
| `feature_registry.json` | Found |
| `task.md` | Not found |
| `walkthrough.md` | Not found |
| `PROJECT_HANDOFF_SUMMARY.md` | Not found at root; created under `docs/strategy_dossiers/` |

## 1. Current System Status

| System | Current status | Evidence | Main caveat / blocker |
|---|---:|---|---|
| Old Pool A Champion | `CERTIFIED_ARCHIVE_REFERENCE_ONLY` | `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md`, `docs/strategy_dossiers/OLD_POOL_A_PIT_CLEAN_SHADOW_BASELINE_CERTIFICATION.md` | Exact archive reference is accepted for shadow/research comparison only. Do not treat as snapshot-native or execution authority. |
| C466 Challenger | `RESEARCH_ONLY` | `reports/pool_a_champion_comparison/pool_a_comparison_report.md` | Better drawdown than champion but far weaker return; not a replacement. |
| Pool B Recovery | `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS` | `docs/strategy_dossiers/POOL_B_RECOVERY_CERTIFICATION_AUDIT.md`, `reports/data_integrity/data_integrity_promotion_checklist.md` | `B_RECOVERY_TREND` remains RESEARCH_ONLY_NOT_PROMOTABLE; PIT/current-universe/default-variant/corporate-action/close-execution blockers remain. |
| Defensive Sleeve | `ACTIVE_RISK_SLEEVE` | `MULTI_MODEL_ARCHITECTURE.md`, full-system replay reports | Should not be treated as cash; needs benchmark/dividend/bond-price assumptions documented in promotion gates. |
| Low-Vol Sector Rotation | `WATCH` / research satellite | `docs/strategy_dossiers/V0_8_PROMOTION_PATH_AUDIT.md` | Adds return in v0.8 research, but PIT sector membership evidence is blocking. Keep out of promotion path. |
| HMM Regime Detector | `PERSISTED_OR_SHADOW_ONLY_REQUIRES_RETRAIN_WRAPPER` | `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md`, `reports/hmm/hmm_regime_detector_validation_report.md` | HMM remains shadow/advisory context only. Build a separate retrain wrapper if this path is pursued. |
| Strategy Health Monitor | `RESEARCH_GOVERNANCE` | `MULTI_MODEL_ARCHITECTURE.md`, `FEATURE_ROADMAP.md`, strategy health reports | Needs rolling history, data freshness, and turnover/cost-aware demotion rules. |
| Daily GitHub Workflow | `PATCHED_NEEDS_MANUAL_VERIFICATION` | `.github/workflows/trading_bot.yml`, `docs/ops/DAILY_WORKFLOW_RELIABILITY_FIX.md` | Cron is `50 9 * * 1-5` = 3:20 PM IST weekdays. Manual GitHub Actions verification after reliability patch is still `NEEDS_CONFIRMATION`. |
| Dashboard/accounting state | `AUDITED_WITH_SOURCE_OF_TRUTH_RISK` | `reports/dashboard_integrity/dashboard_value_reconciliation_report.md` | Dashboard was mixing runtime pool accounting and actual paper ledger views. Code-level final sync verification remains `NEEDS_CONFIRMATION`. |
| V0.8 Simple Core / current full-system governance | `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT` | `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md` | Dashboard/research comparison only. Tiny paper, production, live router, broker/execution, and promotion labels remain blocked. |
| Data freshness guards | `PARTIAL_ROLLOUT` | `research/data_freshness_guard.py`, `research/research_data_freshness_rollout.py`, `reports/data_freshness/research_data_freshness_report.md` | Guard exists; V0.8 final lock permits shadow/research comparison only, not promotion. |
| Corporate-action guards | `PROMOTION_BLOCKING_PARTIAL` | `reports/data_integrity/corporate_action_data_guard_report.md`, `reports/data_integrity/corporate_action_data_guard_by_engine.csv` | Basic scan passes/watches, but promotion checklist still has WARN/FAIL by engine, especially Low-Vol PIT sector evidence. |

## 2. Completed / Mostly Completed Tasks

| # | Task | Completion evidence | Caveat |
|---:|---|---|---|
| 1 | Old Pool A preserved as provisional benchmark | `MULTI_MODEL_ARCHITECTURE.md`, `reports/data_integrity/old_pool_a_survivorship_pit_stress_report.md` | Raw result remains useful, but not clean champion or production-ready. Future reports must compare against NIFTY, raw Old Pool A, haircut Old Pool A, and top-winner-removal stress. |
| 2 | Old Pool A vs C466 comparison | `reports/pool_a_champion_comparison/pool_a_comparison_report.md` | C466 not a replacement. |
| 3 | C466 challenger dossier / shadow lineage | `docs/strategy_dossiers/`, `reports/pool_a_champion_comparison/pool_a_comparison_report.md` | Needs longer forward evidence. |
| 4 | Breakout shadow tracker | `research/breakout_shadow_tracker.py` | Shadow only. |
| 5 | Breakout trade-plan generator | `research/breakout_trade_plan_generator.py` | Watchlist/research only. |
| 6 | Pool B scanner ranking/vault/min-trade mechanics | `pool_b_scanner.py`, `test_vault_logic.py` | Test failure status is `NEEDS_CONFIRMATION`. |
| 7 | Pool B recovery certification audit | `docs/strategy_dossiers/POOL_B_RECOVERY_CERTIFICATION_AUDIT.md` | Certification remains WATCH, not ACTIVE. |
| 8 | Pool B swing-low stop experiment | `research/pool_b_swing_low_stop_experiment.py` | Full exits rejected; stop-add gate remains shadow-only. |
| 9 | Pool B swing-low guard shadow mode | `pool_b_swing_low_guard.py`, `research/pool_b_swing_low_shadow_review.py` | Do not enable blocking until fresh forward evidence exists. |
| 10 | Defensive sleeve integrated into architecture | `MULTI_MODEL_ARCHITECTURE.md`, full-system replay reports | Treat as risk sleeve, not cash. |
| 11 | Low-Vol sector rotation audit | `docs/strategy_dossiers/V0_8_PROMOTION_PATH_AUDIT.md` | PIT sector-membership blocker. |
| 12 | HMM regime research and tuning | `docs/strategy_dossiers/HMM_REGIME_DETECTOR_VALIDATION.md`, `reports/hmm/` | HMM is shadow-only; advisor/scaler status is blocked by freshness/integrity/leakage/stability. |
| 13 | HMM_3_TRAIN_EXPANDING persisted and validated | `reports/hmm_regime/hmm_3_train_expanding_persistence_report.md`, `reports/hmm/hmm_regime_detector_validation_report.md` | Strong benchmark result, but not promotable. |
| 14 | Current HMM posture refresh | `reports/hmm_regime/hmm_current_posture_report.md` | Latest posture confirms `RISK_OFF`, not recovery probation. |
| 15 | Strategy Health Monitor research | `MULTI_MODEL_ARCHITECTURE.md`, `FEATURE_ROADMAP.md` | Needs rolling/cost/freshness production rules. |
| 16 | Full System v0.7 replay research | `FEATURE_ROADMAP.md`, `docs/strategy_dossiers/P0_P1_REMAINING_ROADMAP_AUDIT.md` | Stale-data/corporate-action blockers prevent promotion. |
| 17 | Full System v0.8 replay research | `reports/full_system_replay/full_system_v0_8_promotion_path_report.md` | Research baseline only. |
| 18 | v0.8 Simple Core hardening audit | `reports/full_system_replay/full_system_v0_8_simple_core_hardening_report.md` | Shadow baseline candidate with restrictions; no paper mutation. |
| 19 | Turnover/cost sensitivity report | `reports/turnover_cost/turnover_cost_report.md` | Approximate model; taxes, impact, and exact fills still not fully modeled. |
| 20 | Data freshness guard utility | `research/data_freshness_guard.py`, `docs/research_data_freshness.md` | Rollout incomplete across all research reports. |
| 21 | Research data freshness rollout | `research/research_data_freshness_rollout.py`, `reports/data_freshness/research_data_freshness_report.md` | Some critical chains still stale. |
| 22 | Corporate-action data guard | `reports/data_integrity/corporate_action_data_guard_report.md` | Promotion checklist still blocks paper-shadow. |
| 23 | Corporate-action promotion checklist | `docs/strategy_dossiers/CORPORATE_ACTION_DATA_GUARD_PROMOTION_CHECKLIST.md` | Engine-level WARN/FAIL remains. |
| 24 | Dashboard value reconciliation audit | `reports/dashboard_integrity/dashboard_value_reconciliation_report.md` | Final dashboard/accounting sync still `NEEDS_CONFIRMATION`. |
| 25 | Daily workflow reliability patch | `docs/ops/DAILY_WORKFLOW_RELIABILITY_FIX.md`, `.github/workflows/trading_bot.yml` | Manual GitHub run verification still pending. |
| 26 | GitHub cron schedule verified in YAML | `.github/workflows/trading_bot.yml` | Cron is correct; runtime behavior still needs manual verification. |
| 27 | Pool A daily scanner trade sheet step exists | `.github/workflows/trading_bot.yml`, `archive/pool_a_daily_scanner_api.py` | Diagnostic fallback safety needs confirmation. |
| 28 | Workflow CI wrapper | `scripts/run_daily_paper_bot_ci.py` | Production-state safety depends on wrapper behavior; audit complete, live run not verified here. |
| 29 | Corporate-action recent split watchlist | `reports/data_integrity/corporate_action_data_guard_report.md` | yfinance-adjusted only; no direct NSE/BSE confirmation. |
| 30 | Old Pool A/C466 no-replacement decision | `reports/pool_a_champion_comparison/pool_a_comparison_report.md` | Keep both in research; old champion preserved. |
| 31 | HMM current stale posture corrected | `reports/hmm_regime/hmm_current_posture_report.md` | Old RISK_OFF was stale, but refreshed posture remains RISK_OFF. |
| 32 | Master ledger and handoff created | This file, `docs/strategy_dossiers/PROJECT_HANDOFF_SUMMARY.md` | Roadmap reconciliation after this document should be reviewed by user. |
| 33 | V0.8 final shadow governance lock completed | `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md` | Final status is shadow/research comparator only; no tiny paper, production, live router, or Old Pool A snapshot-native claim. |

## 3. Remaining P0 Tasks

P0 means production-readiness, routing, validation, accounting, workflow, data, or certification blocker.

| ID | Task | Status | Evidence / reason | Required output |
|---|---|---:|---|---|
| P0-01 | Manual GitHub workflow verification after reliability patch | `NEEDS_CONFIRMATION` | Patch documented in `docs/ops/DAILY_WORKFLOW_RELIABILITY_FIX.md`; no verified post-patch Actions run in local evidence. | Screenshot/log summary showing 3:20 workflow passed or failed safely. |
| P0-02 | Ensure diagnostic Pool A fallback cannot become real trade signal | `NEEDS_CONFIRMATION` | Pool A scanner can produce diagnostic trade sheet on data failure. Need hard proof dashboard/router cannot treat it as executable. | Read-only audit or unit test proving diagnostic rows are never tradable. |
| P0-03 | Investigate/fix `test_vault_logic.py` failures | `NEEDS_CONFIRMATION` | Test file exists; failure status came from backlog context, not rerun here. | Safe test harness and passing vault tests without broker/live side effects. |
| P0-04 | Build 3:20 PM stale-signal pre-execution validator | `NOT_STARTED` | Required by user/backlog. Workflow currently commits outputs, but no dedicated stale-signal gate was verified. | Validator that blocks/flags stale Pool A/Pool B/regime inputs before execution. |
| P0-05 | Resolve data freshness warnings in critical chains | `PARTIAL` | `reports/data_freshness/research_data_freshness_report.md` shows Pool B/HMM/full-system stale or partial chains. | Freshness PASS or conservative blocked recommendation in every promoted report. |
| P0-06 | Corporate-action/data integrity promotion checklist closure | `PARTIAL_BLOCKING` | Engine-level guard still WARN/FAIL in data-integrity reports. | Promotion checklist PASS/WARN accepted with documented exclusions. |
| P0-07 | Old Pool A survivorship and delisted-symbol evidence | `PARTIAL_BLOCKING` | v0.8 hardening says non-current/delisted representation evidence is missing. | OOS universe evidence file and rerun Simple Core readiness. |
| P0-08 | Formal HMM result review | `COMPLETED_BLOCKED` | `reports/hmm/hmm_regime_detector_validation_report.md` keeps HMM `SHADOW_ONLY / HARD_GATE_BLOCKED`. | Refresh HMM chain and rerun validation before reconsidering advisor/scaler status. |
| P0-09 | Full System v0.7 disposition | `PARTIAL` | v0.7 is strong research baseline but stale/corporate blockers remain. | Mark v0.7 as research/archive or rerun clean chain; do not promote by default. |
| P0-10 | Full System v0.8 Simple Core governance lock | `COMPLETED_SHADOW_ONLY` | `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md` | Keep V0.8 as dashboard/research comparator only; do not reopen tiny-paper/live-routing without explicit approval. |
| P0-11 | Pool B A_BASELINE vs B_RECOVERY_TREND certification | `PARTIAL` | Pool B recovery audit says strong but not ACTIVE. | Certification report comparing intended production exit logic and current data chain. |
| P0-12 | Pool B production chain refresh/rebuild verification | `PARTIAL` | `research/pool_b_production_chain_rebuild.py` exists as untracked working-tree file. | Fresh chain report plus source-of-truth decision. |
| P0-13 | Dashboard/accounting sync bug audit closure | `PARTIAL` | Reconciliation report found mixed ledgers. | Dashboard code/view verification that actual vs runtime accounting is labeled correctly. |
| P0-14 | Exact turnover/cost ledger upgrade | `PARTIAL` | Current report is useful but approximate. | Trade-level cost/tax/slippage sensitivity for promotion candidates. |
| P0-15 | Formal roadmap reconciliation | `IN_PROGRESS` | This ledger reconciles roadmap/backlog, but `feature_registry.json` and roadmap statuses need final user review. | Roadmap/architecture references updated and reviewed. |
| P0-16 | Strategy Health rolling governance rules | `PARTIAL` | Research monitor exists; production demotion/promote rules not certified. | Rolling history with freshness/cost guard and shadow-only recommendation logic. |
| P0-17 | V0.8 promotion/tiny-paper/live-routing | `BLOCKED_BY_FINAL_LOCK` | Final lock explicitly blocks tiny paper, production, live router, and broker/execution. | Reopen only by explicit future approval and after blockers clear. |
| P0-18 | Handoff before tooling/subscription changes | `IN_PROGRESS` | User requested this audit. | This ledger plus short handoff summary. |

## 4. Remaining P1 Tasks

P1 means important research/engineering work that can improve the system, but should not block immediate safety cleanup.

| ID | Task | Status | Next useful output |
|---|---|---:|---|
| P1-01 | Network Momentum / MST sector map | `NOT_STARTED_OR_PARTIAL` | `reports/network_momentum_mst_report.md` |
| P1-02 | Sector-level Pool B activation with safeguards | `PARTIAL` | Sector activation certification with caps and fallback rules. |
| P1-03 | Volatility path features / GARCH-lite | `NOT_STARTED_OR_PARTIAL` | HMM/health feature ablation report. |
| P1-04 | Fractional Kelly sizing only with caps | `NOT_STARTED_OR_PARTIAL` | Shadow-only sizing comparison with max caps and drawdown constraint. |
| P1-05 | Valuation context: Reverse DCF / comparables / deep value spread | `PARTIAL` | Valuation overlay report by engine and regime. |
| P1-06 | Abnormal-volume continuation experiment | `NOT_STARTED_OR_PARTIAL` | Volume continuation report with cost and turnover. |
| P1-07 | Risk-adjusted multi-horizon momentum ranking | `NOT_STARTED_OR_PARTIAL` | Ranking ablation vs old champion and C466. |
| P1-08 | Trade Reasoning Journal Dashboard | `NOT_STARTED_OR_PARTIAL` | Read-only journal tab using existing trade reason fields. |
| P1-09 | Visual Research Dashboard Framework | `NOT_STARTED_OR_PARTIAL` | Whitelisted research report viewer. |
| P1-10 | Price Action Structure Engine | `NOT_STARTED_OR_PARTIAL` | Swing/high-low/structure labels for research only. |
| P1-11 | OHLCV Structure Tokenizer / chart-language layer | `NOT_STARTED_OR_PARTIAL` | Tokenizer report and baseline classifier. |
| P1-12 | Pattern Research Lab: Ross Hook | `NOT_STARTED_OR_PARTIAL` | Falsifiable pattern report. |
| P1-13 | Pattern Research Lab: Gap continuation | `NOT_STARTED_OR_PARTIAL` | Falsifiable gap continuation report. |
| P1-14 | Pattern Research Lab: Smash Day | `NOT_STARTED_OR_PARTIAL` | Falsifiable smash-day report. |
| P1-15 | AutoResearch-inspired Quant Lab | `NOT_STARTED_OR_PARTIAL` | Research template runner with guardrails. |
| P1-16 | Agent Research Committee | `NOT_STARTED_OR_PARTIAL` | Research-only debate framework with no trade authority. |
| P1-17 | Dashboard whitelisted research runner | `NOT_STARTED_OR_PARTIAL` | Read-only runner for approved scripts only. |
| P1-18 | Qlib benchmark study | `NOT_STARTED_OR_PARTIAL` | External benchmark comparison note. |
| P1-19 | External cockpit/repo studies: `daily_stock_analysis`, Vibe-Trading, FinceptTerminal | `NEEDS_CONFIRMATION` | Deep-dive notes and useful/unsafe feature split. |

## 5. Remaining P2 Tasks

P2 means useful but not urgent, or dependent on stronger data/tooling.

| ID | Task | Status | Next useful output |
|---|---|---:|---|
| P2-01 | VWAP/intraday execution timing research | `NOT_STARTED_OR_PARTIAL` | Intraday fill-quality study; no broker calls. |
| P2-02 | GARCH Volatility Dashboard | `NOT_STARTED_OR_PARTIAL` | Read-only volatility dashboard. |
| P2-03 | Diffusion Map Regime Detector | `NOT_STARTED_OR_PARTIAL` | Regime comparison report vs HMM. |
| P2-04 | Ising/phase-transition/orderliness research | `NOT_STARTED_OR_PARTIAL` | Market orderliness metric report. |
| P2-05 | Path signatures / recurrence / HHT / multifractal research | `NOT_STARTED_OR_PARTIAL` | Feature ablation report. |
| P2-06 | Macro valuation / Buffett-style overlay | `NOT_STARTED_OR_PARTIAL` | Macro valuation risk overlay. |
| P2-07 | FinBERT India/local news sentiment | `NOT_STARTED_OR_PARTIAL` | Shadow-only event study; no liquidation authority. |
| P2-08 | Social/narrative monitor | `NOT_STARTED_OR_PARTIAL` | Shadow dashboard only. |
| P2-09 | Delivery-volume / institutional participation data | `NOT_STARTED_OR_PARTIAL` | Data availability and bias report. |
| P2-10 | Point-in-time fundamentals pipeline | `NOT_STARTED_OR_PARTIAL` | PIT fundamentals audit. |
| P2-11 | Broker API/live safety design after paper stability | `DEFERRED` | Design doc only after paper-shadow stability. |
| P2-12 | Live kill-switch/reconciliation design | `DEFERRED` | Design doc only; no implementation until approved. |
| P2-13 | Agent skill library | `NOT_STARTED_OR_PARTIAL` | Research skills with strict no-trade rules. |
| P2-14 | External repo intake watchlist | `NOT_STARTED_OR_PARTIAL` | Intake table: useful ideas vs unsafe ideas. |

## 6. P3 / Archive

P3/archive means do not spend serious project energy unless the system direction changes.

| ID | Topic | Status | Reason |
|---|---|---:|---|
| P3-01 | Supertrend as main strategy | `ARCHIVE` | Can remain a minor filter only if later evidence supports it. |
| P3-02 | Black-Scholes/options pricing | `ARCHIVE_UNLESS_OPTIONS_MODULE_STARTS` | No current options production module. |
| P3-03 | Market making / AMM / CEX-DEX / priority fee research | `ARCHIVE` | Not relevant to current NSE daily/swing architecture. |
| P3-04 | Quantum derivative pricing | `ARCHIVE` | No practical relevance to current blockers. |
| P3-05 | Autonomous live LLM trading | `REJECT` | Violates safety architecture. |
| P3-06 | Copying AI-Trader / TradingAgents live execution | `REJECT` | Useful for inspiration only; never copy live execution authority. |
| P3-07 | Intraday leveraged ETF strategy replication without India-specific validation | `ARCHIVE` | Needs India-specific liquidity, tax, and product validation first. |

## 7. Research Paper Pipeline

| Paper / idea | Priority | Hypothesis | Smallest falsifiable experiment | Required data | Report / output | Why it matters |
|---|---:|---|---|---|---|---|
| Performance vs Turnover / 4,000 Alphas | P0 | Higher turnover does not create edge; it mainly increases friction. | Compare engine returns under turnover/cost grids and identify break-even cost. | Trade logs, fills/entry/exit prices, daily equity curves. | `reports/turnover_cost/turnover_cost_report.md` plus exact ledger upgrade. | Protects against high-churn false alpha. |
| Beyond Fama-French short-term signals | P1 | Short-term price/volume signals can add alpha after cost if ranked carefully. | Add one feature family to old champion/C466 ranking and compare OOS after costs. | OHLCV, volume ratios, market/sector returns. | `reports/short_term_signal_ablation_report.md` | Directly targets alpha quality. |
| Volatility Is Mostly Path-Dependent | P1 | Volatility path features improve regime and risk posture more than static vol. | Add path/GARCH-lite features to HMM/Strategy Health and test posture accuracy. | NIFTY, sector, engine equity paths. | `reports/volatility_path_feature_report.md` | Better risk control without forcing trades. |
| Network Momentum | P1 | Sector graph leadership/contagion can improve rotation and Pool B activation. | Weekly MST sector map, then compare sector gate vs no sector gate. | Sector/index constituents and returns. | `reports/network_momentum_mst_report.md` | Could make Pool B and Low-Vol less regime-blind. |
| Deep Value | P1 | Cheapness spreads can filter recovery trades and avoid value traps when combined with trend. | Bucket Pool B candidates by valuation spread and compare forward recovery. | PIT fundamentals, ratios, prices. | `reports/deep_value_spread_report.md` | Adds business context to price-only recovery. |
| Signature/path-dependent extension | P2 | Path signatures capture shape of moves missed by simple returns. | Add rolling signature features to a shadow classifier and compare OOS. | OHLCV rolling windows, engine labels. | `reports/path_signature_experiment.md` | Advanced feature research, not production blocker. |
| Micro-Price | P2 | LOB micro-price can improve execution timing when intraday data exists. | Paper-only intraday fill simulation vs close/VWAP. | Tick/L1/L2 or reliable intraday data. | `reports/micro_price_execution_research.md` | Only useful once execution timing matters. |
| Jump-Diffusion stat arb | P2 | Jump detection can separate shock/reversion regimes from drift regimes. | Detect jumps on NIFTY/sectors and compare next 5/20D behavior. | Daily/intraday OHLCV. | `reports/jump_diffusion_stat_arb_report.md` | Helps avoid treating shocks as normal momentum. |
| VWAP / abnormal-volume / turnover papers from volume pack | P1/P2 | Abnormal volume predicts continuation, but turnover and VWAP execution decide net edge. | Abnormal-volume continuation study plus VWAP entry simulation. | OHLCV, delivery volume if available, intraday bars if available. | `reports/vwap_abnormal_volume_pack_report.md` | Connects signal quality to executable cost. |

## 8. Strategy Garage

| Engine | Natural talent | Best environment | Worst environment | Current health state | Blocker | Next task | Promotion / demotion rule |
|---|---|---|---|---|---|---|---|
| Old Pool A Champion | Medium-term momentum with long OOS history, now certified as archive reference | Broad bullish/rotational markets | Crash, stale data, high friction, snapshot-native rebuild uncertainty | `CERTIFIED_ARCHIVE_REFERENCE_ONLY` | Not snapshot-native; certified scaler/model contract and side-effect-free simulator are missing | Stop V0.8 snapshot-native pursuit unless explicitly reopened | Use as shadow/research reference only; never grant execution authority from this status. |
| C466 Challenger | Tighter drawdown breakout/momentum profile | Clean breakouts with volume confirmation | Long bull trend where old champion compounds better | `RESEARCH_ONLY` | Underperforms old champion return | Continue shadow comparison only | Promote only if it beats champion net of cost over forward window. |
| Pool B Recovery | Dip/recovery capture | Bear/recovery transitions, mean reversion after stress | Structural downtrends, bad corporate actions, stale data | `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS` | Certification, current-universe bias, and default-variant blocker | A_BASELINE vs B_RECOVERY_TREND certification plus PIT evidence | Enable only after central checklist clears all blockers; never display as ACTIVE before then. |
| Defensive Sleeve | Risk-off capital preservation | Stress, high vol, HMM risk-off | Strong runaway equity bull market | `ACTIVE_RISK_SLEEVE` | Benchmark/dividend assumptions | Clean defensive sleeve accounting | Keep if it reduces DD without excessive cash drag. |
| Low-Vol Sector Rotation | Stable compounding satellite | Low-dispersion defensive sector leadership | PIT sector data uncertainty, high turnover | `WATCH` | PIT sector membership FAIL | PIT sector evidence | Promote only if PIT evidence clears; otherwise keep research-only. |
| HMM Regime Detector | Allocation posture and recovery state detection | Clear volatility/regime transitions | Choppy false state flips | `SHADOW_ONLY` | Freshness STALE, integrity FAIL, leakage WARN, switching WARN | Refresh chain and rerun validation | Use only for dashboard annotation/shadow simulation; no advisor/scaler or hard gate until clean. |
| Strategy Health Monitor | Governance and demotion discipline | Multi-engine portfolio with changing edge | Short history, stale reports | `RESEARCH_GOVERNANCE` | Rolling/cost/freshness rules | Rolling health report | Promote only as shadow recommender first. |
| v0.8 Simple Core Router | Shadow comparator using certified archive reference + HMM/defensive context | Regime-aware long horizon research comparison | Any attempt to promote, tiny-paper, or live-route without final-lock clearance | `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT` | Old Pool A not snapshot-native, HMM retrain wrapper missing, child-order cost proof missing | Choose next branch: HMM wrapper, child-order ledger, Pool B/Low-Vol cleanup, or next module | Dashboard/research only; no tiny paper, production, live router, or broker/execution. |

## 9. Exact Next 20 Tasks

| Order | Label | Task |
|---:|---|---|
| 1 | `DO_NOW` | Manually run/inspect GitHub Actions after the reliability patch and save proof of PASS/WARN/FAIL behavior. |
| 2 | `DO_NOW` | Prove diagnostic Pool A fallback rows cannot become real buy/sell signals in workflow, dashboard, or router. |
| 3 | `DO_NOW` | Build/read-only 3:20 PM stale-signal pre-execution validator for Pool A, Pool B, HMM, regime, and dashboard inputs. |
| 4 | `DO_NOW` | Investigate `test_vault_logic.py` safely and fix failures/import side effects without broker/live calls. |
| 5 | `DO_NOW` | Rerun/refresh data freshness rollout and close stale warnings for HMM, Pool B, and full-system chains. |
| 6 | `DO_NOW` | Close corporate-action/data-integrity promotion checklist blockers or explicitly downgrade affected modules. |
| 7 | `DO_NOW` | Collect delisted/symbol-change representation evidence for Old Pool A OOS universe. |
| 8 | `DO_NOW` | Verify dashboard source-of-truth labels and accounting totals after reconciliation audit. |
| 9 | `AFTER_HMM` | Build HMM retrain wrapper as a separate research branch if pursuing HMM; do not alter V0.8 final lock. |
| 10 | `AFTER_HMM` | Confirm recovery probation stays blocked while current HMM posture is `RISK_OFF`. |
| 11 | `AFTER_V0_7` | Formally disposition Full System v0.7 as research/archive or rerun clean chain. |
| 12 | `AFTER_V0_7` | Keep V0.8 locked as shadow-only; do not reopen Old Pool A snapshot-native work without explicit approval. |
| 13 | `AFTER_V0_7` | Build child-order execution ledger proof for V0.8/component costs. |
| 14 | `AFTER_V0_7` | Complete Pool B A_BASELINE vs B_RECOVERY_TREND certification with production-exit parity. |
| 15 | `AFTER_V0_7` | Add Strategy Health rolling history and cost/freshness-aware demotion rules. |
| 16 | `LATER` | Build sector-level Pool B activation safeguards. |
| 17 | `LATER` | Run Network Momentum / MST sector map experiment. |
| 18 | `LATER` | Run risk-adjusted multi-horizon plus abnormal-volume continuation experiments. |
| 19 | `LATER` | Build valuation/deep-value context pipeline for Pool B and momentum filters. |
| 20 | `ARCHIVE` | Keep Supertrend-main, options pricing, market-making, quantum pricing, and autonomous live LLM trading out of the active roadmap. |

## 10. Handoff Summary Pointer

Short handoff document created at:

- `docs/strategy_dossiers/PROJECT_HANDOFF_SUMMARY.md`

The handoff contains:

- Current architecture
- Completed work
- Top P0 blockers
- Safety rules
- Next 10 actions

## NEEDS_CONFIRMATION List

- Manual GitHub Actions verification after the workflow reliability patch.
- Diagnostic Pool A fallback rows cannot become real trade signals.
- Current `test_vault_logic.py` failure status and side-effect safety.
- Dashboard code/view now correctly separates actual paper ledger from runtime pool accounting.
- External repo deep dives have not been proven completed from local evidence.

## Git Hygiene Reminder

- Commit only source code, tests, curated docs, and roadmap/architecture docs.
- Do not commit `reports/`, runtime JSON, logs, caches, parquet files, model binaries, or generated artifacts by default.
- Do not use `git add .` or `git add -A`.
- Stage docs/source explicitly, then run `git diff --check` and `git diff --cached --name-only`.

## Auditor Verdict

The project has a serious research base, but the blunt answer is this: the next bottleneck is no longer "find another clever model." It is data integrity, source-of-truth accounting, stale-signal prevention, and proof that shadow systems cannot leak into execution. V0.8 is finalized as `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`: dashboard/research comparison is allowed, but tiny paper, production, live router, broker/execution, and Old Pool A snapshot-native claims are blocked. Choose the next branch deliberately: HMM retrain wrapper, child-order execution ledger proof, Pool B/Low-Vol blocker cleanup, or a new strategy/module.
