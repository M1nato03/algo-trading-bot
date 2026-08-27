# Strategy Inventory

Static audit. No code was modified and no backtest was run. Every claim below is
either quoted from source or verified by reading the file named beside it.

**Audited:** 341 Python modules — 128 at the repo root, 191 in `research/`,
20 in `archive/`, 2 in `scripts/`.

**Date:** 2026-08-27.

---

## 0. The three numbers that matter

**1. Only 20 of 341 modules are reachable from the daily orchestrator.**
Computed by walking the import graph from every entry point in
`.github/workflows/` (there are exactly five Python entry points across three
workflows). 321 modules are unreachable.

**2. `paper_trader.py` is not one of them.** The momentum-rotation engine with
the 63-day rebalance — the thing most people would describe as "Pool A" — is
invoked by no workflow. It is dead relative to the daily bot, yet it is the
engine that wrote the two ETF positions currently sitting in `paper_trades.json`.

**3. The live Pool A is `archive/pool_a_daily_scanner_api.py`** — an XGBoost
20-calendar-day swing strategy on a hardcoded 51-name list, with **no regime
gate at all**, whose recorded held-out ROC-AUC is **0.5259**. It lives in
`archive/`, is on the critical path of the only daily job, and `.gitignore`
carries a special un-ignore rule to keep its model file tracked.

**Simultaneously-eligible generators, live system:** 1 in BULL, 2 in BEAR.
**Simultaneously-eligible generators, candidate set:** 8 in BULL, 8 in BEAR.
See §5. The routing problem is real for the candidate set and does not yet
exist in the live system.

---

## 1. Summary table — every module by bucket

Buckets are as defined in the audit brief. `wired` means reachable from
`.github/workflows/`. A local `.bat` is not wired.

### 1.1 GENERATORS — wired (2)

| path | lineage | status | one-line | executes? |
|---|---|---|---|---|
| `pool_b_scanner.py` | dip_buyer | **HEAD** | BEAR-only 3-tranche dip buyer, 78-name snapshot | Paper; execution router monkey-patched to no-op in CI |
| `archive/pool_a_daily_scanner_api.py` | pool_a_xgb | **HEAD** | XGBoost P(profit in 20 bars) > 0.60, 51 hardcoded names | **No** — advisory sheet only |

### 1.2 GENERATORS — unwired, root (30)

| path | lineage | status | one-line |
|---|---|---|---|
| `momentum_rotation_v7_n200.py` | momentum_rotation | **HEAD (branch A)** | Monthly top-6 momentum, ~169 NIFTY-200 names, BULL-only |
| `momentum_rotation_v5.py` | momentum_rotation | **HEAD (branch B)** | v4 + risk-parity + reversal exclusion + 15% trail |
| `momentum_rotation_v5_ml.py` | momentum_rotation | HEAD (branch C) | v4 + "ML predictive sniper" |
| `momentum_rotation_v6.py` | momentum_rotation | SUPERSEDED by v7 | Pure v4 logic, walk-forward validated |
| `momentum_rotation_v4.py` | momentum_rotation | SUPERSEDED by v5/v6/v7 | 44 names, top 6, inverse-vol |
| `momentum_rotation_v3.py` | momentum_rotation | SUPERSEDED by v4 | |
| `momentum_rotation_v2.py` | momentum_rotation | SUPERSEDED by v4 | 15 names, top 4 |
| `momentum_rotation.py` | momentum_rotation | SUPERSEDED by v2 | original |
| `momentum_rotation_5stock.py` | momentum_rotation | SUPERSEDED | 5-name variant |
| `momentum_15stock_v1.py` | momentum_rotation | SUPERSEDED | 15-name variant |
| `momentum_rotation_v4_wf.py` | momentum_rotation | SUPERSEDED by v6 | walk-forward harness for v4 |
| `momentum_walkforward_proxy.py` | momentum_rotation | STANDALONE (harness) | proxy walk-forward |
| `momentum_frequencies.py` | momentum_rotation | STANDALONE (study) | rebalance-frequency sweep |
| `mean_reversion_final_v2.py` | mean_reversion | **HEAD** | RSI(14) cross-up 40 → RSI>55 / 5% SL / 15d, 6 names |
| `mean_reversion_final.py` | mean_reversion | SUPERSEDED by final_v2 | |
| `mean_reversion_v3.py` | mean_reversion | SUPERSEDED | |
| `mean_reversion_v2.py` | mean_reversion | SUPERSEDED | |
| `mean_reversion_v1.py` | mean_reversion | SUPERSEDED | 10 names |
| `mean_reversion_walkforward.py` | mean_reversion | STANDALONE (validation of HEAD) | 3-period walk-forward |
| `bear_dip_buyer_v3.py` | dip_buyer | SUPERSEDED by `pool_b_scanner.py` | −15/−25/−35% tranches, 20% stop |
| `bear_dip_buyer.py` | dip_buyer | SUPERSEDED by v3 | same, earlier |
| `bear_gold_debt.py` | bear_defensive | **HEAD** | BEAR → rotate to gold/debt ETFs |
| `bear_defensive_rotation.py` | bear_defensive | SUPERSEDED by bear_gold_debt | BEAR → 4 defensive ETFs equal-weight |
| `reliance_v3.py` | reliance_single | **HEAD** | single-stock RELIANCE strategy |
| `reliance_regime.py` | reliance_single | SUPERSEDED | |
| `reliance_sma_volume.py` | reliance_single | SUPERSEDED | |
| `reliance_clean.py` | reliance_single | SUPERSEDED | |
| `sma_crossover_multi.py` | sma_crossover | **HEAD** | multi-symbol SMA crossover |
| `sma_crossover.py` | sma_crossover | SUPERSEDED by multi | |
| `rsi_strategy.py` | rsi_simple | **HEAD** | plain RSI strategy |
| `tcs_rsi_strategy.py` | rsi_simple | STANDALONE | single-stock TCS RSI |
| `combined_portfolio.py` | combined | SUPERSEDED by dynamic | momentum + dip-buyer blend |
| `dynamic_combined_portfolio.py` | combined | **HEAD** | dynamic allocation between engines |
| `paper_trader.py` | momentum_live | **STANDALONE, unwired** | 63-day momentum re-rank + BEAR gold/debt rotation |
| `paper_trader_dry.py` | momentum_live | SUPERSEDED / dry variant | |

### 1.3 GENERATORS — unwired, research/ (12)

| path (under `research/`) | lineage | status | one-line |
|---|---|---|---|
| `strategy_adapter_price_action_breakout_52w.py` | breakout_52w | **HEAD** | Close > prior 252d high, 2× volume, above SMA50/200 |
| `breakout_shadow_tracker.py` | breakout_52w | SUPERSEDED (proximity variant) | close ≥ 0.98 × 252d high; the only daily-run scanner here |
| `breakout_robustness_experiment.py` | breakout_52w | STANDALONE (540-cell grid) | the grid the live champion was selected from |
| `price_action_breakout_experiment.py` | breakout_52w | SUPERSEDED | Variants A–F |
| `supertrend_arena_adapter_v2.py` | supertrend | **HEAD** | Supertrend bearish→bullish flip, 6 parameter sets |
| `supertrend_strategy_experiment.py` | supertrend | SUPERSEDED by v2 | Variants A–J |
| `macd_sma200_arena_adapter.py` | macd | **HEAD** | MACD cross filtered by stock and/or NIFTY SMA200 |
| `multifactor_momentum_experiment.py` | multifactor | **HEAD** | 0–10 composite of breakout + supertrend features |
| `low_vol_sector_rotation_rebalance_experiment.py` | sector_rotation | **HEAD** | top-3 low-vol sectors × top-3 momentum names |
| `sector_rotation_relative_strength_experiment.py` | sector_rotation | SUPERSEDED by low_vol | earlier sector-RS rotation |
| `pool_b_production_historical_simulator.py` | dip_buyer | MIRROR of `pool_b_scanner.py` | research replica, not a separate strategy |
| `llm_shadow_book.py` | llm | **STANDALONE** | Gemini allocates 100 pts across 25 names + CASH |

### 1.4 GATE (24)

Root: `quality_filter.py` (ROE>15%, D/E<0.5, OCF/NP>0.70, 5Y EPS CAGR>0) ·
`news_filter.py` (sector news veto via Gemini, 3+ negative headlines) ·
`fundamental_filter.py` · `sentiment_filter.py` · `gemini_risk_filter.py` ·
`pool_b_swing_low_guard.py` · `state_validator.py` · `anomaly_detector.py` ·
`dynamic_universe.py` · `universe_sync.py`

`research/`: `pre_execution_stale_signal_validator.py` (**wired**, CI stage 6) ·
`data_freshness_guard.py` (**wired**) · `defensive_cash_allocation_experiment.py` ·
`market_regime_critic_agent.py` · `sector_breadth_diagnostics.py` ·
`hmm_regime_detector_experiment.py` · `hmm_state_posture_calibration.py` ·
`hmm_bull_confirmation_tuning_experiment.py` · `hmm_current_posture_refresh.py` ·
`corporate_action_data_guard.py` · `fundamental_scorecard.py` /`_v2.py` ·
`valuation_reverse_dcf_mvp.py` · `breakout_review_agent.py` ·
`universe_shortlist_builder.py` · `strategy_interaction_arena_v0_1.py` ·
`price_action_52w_variant_family_router.py`

`archive/`: `shadow_risk_logger.py` (**disarmed** — logs `BLOCK_NEW_BUY` as
telemetry, never vetoes)

### 1.5 SIZER / EXIT (14)

`archive/risk_manager.py` (**wired** — ATR-stop sizer used by live Pool A) ·
`research/pool_b_exit_experiment.py` · `pool_b_exit_robustness.py` ·
`pool_b_exit_shadow_tracker.py` · `pool_b_swing_low_stop_experiment.py` ·
`pool_b_swing_low_shadow_review.py` · `price_action_52w_position_sizing_study.py` ·
`price_action_52w_concentration_reduction_study.py` ·
`price_action_52w_risk_overlay_experiment.py` · `breakout_shadow_position_tracker.py` ·
`breakout_trade_plan_generator.py` · `v0_8_simple_core_shadow_baseline.py` (**wired**) ·
`portfolio_simulation_engine.py` · `supertrend_v2_capacity_frontier.py`

### 1.6 REJECTED — built, tested, failed

| module | result | window |
|---|---|---|
| `mean_reversion_walkforward.py` (family HEAD's validation) | **0/3 periods beat NIFTY**; avg return +1.89%, **avg Sharpe −2.29** | 2015-18 / 2019-21 / 2022-24 |
| `momentum_rotation_v5.py` | 2.07% vs 5.63%, 41.38% vs 60.80%, 14.66% vs 23.29% → **0/3** | same 3 periods |
| `momentum_rotation_v6.py` (pure v4) | 2.07%, 70.15%, 15.35% vs 5.63/60.80/23.29 → **1/3** | same |
| `momentum_rotation_v7_n200.py` | −20.59%, 54.93%, 70.88% vs 29.39/60.80/23.29 → **1/3**; avg 35.07%, **Sharpe −0.45** | same |
| `bear_defensive_rotation.py` | −7.21%, +2.54%, +1.10% → **0/3**; average **−1.19%** | same |
| `bear_gold_debt.py` | −5.78%, +10.13%, +12.63% → **0/3**; average +5.66% | same |
| `mean_reversion_v1/v2/v3/final/final_v2` | 8.91 / 1.72 / 1.49 / 11.25 / 13.16% vs **NIFTY 30.42%** → all lose | OOS block |
| `archive/xgboost_model_trainer.py` | **ROC-AUC 0.5259**, sentiment weight **0.0%**, top feature `Sector` | 60,887 rows, 5-fold date-blocked |
| `archive/xgboost_tuner.py` | best CV **ROC-AUC 0.5372** | train to 2025-04-03, OOS reserved |
| `archive/realistic_backtester.py` | win 46.84%, avg +0.44%, **median trade −1.05%**, friction ₹402,560 ≈ net PnL ₹369,294 | OOS 2025-04-04 → 2026-03-12, 935 trades |
| `archive/walk_forward_engine.py` + `_portfolio_sim.py` | win 50.67%, avg +0.90%, **losing 2018/2019/2022/2026** | 2017–2026, 965 trades |
| `research/price_action_52w_router_c_true_oos_recertification.py` | `ROUTER_C_TRUE_OOS_FAILED` — **but zero eligible observation days existed** | freeze 2026-06-19 |
| `research/price_action_52w_post_variant_router_recertification.py` | Router B `BLOCKED_CONCENTRATION` at **74.13%** top-5 P&L concentration | PA52 evidence set |
| `research/supertrend_standalone_retention_recertification.py` | Supertrend as exit overlay: **BLOCK on OOS and walk-forward** | PA52 common-capital ledger |

### 1.7 INFRASTRUCTURE

~250 modules. Root: dashboards (`dashboard.py`, `dashboard_v2.py`,
`dashboard_v3.py`, `dashboard_server.py`, `quant_dashboard.py`), data
(`data_pipeline_extended.py`, `fundamental_fetcher.py`, `ipo_scraper.py`,
`download_nifty500_cache.py`, `ticker_mapper.py`, `sector_map.py`), model
training (`ml_model_train.py`, `xgb_model_train.py`, `rf_optuna_tuner.py`,
`xgb_optuna_tuner.py`, `ml_grid_search.py`, `threshold_optimizer.py`,
`ml_threshold_optimizer.py`, `ipo_model_trainer.py`, `xgb_data_prep.py`,
`ml_data_prep.py`), execution/notify (`execution_router.py`, `kite_executor.py`,
`notifier.py`, `telegram_alert.py`, `live_costs.py`), ops (`health_check.py`,
`daily_updater.py`, `promote_pending.py`, `run_ledger.py`, `setup_scheduler.py`),
and 20 `test_*.py`. `research/`: ~130 across PIT/universe reconstruction, Old
Pool A replay, V0.8 governance certification, arena registry, PA52 validation
harnesses, cost ledgers and data-integrity audits. `archive/`: 15 data/plot/
scrape utilities.

---

## 2. Detailed generator table — the candidate set

Only HEADs and STANDALONEs. Full detail; superseded versions omitted.

### 2.1 `pool_b_scanner.py` — dip_buyer HEAD — **WIRED**

| field | value |
|---|---|
| eligibility | **BEAR only.** `NIFTY close < its 200-SMA`. In BULL the scanner suppresses all entries and only checks exits on open positions. |
| entry | 3 tranches. T1 `close ≤ SMA200 × 0.95` with **RSI bypassed** (`RSI_T1 = 999`); T2 `close ≤ SMA200 × 0.90 AND RSI(14) < 40`; T3 `close ≤ SMA200 × 0.85 AND RSI(14) < 35`. |
| exit | 28% hard stop from weighted-average entry, **or** 2 consecutive closes above the stock's own SMA200. Exit mode selectable: `baseline` / `recovery_trend` / `hybrid_partial`. |
| universe | `approved_universe.json` — **78 names**. Live it also tries an HTTP NIFTY-200 fetch; in any offline replay it falls back to the 78-name snapshot. |
| capital | ₹5,00,000 total. ₹4,50,000 standard + ₹50,000 emergency vault reserved for T3 only. **8 concurrent slots**, ₹56,250 per slot. T1/T2 split the slot 50/50; T3 draws the vault. Min trade ₹5,000. |
| executes | Paper. CI monkey-patches the execution router to a no-op before import. |
| validated | Ancestor `bear_dip_buyer` was walk-forward tested; **the live loosened thresholds have no held-out result of their own.** Research mirror is scoped `CURRENT_UNIVERSE_DERIVED WATCH` pending PIT/survivorship evidence. |

### 2.2 `archive/pool_a_daily_scanner_api.py` — pool_a_xgb HEAD — **WIRED, critical**

| field | value |
|---|---|
| eligibility | **NONE.** Verified: zero references to `regime_manager`, `master_regime`, `is_bull`, or `is_bear`. It fires in every market condition. |
| entry | **One condition:** `XGBoost predict_proba[:,1] > 0.60`. Label semantics: P(3×ATR take-profit hit before 2×ATR stop within 20 trading rows). Everything else is plumbing (`entry_price>0`, `atr>0`, `shares>0`, free slots). |
| exit | Priority order: `low ≤ entry − 2×ATR14` → STOP_LOSS; `high ≥ entry + 3×ATR14` → TAKE_PROFIT; `days_held ≥ 20` → TIME_EXIT. |
| universe | **51 hardcoded `.NS` symbols** (verified count), frozen in source. `fetch_nifty50_universe()` exists, has a 3-tier fallback, and is **never called**. |
| capital | `paper_trades.json`. **10 open positions max.** Sizing risks 10% of equity at a 2×ATR stop, capped at 10% of capital per trade — the cap binds. |
| executes | **No.** Writes `archive/pool_a_daily_trade_sheet.json` and returns `trade_allowed: False`, `paper_execution_allowed: False`, `contains_executable_orders: False`, `requires_human_review: True`. |
| validated | **ROC-AUC 0.5259** held out; tuner CV 0.5372; ledger median trade **−1.05%** with friction ≈ net P&L. **The deployed configuration — flat 0.60, no regime, 51 names, calendar-day exit — has never been backtested.** |

### 2.3 `momentum_rotation_v7_n200.py` — momentum_rotation HEAD (branch A)

Eligibility **BULL only** (`NIFTY > SMA200 → invest, else 100% cash`). Entry:
monthly rebalance, first trading day, rank by 12-month trailing return (252
bars), hold **top 6**, inverse-vol weighted, **max 2 per sector**. Exit: replaced
at next rebalance, or all-cash on regime flip. Universe ~169 NIFTY-200
large-caps. ₹5,00,000, 0.1% commission. Never executed. **1/3 walk-forward
periods beat NIFTY; average Sharpe −0.45.** Docstring carries an explicit
survivorship-bias warning: the universe is 2024 membership applied back to 2013.

### 2.4 `momentum_rotation_v5.py` — momentum_rotation HEAD (branch B)

Same core as v4 plus: true risk-parity with a 30% per-name cap; reversal
exclusion (skip 1-month return > 25%); **15% trailing stop**. Walk-forward over
the same 3 periods. **0/3 beat NIFTY.** This is a genuine divergence from v7, not
a predecessor — see §3.

### 2.5 `mean_reversion_final_v2.py` — mean_reversion HEAD

Eligibility: `NIFTY > SMA200` **AND** 20-day NIFTY return within ±8% — i.e.
BULL-but-not-trending. Entry `RSI(14) crosses up through 40`. Exit `RSI > 55` or
5% stop or 15-day time exit. Universe **6 hand-picked range-bound names**
(POWERGRID, HDFCBANK, BRITANNIA, MARUTI, HINDUNILVR, NESTLEIND). 50% per
position, max 2 concurrent. **OOS 13.16% vs NIFTY 30.42%; walk-forward 0/3,
average Sharpe −2.29.**

### 2.6 `bear_gold_debt.py` — bear_defensive HEAD

Eligibility **BEAR only**. Rotates capital into gold/debt ETFs; sells all on
BULL. **0/3 beat NIFTY**, average +5.66%. This is the engine that wrote the
`GOLDBEES` / `EBBETF0430` positions now in `paper_trades.json` — see §6.

### 2.7 `research/strategy_adapter_price_action_breakout_52w.py` — breakout_52w HEAD

Eligibility **none**. Entry `Close > prior 252-day high` AND `Volume ≥ 2× 20-day
average` AND `Close > SMA50` AND `Close > SMA200`; fill at next close. Exit
`close ≤ entry − 2×ATR14`, or 30 bars without ever printing `entry + 1×ATR`.
₹10,00,000, ₹50,000 per trade, **no concurrency cap in this file**. Never
executed. Validation: **OOS status WATCH, not PASS**; post-sizing max drawdown
−30.40%; top-5-symbol P&L concentration 57.01%. A headline **975.16%** appears in
sibling files and **the same repo says it is not comparable** to anything.

### 2.8 `research/supertrend_arena_adapter_v2.py` — supertrend HEAD

Eligibility none. Entry: Supertrend flips bearish→bullish. Exit: flips back.
**No stop, no target, no time exit.** ₹10,00,000, ₹50,000 notional, **max 20
concurrent**. `ST_14_3` is the only strategy in the entire audit with **OOS PASS
and walk-forward PASS** — and it is used only as a capacity reference, never
promoted. `ST_7_3` is WATCH.

### 2.9 `research/macd_sma200_arena_adapter.py` — macd HEAD

Five entry variants; E4/E5 require `NIFTY > NIFTY SMA200`, E1–E3 only the stock
above its own SMA200. Four exits (MACD bearish cross / close < SMA200 / either /
3×ATR trail). Registered **"eligible but unranked"**, aggregate OOS **WATCH**,
2022 **−2.41%**. Noted elsewhere as the only genuine diversifier in the book
(correlation 0.02–0.16 against the others).

### 2.10 `research/low_vol_sector_rotation_rebalance_experiment.py` — sector_rotation HEAD

Ranks sectors by a weighted momentum score minus volatility and drawdown terms,
drops the top-30% most volatile, takes top 3 sectors × top 3 names. No
per-position exit — full rebalance replacement. PIT sector membership only proven
from 2022-04-01, so the honest window is 2022-04-01 → 2026-04-30.

### 2.11 `research/multifactor_momentum_experiment.py` — multifactor HEAD

0–10 composite of breakout and Supertrend features; fires at score ≥ 8 (≥ 9 for
one variant). Exit: 45- or 60-bar time stop plus `entry − 2×ATR`. Overlaps both
parent families by construction. No held-out validation.

### 2.12 `research/llm_shadow_book.py` — llm STANDALONE

Gemini allocates 100 points across 25 names plus CASH; fail-closed to 100% cash
on any parse error. Marked to market 21 trading days later **at matched
exposure**. Ships with an equal-weight 12-1 momentum control and a random
negative control. **Pre-registered: no verdict may be read before 125 decisions
per arm.** This is the only module in the repo with a pre-registered stopping
rule.

### 2.13 `paper_trader.py` — momentum_live STANDALONE, **unwired**

63-trading-day throttled momentum re-rank on `approved_universe.json`, sector
capped, with a BEAR branch that rotates to gold/debt. Contains a real Pool A risk
pass (per-position stop, drawdown kill switch, manual halt) that is **off by
default** — no-op unless `POOL_A_STOP_PCT` / `MAX_DRAWDOWN_PCT` /
`TRADING_HALTED` is set. **Invoked by no workflow.**

---

## 3. Suspected duplicates — on logic alone

**D1. `bear_dip_buyer` / `bear_dip_buyer_v3` and the live `pool_b_scanner` are
the same strategy.** Identical shape: BEAR-only gate, 3-tranche DCA below
SMA200, RSI cascade per tranche, exit on recovery above SMA200 or a hard stop.
The live version loosened every threshold — T1 −5% vs −15%, T2 −10% vs −25%,
T3 −15% vs −35%, stop 28% vs 20%, and T1's RSI condition removed entirely
(`RSI_T1 = 999`). **The walk-forward evidence attaches to the tight thresholds;
the live system runs the loose ones.**

**D2. Four modules buy the same 252-day breakout.** `breakout_shadow_tracker`
(`close ≥ 0.98 × 252d high`, vol > 1.5×) and `price_action_breakout_experiment`
Variant A (identical, minus the SMA50>SMA200 stack) will fire on the same symbol
on the same day nearly always. `strategy_adapter_price_action_breakout_52w`
(`close >` the high, vol ≥ 2×) is the stricter sibling. And
`breakout_robustness_experiment` **contains all three as grid cells**. These are
one strategy counted four times.

**D3. `multifactor_momentum_experiment` overlaps both breakout and Supertrend by
construction** — its own docstring says it composites their features.

**D4. `supertrend_arena_adapter_v2` and `supertrend_strategy_experiment`** share
the same entry rule and overlapping parameter sets (10/3 in both).

**D5. `macd_sma200_arena_adapter` E1/E5 vs the breakout family.** Both demand
`close > SMA200` and both express "upside momentum in an uptrend"; they will
co-fire often.

**D6. `sector_rotation_relative_strength_experiment` and
`low_vol_sector_rotation_rebalance_experiment`** are the same top-3-sectors ×
top-3-stocks construction; the second is a rebalance-cadence study of the first.

**D7. `momentum_rotation_v7` and `paper_trader.py`'s `execute_momentum`** are the
same idea at different cadences — 12-month trailing return, sector cap, top-N,
regime-gated to BULL. v7 rebalances monthly; `paper_trader` every 63 trading
days.

**D8. `research/pool_b_production_historical_simulator` is an explicit mirror of
`pool_b_scanner.py`**, by its own docstring. Not a separate strategy; do not
count it as an arm.

**The one genuine non-overlap:** every breakout/MACD/Supertrend generator
requires price **above** its SMA200; the dip-buyer family requires price
**5–15% below** it. Those two families are close to mutually exclusive by
construction — which is exactly why the live system pairs them.

---

## 4. Lineages without a clear HEAD

**`momentum_rotation` has three live branches, not one HEAD.** v4 is the common
ancestor. Then:

- **v6** = pure v4, walk-forward validated (same logic, more evidence)
- **v5** = v4 **plus** risk-parity, reversal exclusion and a 15% trailing stop
- **v7** = v4 logic on a **much larger universe** (~169 vs ~44)
- **v5_ml** = v4 plus an ML overlay

v5 and v7 changed *different* things and neither supersedes the other. v7 is the
most recent by git date (tied with v5_ml, 2026-04-22) and scores best on average
return, so I list it as branch A HEAD — but **v5 is a genuinely separate
hypothesis, not a predecessor.** If you shadow-run one, run both.

---

## 5. Regime eligibility overlap — candidate set only

Regimes the codebase actually defines. The production regime is binary, from
`regime_manager.py`: **BULL** = NIFTY close > its 200-SMA, **BEAR** = below.
`research/` additionally defines HMM states (`RISK_OFF`, `BULL_TREND`,
`BEAR_CORRECTION`, `NEUTRAL`, vol-split variants) but **no wired module consumes
them** — they are shadow-only.

### 5.1 Live system (wired generators only)

| generator | BULL | BEAR |
|---|:--:|:--:|
| `pool_b_scanner.py` | — | ✅ |
| `archive/pool_a_daily_scanner_api.py` | ✅ | ✅ |
| **simultaneously eligible** | **1** | **2** |

### 5.2 Candidate set (HEADs + STANDALONEs, wired and unwired)

| generator | eligibility rule | BULL | BEAR |
|---|---|:--:|:--:|
| `pool_b_scanner` | NIFTY < SMA200 | — | ✅ |
| `pool_a_daily_scanner_api` | none | ✅ | ✅ |
| `momentum_rotation_v7_n200` | NIFTY > SMA200 | ✅ | — |
| `momentum_rotation_v5` | NIFTY > SMA200 | ✅ | — |
| `mean_reversion_final_v2` | NIFTY > SMA200 **and** \|20d ret\| ≤ 8% | ✅ | — |
| `bear_gold_debt` | NIFTY < SMA200 | — | ✅ |
| `strategy_adapter_price_action_breakout_52w` | none | ✅ | ✅ |
| `supertrend_arena_adapter_v2` | none | ✅ | ✅ |
| `macd_sma200_arena_adapter` | E4/E5 need NIFTY > SMA200; E1–E3 none | ✅ | ✅ (E1–E3) |
| `low_vol_sector_rotation_rebalance_experiment` | none | ✅ | ✅ |
| `multifactor_momentum_experiment` | none | ✅ | ✅ |
| `llm_shadow_book` | none | ✅ | ✅ |
| `dynamic_combined_portfolio` | allocates between engines | ✅ | ✅ |
| `paper_trader` (unwired) | BULL momentum / BEAR gold-debt | ✅ | ✅ |
| **simultaneously eligible** | | **13** | **11** |

**Answer to the question this table exists for: 13 in BULL and 11 in BEAR.**
That is far above the "three or more" threshold, so routing is a real problem for
the candidate set.

But the honest qualifier is in §5.1: **in the system that actually runs, it is 1
and 2.** The routing problem is entirely prospective. It becomes real the moment
any of the eleven unwired candidates is promoted — and eight of them have **no
regime gate at all**, so they would all fire together in both regimes.

**The structural observation:** every generator with a regime gate is
BULL-exclusive or BEAR-exclusive, and the regime rule alone separates them
cleanly. Every generator *without* a gate is a breakout/trend follower that would
overlap with everything. So the routing problem is not "which of my many
strategies fits this regime" — it is "eight ungated trend-followers that are
variants of each other would all fire at once."

---

## 6. Flags — blunt

**F1. `archive/` misrepresents production.** The live Pool A generator, its
sizer (`archive/risk_manager.py`) and its model (`archive/xgboost_meta_classifier.json`)
all live in a directory named `archive`. Exactly one line of live code imports
from it (`scripts/run_daily_paper_bot_ci.py:214`).

**F2. Pool A has no regime gate, but was validated with one.** The backtester
that trained the deployed model used 0.60–0.80 in bull and **0.75 in bear**. The
live scanner uses a flat 0.60 in all conditions. The average entry threshold in
the validating ledger was 0.72.

**F3. "20-day" is calendar days, not trading days.** `days_held` is computed as
a date subtraction (verified, line 554); `HOLD_DAYS = 20`. The model was trained
on a 20-**trading**-row horizon. The live exit truncates the modelled horizon by
roughly 30%.

**F4. The universe named "Nifty 50" is 51 hardcoded symbols; the one named
`NIFTY_200_STOCKS` is 169** (verified in three separate files). Both are static
current membership applied to historical backtests — survivorship bias, in files
that have no PIT audit attached.

**F5. `breakout_shadow_tracker.py` line 69 advertises what it does not do.**
The banner reads `"Config ID 466 (252D Breakout, 1.5x Vol, SMA50/200, ATR
Exits)"`. Line 135 tests `close >= 0.98 * high_252d` — a **proximity** test, not
a breakout — and the module evaluates no exits at all, only writing stop levels
to CSV.

**F6. The live champion was selected from a grid with no portfolio model.**
`breakout_robustness_experiment.py:583` still carries
`TODO: Run full time-synchronized portfolio equity curve only for top 10
configurations`. Configs 466 and 514 were picked on trade-level statistics from
540 cells with no concurrency or capital constraint.

**F7. Cross-strategy state contamination.** `paper_trades.json` — the state file
the live Pool A scanner sizes against — currently holds `GOLDBEES` and
`EBBETF0430`, both tagged `"strategy": "BEAR_ETF"`, written by `paper_trader.py`,
which no workflow runs. Pool A reports another engine's ETFs as its own open
positions and issues TIME_EXIT sells against them. Cash in that file is **₹543**
while the scanner sizes against ~₹500,000 of equity.

**F8. Almost nothing beats buy-and-hold out of sample.** Across every recorded
walk-forward in the repo: mean reversion 0/3, momentum v5 0/3, v6 1/3, v7 1/3,
bear defensive 0/3, bear gold-debt 0/3. The single OOS **PASS** in the whole
audit is `ST_14_3` (Supertrend 14/3), and it was never promoted.

**F9. The research pipeline produces deferral, not rejection.** Its verdict
vocabulary is `WATCH` / `PRELIMINARY_WATCH` / `BLOCK` / `FAILED-for-lack-of-data`.
Nothing reaches PASS-with-promotion, and nothing is ever killed. `Router C` is
labelled `FAILED` when in fact **zero eligible observation days existed** — an
inconclusive test that reads as a measured rejection.

**F10. Undocumented lineages.** All five `mean_reversion_*` strategy files have
**no module docstring at all**. All four `reliance_*` files likewise.
`bear_dip_buyer_v3.py`'s docstring still says `bear_dip_buyer.py`.
`momentum_rotation_v5_ml.py` carries v4's docstring verbatim — "CHANGES FROM
v2 → v4" — while claiming an ML sniper in its title.

**F11. Impact cost is hardcoded to zero.**
`research/broker_fee_config_order_intent_ledger.py` sets `impact_cost = 0.0`
flagged `ASSUMPTION_ONLY`. Every net-P&L figure in `research/` inherits it.

**F12. SCOPE GAP — `E:/Python/quant_panel` is not in this repo and is imported
by it.** `research/arena_correlation.py:20` sets `QP = r"E:/Python/quant_panel"`
and reads `px.parquet` and `arena_trades/*.csv` from there. That directory exists
and contains `arena_engines.py`, `arena_book.py`, `combined_system.py`,
`certify_hmm_overlay.py`, `breakout_alpha_probe.py`. **Some numbers quoted inside
`research/` were produced there. This inventory is incomplete without auditing
it.**

---

## 7. Proposed common strategy interface — proposal only, nothing built

The goal is registering a new strategy without rewiring. Minimum surface:

```
class Strategy(Protocol):
    name: str                  # stable id, used in ledgers and the registry
    lineage: str               # family, so versions are never double-counted
    version: str

    def required_inputs(self) -> InputSpec:
        """Declared, not discovered. Which bars, what history depth, which
        auxiliary series (index, sector map, fundamentals). The registry
        refuses to run a strategy whose inputs are stale or missing, instead
        of the strategy silently returning nothing."""

    def eligibility(self, market_state: MarketState) -> Eligibility:
        """Pure function of market state -> ELIGIBLE / INELIGIBLE / reason.
        MUST NOT look at the universe or produce signals. This is what makes
        a router possible: the router can ask every strategy whether it wants
        to be live today without running any of them."""

    def generate(self, asof: date, universe: Universe) -> list[Signal]:
        """Signals only: symbol, direction, conviction, and the entry/exit
        rule references. NO position sizing, NO capital assumptions."""

    def capital_needs(self) -> CapitalSpec:
        """Declared: max concurrent positions, notional per position or a
        weighting scheme, whether it needs a reserved pool (Pool B's vault),
        and whether it can share a pool with others."""
```

Two design points that matter more than the signatures:

- **`eligibility` must be separable from `generate`.** Today eligibility is
  buried inside each scanner (Pool B returns early in BULL; v7 goes to cash).
  A router cannot ask "who wants to trade today" without that split.
- **`capital_needs` must be declared, not implied.** Right now Pool B's 8 slots
  and ₹50,000 vault are constants inside the scanner, and PA52 has no
  concurrency cap at all. Any shared-pool router needs these stated.

**Least work to conform:** `research/strategy_adapter_price_action_breakout_52w.py`
and `supertrend_arena_adapter_v2.py` — both already expose a
`build_symbol_trades`-style pure function, already declare capital constants, and
are already imported unchanged by their own validation harnesses. That is the
shape the interface should copy.

**Most work:** `pool_b_scanner.py` (2,497 lines with eligibility, signal
generation, sizing, exits, broker sidecars and alerting fused into `run_scan`)
and `archive/pool_a_daily_scanner_api.py` (a Flask blueprint whose "strategy" is
inseparable from its yfinance download and its sheet-writing). Both would need
their decision logic extracted before they could be registered.

---

## 8. Candidate generator set for Phase 2

HEADs and STANDALONEs only, duplicates collapsed. **13 arms.**

| # | generator | lineage | regime | wired |
|---|---|---|---|:--:|
| 1 | `pool_b_scanner.py` | dip_buyer | BEAR | ✅ |
| 2 | `archive/pool_a_daily_scanner_api.py` | pool_a_xgb | any | ✅ |
| 3 | `momentum_rotation_v7_n200.py` | momentum_rotation (A) | BULL | — |
| 4 | `momentum_rotation_v5.py` | momentum_rotation (B) | BULL | — |
| 5 | `mean_reversion_final_v2.py` | mean_reversion | BULL, low-trend | — |
| 6 | `bear_gold_debt.py` | bear_defensive | BEAR | — |
| 7 | `research/strategy_adapter_price_action_breakout_52w.py` | breakout_52w | any | — |
| 8 | `research/supertrend_arena_adapter_v2.py` | supertrend | any | — |
| 9 | `research/macd_sma200_arena_adapter.py` | macd | any | — |
| 10 | `research/low_vol_sector_rotation_rebalance_experiment.py` | sector_rotation | any | — |
| 11 | `research/multifactor_momentum_experiment.py` | multifactor | any | — |
| 12 | `research/llm_shadow_book.py` | llm | any | — |
| 13 | `paper_trader.py` | momentum_live | BULL/BEAR split | — |

Excluded as duplicates rather than arms: all superseded versions,
`research/pool_b_production_historical_simulator.py` (declared mirror of #1),
`breakout_shadow_tracker.py` and `price_action_breakout_experiment.py` (grid
cells of #7), `sector_rotation_relative_strength_experiment.py` (predecessor of
#10), `supertrend_strategy_experiment.py` (predecessor of #8),
`dynamic_combined_portfolio.py` (an allocator over #3 and #1, not an arm).

**Caveat for Phase 2:** #11 is a composite of #7 and #8 by construction, and #13
overlaps #3. If the shadow run treats all 13 as independent, the overlap
measurement will be dominated by these known-by-construction pairs. Consider
running #1–#10 and #12 as the primary set.

---

## 9. Strategy tally

Kept per the standing instruction: with ~56 realised outcomes in the labelled
panel, the number of things tried against that data determines how much to
discount whatever survives. Two counts, tracked separately.

**Modules that exist (strategy variants written): 44**
30 root generators + 12 research generators + 2 wired. Collapsed by lineage:
**13 distinct strategy families.**

**Results that exist (measured against outcome data): 45+**
31 `results_*.txt` files at the repo root · 4 archive validation artifacts
(horizon scan, tuner CV, realistic backtester ledger, walk-forward portfolio sim)
· 10+ research recertification artifacts (PA52 OOS/robustness/delayed-close/
post-sizing, Supertrend retention, MACD registration, Router B/C, pool_b
survivorship audits).

**Not included above:** the separate time-machine work on the Pool B ranking
model — 10 levers plus roughly 60 measured arms — and anything produced in
`E:/Python/quant_panel`. A complete multiplicity count needs both.

**The honest reading:** something on the order of 100 measured attempts against
one NIFTY history, of which exactly one (`ST_14_3`) reached a clean OOS PASS and
it was never promoted. Any future survivor should be discounted against that
denominator, not against the handful of tests run in its own session.
