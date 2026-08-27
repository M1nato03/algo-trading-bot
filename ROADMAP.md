# Algo Trading Bot — Progress & Execution Roadmap

**Date:** 2026-08-01 · **Repo:** `M1nato03/algo-trading-bot` (private, solo) · **Branch:** `main`

**Canonical source-of-truth for the backlog** (this doc synthesizes them — trust these files on any conflict):
- `feature_registry.json` — machine-readable feature inventory (**120 features**).
- `docs/strategy_dossiers/MASTER_REMAINING_TASKS_LEDGER.md` — remaining P0/P1/P2 tasks + the "Exact Next 20".
- `quant_sniper_master_backlog.md` — the original 39-feature backlog (Phases A–E).
- `FEATURE_ROADMAP.md`, `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md`, and the recovered ChatGPT plan in `E:/Python/python_youtube/chatgpt_export_algo_2026-08-01/`.

**Workflow rule for this repo:** solo private repo → merge branches **straight to `main`, no pull-requests.**

---

## Part 1 — Done this session (2026-08-01)
- **Audit** (`PROJECT_STATE.md`), **recovered the ChatGPT export**, and **verified CI is green daily** (was mis-read as dormant — stale local clone, now synced).
- **Risk hardening merged to `main`** (`9cad3b3`, `640439b`, `a8c2f23`): kill switch + drawdown halt (both pools), Pool B pre-trade state gate, order-error logging, MOC fail-safe, **Pool A per-position stop-loss**; CI deps pinned; pandas-3.0 regime tests fixed. **50 tests green.**
- **This already advanced the canonical backlog:** Next-20 **#1** (GitHub Actions verification) ✅ · Next-20 **#4 / P0-03** (`test_vault_logic` passing) ✅ · feature `Maximum drawdown killswitch` (was **missing**) → now implemented (opt-in) · `Trailing/Portfolio stop` (was partial) → Pool A stop added.

## Part 2 — Current state
Automated **paper/shadow** system, self-locked `V0_8_FINAL_SHADOW_ONLY`. Runs green daily (Pool B mutates, Pool A advisory). **Auditor's blunt verdict (ledger §Verdict):** *"the next bottleneck is no longer 'find another clever model' — it is data integrity, source-of-truth accounting, stale-signal prevention, and proof that shadow systems cannot leak into execution."* The roadmap reflects that: **stabilize/prove first, new alpha later.**

---

## Part 3 — How we execute (near-term, with method)

Format: **How** = concrete method · **Done** = acceptance. Every research task follows the project rule: *tiny harness → shadow-track → promote via the ladder (shadow → soft-scaler → advisor → hard-gate) → never wire to execution until proven.*

### PHASE 1 — Land & activate *(today)*
- **T1.1 Merge risk work → `main`.** ✅ done (rebased onto live main, 50 tests green, pushed).
- **T1.2 Activate the new controls.** *How:* set `POOL_A_STOP_PCT` (e.g. 0.20), `MAX_DRAWDOWN_PCT` (e.g. 0.25) as GitHub Actions repo variables + local `.env`; one dry-run to confirm they're read. *Done:* live, or a conscious opt-in. **← needs your values.**
- **T1.3 (optional) Untrack `.env`.** *How:* `git rm --cached .env` (CI uses Actions secrets → zero impact).

### PHASE 2 — Foundation hardening *(the ledger's DO_NOW cluster — this is where energy goes next)*
- **T2.1 Enforce tests in CI.** *How:* pin `pytest` into `requirements-ci.txt`, add `ci-tests.yml` on push/dispatch running `pytest -q`; red blocks. *Done:* every push runs the 50 tests. *(covers ledger P0-03 permanently)*
- **T2.2 Stale-signal / diagnostic-safety proofs** *(ledger Next-20 #2, #3 / P0-02, P0-04).* *How:* unit-test that diagnostic Pool A trade-sheet rows can **never** be treated as executable by workflow/dashboard/router; confirm the 3:20 pre-execution validator gates Pool A/B/HMM/regime/dashboard inputs. *Done:* tests prove diagnostic rows are non-tradable + stale inputs are flagged.
- **T2.3 Replace Git-as-state-store** *(the workflow's own TODO).* *How:* design note → `state_store` adapter in `runtime_utils` → point daily job at it → shadow a few days → delete the commit-back allowlist. *Done:* daily job stops committing JSON; no drift.
- **T2.4 Dashboard source-of-truth closure** *(ledger P0-13 / Next-20 #8).* *How:* verify `dashboard_v2` labels actual-paper vs runtime vs shadow vs stale; kill misleading `₹0/+0.00%`. *Done:* every number labelled by source.
- **T2.5 Data-freshness + corporate-action closure** *(P0-05, P0-06 / Next-20 #5, #6).* *How:* rerun the freshness rollout + corporate-action promotion checklist; PASS or explicitly downgrade affected modules.
- **T2.6 Pool A identity decision** *(P0-02 adjacent).* *How:* wire an executor for the trade sheet **or** formally retire `paper_trader.py`.

### PHASE 3 — Governance blockers *(ledger P0-07..P0-16, AFTER_HMM / AFTER_V0_7)*
Each = harness → shadow → gate; do **not** promote past shadow until its blocker clears.
- **HMM retrain wrapper** (P0-08, Next-20 #9): shadow→advisor; blocked on freshness/leakage/stability.
- **Pool B production certification** (P0-11, Next-20 #14): `A_BASELINE` vs `B_RECOVERY_TREND` with PIT/survivorship/close-realism parity.
- **Child-order execution-cost proof** (Next-20 #13): the missing V0.8/component cost proof.
- **Old Pool A survivorship/delisted evidence** (P0-07, Next-20 #7).
- **Full System v0.7 disposition** (P0-09, Next-20 #11): research/archive or clean rerun.
- **Strategy Health rolling governance** (P0-16, Next-20 #15): rolling history + cost/freshness demotion rules.
- **Turnover/cost ledger upgrade** (P0-14): trade-level cost/tax/slippage for candidates.

### PHASE 4 — New capability / research *(ledger P1 + Research Paper Pipeline; research-first, never wired to execution until proven)*
- **P1-01/17 Network Momentum / MST sector map** → sector-level **Pool B activation** (P1-02) with caps + fallback.
- **P1-05 Valuation context** — Reverse-DCF / comparables / deep-value spread (filter, not signal).
- **P1-04 Fractional Kelly sizing** (with hard caps + drawdown constraint).
- **P1-03 Volatility path / GARCH-lite** features for HMM/health.
- **P1-06/07 Abnormal-volume continuation + risk-adjusted multi-horizon momentum ranking.**
- **P1-08/09 Trade-Reasoning Journal + Visual Research Dashboard** (read-only).
- **P1-10/11 Price-Action Structure Engine + OHLCV tokenizer.**
- **P1-12/13/14 Pattern Lab:** Ross Hook · Gap continuation · Smash Day (falsifiable reports).
- **P1-15/16 AutoResearch Quant Lab + Agent Research Committee** (no trade authority).
- **P1-18/19 Qlib benchmark + external cockpit studies** (`daily_stock_analysis`, Vibe-Trading, FinceptTerminal).
- **North star: Meta-Arena tournament lab** — candidate registry → PineScript intake → adapters → tournament (specs already drafted in `reports/strategy_arena/*_spec/`).

### PHASE 5 — Live-readiness *(GATED — P2-11/12, deferred; only after Phases 2–3 + a clean paper-validation window)*
Kite un-gating, EOD PnL reconciliation, live-equity drawdown kill switch, credential rotation/purge, options/derivatives layer. Requires explicit human sign-off; the governance lock is lifted deliberately, never by accident.

---

## Part 4 — The complete canonical backlog

### 4.1 Exact Next 20 Tasks *(authoritative order — from the ledger; status updated for today)*
| # | Label | Task | Status now |
|---:|---|---|---|
| 1 | DO_NOW | Verify GitHub Actions passes after reliability patch | ✅ done (green daily, verified via gh) |
| 2 | DO_NOW | Prove diagnostic Pool A fallback can't become a real signal | → T2.2 |
| 3 | DO_NOW | 3:20 stale-signal pre-execution validator (Pool A/B/HMM/regime/dash) | validator exists in CI; harden+test → T2.2 |
| 4 | DO_NOW | Fix `test_vault_logic.py` safely | ✅ vault tests passing |
| 5 | DO_NOW | Close data-freshness warnings (HMM/Pool B/full-system) | → T2.5 |
| 6 | DO_NOW | Close corporate-action/data-integrity checklist | → T2.5 |
| 7 | DO_NOW | Old Pool A delisted/symbol-change OOS evidence | → Phase 3 |
| 8 | DO_NOW | Verify dashboard source-of-truth labels/totals | → T2.4 |
| 9 | AFTER_HMM | Build HMM retrain wrapper (separate branch) | → Phase 3 |
| 10 | AFTER_HMM | Confirm recovery-probation stays blocked while HMM=RISK_OFF | → Phase 3 |
| 11 | AFTER_V0_7 | Disposition Full System v0.7 (archive or clean rerun) | → Phase 3 |
| 12 | AFTER_V0_7 | Keep V0.8 locked shadow-only | governance standing rule |
| 13 | AFTER_V0_7 | Child-order execution ledger cost proof | → Phase 3 |
| 14 | AFTER_V0_7 | Pool B `A_BASELINE` vs `B_RECOVERY_TREND` certification | → Phase 3 |
| 15 | AFTER_V0_7 | Strategy Health rolling + cost/freshness demotion rules | → Phase 3 |
| 16 | LATER | Sector-level Pool B activation safeguards | → Phase 4 |
| 17 | LATER | Network Momentum / MST sector map | → Phase 4 |
| 18 | LATER | Risk-adjusted multi-horizon + abnormal-volume experiments | → Phase 4 |
| 19 | LATER | Valuation / deep-value context pipeline | → Phase 4 |
| 20 | ARCHIVE | Keep Supertrend-main / options-pricing / market-making / quantum / autonomous-live-LLM OUT | do-not-build |

### 4.2 Remaining P0 (production/safety blockers) — 18
P0-01 GH workflow verify ✅ · P0-02 diagnostic-not-tradable proof · P0-03 vault tests ✅ · P0-04 stale-signal validator · P0-05 data-freshness closure · P0-06 corporate-action checklist · P0-07 Old Pool A survivorship evidence · P0-08 HMM review (shadow-blocked) · P0-09 v0.7 disposition · P0-10 v0.8 lock ✅ · P0-11 Pool B cert · P0-12 Pool B chain refresh · P0-13 dashboard/accounting sync · P0-14 turnover/cost ledger upgrade · P0-15 roadmap reconciliation (this doc) · P0-16 Strategy Health rolling rules · P0-17 promotion/live routing (BLOCKED by lock) · P0-18 handoff (done).

### 4.3 Remaining P1 (research/engineering) — 19
Network Momentum/MST · sector-level Pool B · GARCH-lite vol features · fractional Kelly (capped) · Reverse-DCF/valuation · abnormal-volume continuation · multi-horizon momentum ranking · Trade-Reasoning Journal · Visual Research Dashboard · Price-Action Structure Engine · OHLCV tokenizer · Pattern Lab (Ross Hook / Gap / Smash Day) · AutoResearch Quant Lab · Agent Research Committee · dashboard whitelisted runner · Qlib benchmark · external cockpit studies.

### 4.4 Remaining P2 (useful, not urgent) — 14
VWAP/intraday timing · GARCH vol dashboard · Diffusion-Map regime · Ising/phase-transition orderliness · path signatures/recurrence/HHT/multifractal · macro/Buffett valuation overlay · FinBERT India news sentiment · social/narrative monitor · delivery-volume/institutional data · PIT fundamentals pipeline · **broker/live safety design (deferred)** · **live kill-switch/reconciliation design (deferred)** · agent skill library · external-repo intake watchlist.

### 4.5 The original 39-feature backlog *(`quant_sniper_master_backlog.md`)*
- **Phase A – AI/Alpha (10):** HMM regime engine · Grid/Sector multi-brain · Delivery% Z-score · Walk-forward optimization · Feature-importance (SHAP) telemetry · Earnings-calendar blacklist · Global macro proxies · FII/DII flow · SMOTE crash data · Sentiment module.
- **Phase B – Risk/Portfolio (8):** Kelly sizing · Dynamic ATR multipliers · Portfolio heat/correlation cap · Trailing stop @ +1.5R · **Max-drawdown killswitch** *(now implemented, opt-in)* · Beta-hedging (NIFTY puts) · VaR calculator · Slippage/friction Monte Carlo.
- **Phase C – Execution/Broker (9):** Options/derivatives layer · Kite integration · Upstox fallback · Async order execution · Limit-vs-market routing · EOD PnL reconciliation · Automated rollover · Telegram/Discord webhooks · paper/live master toggle *(exists)*.
- **Phase D – Dashboard UI (8):** Live equity curve · AI probability heatmap · Manual override/"liquidate now" · Strategy tear-sheet PDF · Tax (STCG) export · Dark/light mode · Mobile-responsive · Pool B buy-and-hold control group.
- **Phase E – Advanced (4):** Tick-level order-book imbalance · Dividend-yield adjustments · Sector-rotation tracker · Pairs trading / stat-arb.

### 4.6 Research Paper Pipeline *(smallest-falsifiable-experiment each)*
Turnover vs edge (P0) · Beyond Fama-French short-term signals (P1) · Volatility is path-dependent (P1) · Network Momentum (P1) · Deep Value (P1) · Path signatures (P2) · Micro-Price/LOB (P2) · Jump-diffusion stat-arb (P2) · VWAP/abnormal-volume pack (P1/P2).

### 4.7 Strategy Garage — engines & promotion rules
Old Pool A Champion (`CERTIFIED_ARCHIVE_REFERENCE_ONLY`) · C466 Challenger (`RESEARCH_ONLY`) · Pool B Recovery (`WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS`) · Defensive Sleeve (`ACTIVE_RISK_SLEEVE`) · Low-Vol Sector Rotation (`WATCH`, PIT-blocked) · HMM (`SHADOW_ONLY`) · Strategy Health Monitor (`RESEARCH_GOVERNANCE`) · v0.8 Simple Core Router (`SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`). **Rule:** nothing displays as ACTIVE or gets execution authority until its central-checklist blockers clear.

### 4.8 Feature-registry snapshot & do-not-build
- 120 features: **48 existing · 34 partial · 33 missing · 4 future · 1 shadow-eligible** → **72 to build/finish** (23 P0 · 19 P1 · 36 P2 · 42 P3). Categories: technical 33 · portfolio_risk 27 · execution_state 18 · ai_ml 12 · agent_observability 12 · fundamental 8 · macro 6 · sentiment 4.
- **ARCHIVE/REJECT (do not spend energy):** Supertrend-as-main · Black-Scholes/options pricing (until an options module starts) · market-making/AMM/CEX-DEX · quantum pricing · **autonomous live LLM trading (REJECT — violates safety architecture)** · copying live-execution authority from AI-Trader/TradingAgents.

---

## Part 5 — Sequencing & principles
- **Order:** finish **Phase 1** (today) → grind the **Phase 2 DO_NOW cluster** (tests-in-CI, stale-signal/diagnostic proofs, state-store, dashboard truth, freshness) → **Phase 3** governance blockers one at a time → **Phase 4** research modules → **Phase 5** only when gated criteria are met.
- **Principles:** safe-by-default · research/shadow-first · never enable live or mutate runtime JSON without an explicit ask · small code-only commits (no state/reports/secrets) · verify with `py_compile` + tests + dry-run · **commit only when you ask.**
- **Git hygiene (ledger rule):** never `git add .`/`-A`; stage source/docs/tests explicitly; keep `reports/`, runtime JSON, logs, caches, model binaries out of commits.

*Living doc — update as tasks close. Canonical status lives in `feature_registry.json` + `MASTER_REMAINING_TASKS_LEDGER.md`.*
