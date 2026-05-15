# Quant Sniper v8 System Audit

Date: 2026-05-11

Scope: Stabilization pass only. This audit documents the current runnable system and known state files without redesigning strategies.

## Main Runnable Entry Points

| File | Role | Notes |
|---|---|---|
| `paper_trader.py` | Pool A legacy momentum / ML-ranked paper trader | Reads `approved_universe.json`, uses regime detection, updates `paper_trades.json`, routes orders through `execution_router.route_dummy_order`. Sentiment vetoes are shadow-only and do not block trades. |
| `pool_b_scanner.py` | Pool B bear-market dip-buying scanner | Reads/writes `dip_buyer_trades.json`, exports `dip_buyer_status.json`, uses `master_regime.json`, and routes paper orders through `execution_router`. |
| `master_moc_pipeline.py` | Market-on-close ML execution pipeline | Runs late-session scoring and updates `paper_trades.json`. Uses model/scaler/feature artifacts if present. |
| `archive/pool_a_daily_scanner_api.py` | New Pool A XGBoost 20-day daily scanner/API | Generates `archive/pool_a_daily_trade_sheet.json`; evaluates exits and buy candidates but does not mutate `paper_trades.json`. |
| `regime_manager.py` | Single source of market regime truth | Maintains `master_regime.json` using Nifty 200-SMA logic and confirmation counters. |
| `state_validator.py` | State consistency validation | Validates Pool A/Pool B state before trading and writes timestamped validation reports. |
| `execution_router.py` | Order-routing shim | Always dummy-logs orders. Live broker routing is now blocked unless `TRADING_MODE=live` and `LIVE_TRADING_ENABLED=true`. |
| `kite_executor.py` | Zerodha Kite broker hook | Lazy-authenticated broker wrapper. Defaults to simulation unless live mode is explicitly armed. |
| `dashboard_v2.py` | Streamlit operational dashboard | Reads JSON state/status/report files. It is read-only by default; snapshot writes require `DASHBOARD_WRITE_SNAPSHOT=true`. |
| `quant_dashboard.py` | Presentation dashboard | Streamlit + Plotly dashboard for walk-forward outputs and shadow NLP logs. |
| `health_check.py` | Smoke-test validator | Checks dependencies, folders, JSON state, env loading, and safe imports. Does not place trades. |

## Important Support Files

| File | Role |
|---|---|
| `runtime_utils.py` | Shared UTF-8 setup, safe JSON loading/writing, logger helper, and dry-run/live-mode gates. |
| `sector_map.py` | Central sector map and sector cap configuration. |
| `pool_b_history.py` | Pool B history/equity helpers used by the scanner/dashboard. |
| `sentiment_engine.py` | NLP risk analyst. Intended for shadow-mode risk annotations, not execution vetoes. |
| `universe_sync.py` | Reconciles official Nifty 50 constituents with `approved_universe.json`. |
| `promote_pending.py` | Validates pending symbols and promotes them into `approved_universe.json`. |
| `fundamental_scorecard_v2.py` | Sector-relative quality scorer for breakout research. |
| `market_regime_critic_agent.py` | Diagnostic agent that independently evaluates regime via breadth & NIFTY trends. |

## Archive / Experimental Area

The `archive/` folder contains research, feature engineering, walk-forward, scraper, plotting, and XGBoost training scripts. These are useful and should not be deleted, but most are not daily live entry points.

Examples:

- XGBoost matrix/training/backtest: `archive/xgboost_fusion_matrix.py`, `archive/xgboost_model_trainer.py`, `archive/realistic_backtester.py`, `archive/xgboost_tuner.py`
- Walk-forward stack: `archive/build_master_dataset.py`, `archive/walk_forward_engine.py`, `archive/walk_forward_portfolio_sim.py`, `archive/plot_benchmark.py`
- Data/scraper engines: `archive/screener_scraper.py`, `archive/angel_one_engine.py`, `archive/build_universe_metadata.py`
- NLP/shadow tooling: `archive/shadow_risk_logger.py`, `archive/finbert_historical_scorer.py`

Root-level strategy experiments such as `momentum_rotation_*`, `mean_reversion_*`, `bear_dip_buyer_v*`, and single-stock backtests appear historical/experimental unless called by the workflow.

## Strategy Research Dossiers

Research dossiers summarize evidence for strategy candidates without changing production behavior.

| Dossier | Status | Notes |
|---|---|---|
| `docs/strategy_dossiers/CONFIG_466_BREAKOUT_DOSSIER.md` | Research / shadow / paper-only candidate | Config 466 breakout signal is strong, but production readiness is explicitly `No`; regime-filtered variants need further validation. |

## JSON State Files

| File | Purpose |
|---|---|
| `paper_trades.json` | Pool A portfolio state. |
| `paper_trades.json.bak` | Pool A backup state. |
| `dip_buyer_trades.json` | Pool B portfolio state. |
| `dip_buyer_trades.json.bak` | Pool B backup state. |
| `dip_buyer_status.json` | Pool B dashboard export. |
| `master_regime.json` | Current market regime cache. |
| `equity_history.json` | Dashboard equity snapshots. |
| `monthly_report.json` | Monthly summary output. |
| `fear_greed.json` | Risk/sentiment dashboard input. |
| `dummy_broker_logs.json` | Local paper/dummy order log. |
| `pool_b_history.json` | Pool B historical equity/trade data. |
| `pool_b_analytics.json` | Pool B analytics export. |
| `archive/pool_a_daily_trade_sheet.json` | New Pool A XGBoost scanner output. |
| `archive/shadow_risk_log.json` | Shadow-mode NLP risk decisions. |
| `approved_universe.json` | Strategy-approved universe. |
| `pending_universe.json` | Newly detected live constituents pending validation. |

`runtime_utils.safe_load_json()` and `safe_write_json()` now provide missing-file defaults, corrupt-file backups, UTF-8 JSON handling, and atomic writes for the patched active paths.

## Pool B Current Behavior

Pool B is a bear-market dip-buying engine.

- Regime gate: if the master regime is `BULL`, Pool B does not open new positions, but it still checks exits on existing positions.
- Universe: loads `approved_universe.json`, normalizing tickers to Yahoo `.NS` form.
- Entry logic in bear regime:
  - T1: price <= 200-SMA * 0.95. RSI bypass.
  - T2: price <= 200-SMA * 0.90 and RSI < 40.
  - T3: price <= 200-SMA * 0.85 and RSI < 35.
- Capital structure:
  - Total Pool B capital: INR 500,000.
  - Standard capital: INR 450,000 for T1/T2.
  - Emergency vault: INR 50,000 for T3 rescue entries.
  - Max positions: 8.
- Exit logic:
  - Sell when the stock closes above its own 200-SMA for 2 consecutive days.
  - Or sell if a 28% stop-loss from weighted average entry is hit.
- This pass did not change Pool B strategy rules.

## Pool B Candidate Ordering and Slot Allocation

Previous behavior:

- `load_universe()` fetched the live NSE Nifty 200 CSV. That list is effectively symbol ordered.
- `process_entries()` scanned every symbol and collected eligible candidates, but then executed `prospective_buys` in the same universe order.
- Because T1 new entries consume finite slots, earlier alphabetic symbols could fill the book before deeper discounts later in the list were considered.

Current behavior:

- The scanner still preserves the same T1/T2/T3 eligibility thresholds.
- It now scans all symbols first, filters obvious invalid placeholders such as symbols starting with `DUMMY`, and collects eligible candidate actions.
- Candidates are ranked before execution:
  - T3 before T2 before T1.
  - For the same tranche, deeper discount below SMA200 ranks higher.
  - For similar discount, lower RSI ranks higher.
  - Symbol is only the final deterministic tie-breaker.
- Slot count is defined as unique open tickers in `dip_buyer_trades.json["positions"]`, not trade-history rows.
- `pool_b_history.py` now reconciles stale `OPEN` history records that are no longer present in live Pool B positions as `CLOSED_UNKNOWN`, preventing analytics from reporting more open positions than the actual slot book.
- `POOL_B_DRY_RUN=true` runs the full scan against an in-memory portfolio copy and skips JSON state writes, dummy broker logs, analytics rebuilds, and Telegram action alerts.

## Pool B Slot and Tranche Semantics

- **Slot Definition**: A "slot" represents a unique ticker with an open position.
- **Max Positions**: The limit of 8 (MAX_POSITIONS) refers strictly to unique open tickers.
- **Tranche Progression**:
    - **T2/T3 additions**: When a ticker is already open, T2 or T3 signals should be considered even if all 8 unique slots are occupied. Adding a tranche to an existing ticker does NOT consume a new slot.
    - **New T1 entries**: A ticker not already in the portfolio can only trigger a T1 entry if the number of unique open tickers is less than MAX_POSITIONS.
- **Capital Constraints**:
    - T1 and T2 share the **SLOT_BUDGET** (INR 56,250). T1 is intended to use roughly 50% of this budget, leaving the remainder for T2 average-down.
    - T3 is funded EXCLUSIVELY from the **Emergency Vault** (INR 50,000) and does not count against the SLOT_BUDGET.
    - All trades (T1, T2, T3) must satisfy cash availability and result in at least **1 share** being purchasable at the current market price.
- **Priority**: T3 (Rescue) > T2 (Avg Down) > T1 (New Entry).

## Pool B Exit Rule Experiment

- A read-only experiment harness now lives at `research/pool_b_exit_experiment.py`.
- Run it with:
  - `python research/pool_b_exit_experiment.py`
- It compares three exit variants against the currently open Pool B positions:
  - **Variant A - Current Baseline**: mirrors current production behavior from `pool_b_scanner.py`: 28% close-based stop-loss from weighted average entry, then exit after `EXIT_DAYS_ABOVE` consecutive closes above SMA200.
  - **Variant B - Recovery Trend Mode**: marks the first close above SMA200 as recovery, then holds until SMA200 breakdown or a 3x ATR trailing stop.
  - **Variant C - Hybrid Partial Exit**: sells 50% on first SMA200 recovery when share quantity allows, then manages the remainder with the same recovery/trailing logic as Variant B.
- Outputs are written under `reports/pool_b_exit_experiments/`:
  - `pool_b_exit_experiment_summary.csv`
  - `pool_b_exit_experiment_trades.csv`
  - `pool_b_exit_experiment_report.md`
- This is research-only. Production Pool B exit behavior in `process_exits()` has not been changed.
- Mode 1 covers "Current Open Position Replay".
- Mode 2 covers a historical sample approximation of Pool B entries and exit variants. Run it with:
  - `python research/pool_b_exit_experiment.py --mode historical --max-symbols 50`
- Historical Mode 2 writes:
  - `reports/pool_b_exit_experiments/pool_b_exit_historical_summary.csv`
  - `reports/pool_b_exit_experiments/pool_b_exit_historical_trades.csv`
  - `reports/pool_b_exit_experiments/pool_b_exit_historical_report.md`
- Historical Mode 2 assumptions:
  - Uses `approved_universe.json`, capped by `--max-symbols`.
  - Uses yfinance adjusted daily candles.
  - Uses signal-day close fills to match the current paper scanner's close-based behavior.
  - Approximates T1/T2/T3 capital with fixed notionals and does not model portfolio-level slot/cash contention or Emergency Vault accounting.
- It is for exit-rule comparison only, not deployable PnL certification.

## Pool B Exit Shadow Trial

- A standalone shadow tracker has been implemented to evaluate how current open Pool B positions would be handled by the three exit variants today.
- Run it with:
  - `python research/pool_b_exit_shadow_tracker.py`
- It is strictly read-only for production trading state and does NOT mutate actual trades, dummy logs, or Telegram alerts.
- It writes daily snapshots to:
  - `reports/pool_b_exit_experiments/pool_b_exit_shadow_today.csv`
  - `reports/pool_b_exit_experiments/pool_b_exit_shadow_history.csv`
  - `reports/pool_b_exit_experiments/pool_b_exit_shadow_report.md`
- The `history` CSV appends new rows each time it is run (once per day) to allow longitudinal tracking of recommendations.

## Breakout Strategy Research Pipeline

- A full standalone shadow tracking pipeline for Price Action Breakouts (Config 466) has been implemented in the `research/` directory.
- It is strictly read-only for production trading state and operates independently of Pool A and Pool B.
- See `BREAKOUT_PIPELINE_STATUS.md` for a full overview of the rules, scripts, tracking artifacts, the Fundamental Scorecard MVP integration, and daily runner commands.
- See `RESEARCH_PAPER_PIPELINE.md` for the framework used to translate quant literature into practical system upgrades.
- See `RESEARCH_INDEX.md` for the prioritized list of academic papers mapped to system actions.

## System Architecture

- See `MULTI_MODEL_ARCHITECTURE.md` for the comprehensive definition of model families, their interactions, and the system-wide execution roadmap.
- See `VALUATION_MODEL_DESIGN.md` for the MVP design of the Reverse DCF valuation filter layer.
- See `CORPORATE_ACTION_DATA_GUARD_DESIGN.md` for the Corporate Action & Data Integrity Guard — now fully integrated into the daily pre-flight chain (Step 1 of 9). It runs as a research-only audit via `research/corporate_action_data_guard.py` and does NOT affect production Pool A/B execution. Guard states are surfaced in the Research Lab tab of `dashboard_v2.py` and recorded in the breakout review journal.
- See `AI_AGENT_ARCHITECTURE.md` for the overarching philosophy, safety boundaries, current agents (like the Breakout Review Agent), and future agent roadmap.
- See `UNIVERSE_EXPANSION_REVIEW_DESIGN.md` for the Universe Tier System (A/B/C/D), sector/theme mapping, inclusion checks, and phased expansion plan. The current universe (78 symbols, `approved_universe.json`) is under review for thematic gaps in defence, railways, EMS, EV supply chain, and capital goods. No universe changes are live — next step is `research/universe_coverage_audit.py`.
- See `POOL_B_SECTOR_ACTIVATION_DESIGN.md` for the sector-level Pool B activation design — requires minimum 5 Tier A/B symbols per sector from the expanded universe before activation can be safely enabled.

## Pool B Exit Mode Configuration

- `pool_b_scanner.py` supports a configurable exit mode via environment variable `POOL_B_EXIT_MODE`.
- **Default: `baseline`** — when the variable is unset or set to `baseline`, the scanner uses the original production exit logic (28% stop-loss + 2 consecutive closes above SMA200). This is byte-for-byte identical to the pre-configuration behavior.
- Available modes:
  - `baseline` — original production logic (default).
  - `recovery_trend` — marks recovery on first close above SMA200, then holds until SMA200 breakdown or 3×ATR trailing stop.
  - `hybrid_partial` — sells 50% of shares on first SMA200 recovery (when shares ≥ 2), then trails remainder with ATR stop.
- If an invalid value is set, the scanner logs a warning and falls back to `baseline`.
- New position state fields (`recovered_above_sma`, `recovery_date`, `highest_close_since_recovery`, `trailing_stop`, `partial_exit_done`, `exit_mode`) are only written when a non-baseline mode is active and `POOL_B_DRY_RUN` is not set.
- Dry-run test commands:
  ```
  $env:TRADING_MODE="paper"
  $env:LIVE_TRADING_ENABLED="false"
  $env:POOL_B_DRY_RUN="true"
  $env:POOL_B_EXIT_MODE="baseline"
  python pool_b_scanner.py
  $env:POOL_B_EXIT_MODE="recovery_trend"
  python pool_b_scanner.py
  $env:POOL_B_EXIT_MODE="hybrid_partial"
  python pool_b_scanner.py
  ```
- **WARNING**: `baseline` remains the default. Do not switch to `recovery_trend` or `hybrid_partial` in production until the shadow trial period is complete.

## Runtime Dependencies

Core runtime dependencies are captured in `requirements.txt`. The important packages currently used across active/research scripts include:

- Data/ML: `pandas`, `numpy`, `yfinance`, `scikit-learn`, `xgboost`, `joblib`, `pyarrow`, `openpyxl`
- Dashboard/API: `streamlit`, `plotly`, `flask`, `flask-cors`
- Market/data integrations: `requests`, `beautifulsoup4`, `kiteconnect`, `smartapi-python`, `pyotp`
- NLP/social/research: `google-generativeai`, `transformers`, `torch`, `praw`, `telethon`, `feedparser`
- Backtesting/research: `backtrader`, `optuna`, `matplotlib`

## Environment And Safety

- `.env.example` now documents placeholder keys only.
- `.env` and `*.env` are ignored.
- `.env` has been removed from Git tracking and should remain local-only.
- Existing tracked `__pycache__/*.pyc` artifacts have been removed from Git tracking; `.gitignore` prevents future cache tracking.
- Live broker execution is disabled by default.
- Live routing requires both:
  - `TRADING_MODE=live`
  - `LIVE_TRADING_ENABLED=true`
- In default `TRADING_MODE=paper`, `execution_router.py` only writes to `dummy_broker_logs.json`.
- Secrets should not be printed. `kite_executor.py` no longer prints API key previews.

## Safe Run Order

Use this order for the current paper-mode system:

1. `python health_check.py`
2. `python paper_trader.py`
3. `python pool_b_scanner.py`
4. `python -c "from archive.pool_a_daily_scanner_api import run_daily_scanner; run_daily_scanner()"`
5. `streamlit run dashboard_v2.py`

`health_check.py` is read-only for trading and does not place orders. `paper_trader.py` and `pool_b_scanner.py` are paper-mode execution scripts and can mutate local JSON state files and dummy broker logs.

Dashboard safety note:

- `dashboard_v2.py` is read-only by default for trading state.
- It reads existing `equity_history.json` snapshots for charts.
- It does not write a new dashboard equity snapshot unless `DASHBOARD_WRITE_SNAPSHOT=true` is set intentionally before launch.
- Leave `DASHBOARD_WRITE_SNAPSHOT=false` or unset for normal viewing.

## Current Paper Mode Behavior

- `execution_router.route_dummy_order()` always logs to `dummy_broker_logs.json`.
- It does not call `KiteBroker.place_order()` unless `runtime_utils.live_trading_enabled()` returns true.
- `KiteBroker.place_order()` also has its own safety check and returns a simulated order id when live mode is not armed.
- Therefore a broker order requires both `TRADING_MODE=live` and `LIVE_TRADING_ENABLED=true`.

## Runtime Notes

Smoke test run on 2026-05-11:

- `python health_check.py`: passed. Warnings only:
  - `flask-cors` optional integration missing.
  - `pyotp` optional Angel One integration missing.
  - Broker/API env vars such as Kite and Angel One are unset.
- `python paper_trader.py`: passed in paper mode. State validator reported healthy Pool A and Pool B state. Cached regime was `BEAR`; Pool A remained in Gold/Debt rotation with no live broker route.
- `python pool_b_scanner.py`: passed in paper mode. Cached regime was `BEAR`; the scanner opened 5 T1 paper entries and dummy-logged the orders. It also exported `dip_buyer_status.json` and rebuilt Pool B analytics.
- Pool B emitted Yahoo/yfinance warnings for `DUMMYVEDL1.NS` through `DUMMYVEDL4.NS`; these look like dummy or legacy symbols and should be cleaned from historical analytics inputs later, not during this strategy-stability pass.
- Pool B dashboard status showed 8/8 open slots, while analytics reported 9 open records. That mismatch should be investigated before Phase 2 because it may be history reconstruction noise or a stale dummy-position artifact.

Follow-up Pool B ordering pass on 2026-05-11:

- Alphabetical buying cause identified: candidate execution used universe order after collection.
- Ranking v1 added in `pool_b_scanner.py`.
- Invalid/dummy universe symbols are filtered before scanning.
- Open-count mismatch cause identified: stale `ASIANPAINT.NS` OPEN record in `pool_b_history.json` while `dip_buyer_trades.json` had no live ASIANPAINT position.
- Code fix added to reconcile stale history records on analytics rebuild.
- Existing analytics JSON was not regenerated in this pass because Python execution was blocked; the mismatch will be corrected by the next successful non-dry analytics rebuild.
- Python compile/smoke execution could not be rerun in this pass because local Python execution was blocked by the environment approval/usage gate. `git diff --check` passed for the touched Pool B files.

## Known Warnings

- The repo still has a large dirty working tree with many generated artifacts and older experimental files. This pass did not revert or delete unrelated changes.
- `.env.example` is safe to track, but it must be added explicitly during the next commit.
- Some archive/research scripts may still perform direct JSON I/O; active daily paths were prioritized.
- GitHub Actions and dashboard flows may generate ignored CSV/parquet/log/model files locally.

## Safe To Archive Later, Not Now

These appear historical or experimental, but should not be moved until after a separate references check:

- `momentum_rotation_*`
- `mean_reversion_*`
- `bear_dip_buyer_v*`
- `reliance_*`
- older one-off backtests and notebooks/scripts not referenced by workflows
- dummy/test symbols such as `DUMMYVEDL*` if confirmed unused by active state

## Obvious Remaining TODOs

- Some older research scripts may still use direct JSON reads/writes. The active paths were prioritized first.
- `dashboard_v2.py` has Pool A AI trade-sheet integration present in the working tree; verify visually in Streamlit before relying on it for morning execution.
- The archive contains many generated CSV/parquet/model artifacts. They are intentionally ignored going forward, but tracked files remain tracked by Git.
- A full import graph cleanup would be useful later, but was intentionally avoided in this stabilization pass.
