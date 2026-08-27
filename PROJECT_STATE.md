# PROJECT_STATE.md — `algo-trading-bot` Handoff / Audit

> **Read-only reconnaissance handoff.** No code was modified during this audit. Every claim is tagged **[OBS]** (observed directly in code/config/state) or **[INF]** (inferred from wiring/evidence). File references are `path:line`. Secret *values* are never printed anywhere in this document.

- **Repo:** `github.com/M1nato03/algo-trading-bot` (private), local checkout `E:/Python/python_youtube/project`
- **Branch:** `main`, tracking `origin/main` (clean except runtime state files + a few untracked research scripts)
- **Last commit:** `b3b4a65` on **2026-06-24** (audit performed 2026-07-30)
- **Audit method:** manual read of README/PROJECT_BRIEF/SYSTEM_AUDIT/roadmap/governance docs, both GitHub workflows, the CI orchestrator, `.env.example`, `approved_universe.json`, git history, plus 5 parallel read-only sub-audits (strategy, architecture, data/broker/credentials, tests, risk/loose-ends). All docs were treated as *claims to verify against code* — several turned out to be stale (see **§10 Doc-vs-Code discrepancies**).
- **One-line summary:** A self-hosted, cloud-automated **paper-trading** research system for Indian (NSE) cash equities, deliberately locked to **shadow-only** by its own governance. Live-broker execution exists in code but is double-gated off and unreachable in the current state. Sophisticated research layer; narrow slice actually runs daily.

---

## ⚠️ 0. URGENT — Committed credentials (act before anything else)

Two secret-bearing files are **tracked in git and pushed to GitHub**, despite being listed in `.gitignore`. `.gitignore` does **not** untrack files already committed, and `SYSTEM_AUDIT.md:229`'s claim that "`.env` has been removed from Git tracking" is **false as of current `HEAD`**. Values were **not** read; only tracking metadata was inspected.

| File | Evidence [OBS] | Risk |
|---|---|---|
| **`.env`** | `git ls-files` lists it; `HEAD` blob `3e9c084`, 677 bytes; last touched in commit `5f9a68a "Deploy V2 Random Forest Champion to production"`. A safe count shows **all 8 assignments populated** (not placeholders). | Live API credentials in history + on GitHub |
| **`quant_sniper_telegram.session`** | `HEAD` blob `63f943d`, 28,672 bytes; present across commits incl. `537fe7a "chore: repository hygiene…"`. It is a **Telethon (SQLite) authentication session** for a real Telegram account. | **Account takeover** — worse than an API key |

**Secrets present in `.env`** (key names only — values REDACTED, never inspected): `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USERNAME`. (No `KITE_*`/`ANGEL_*`/`SMARTAPI_*` are present — brokers are unconfigured.)

**Recommended remediation (do this regardless of the rest of the audit):**
1. **Rotate/revoke every credential** above: regenerate the Gemini key, the Telegram bot token, the Telegram API app (api_id/hash), and the Reddit client secret. **Terminate the Telegram session** (Telegram → Settings → Devices → log out the session) — the `.session` file authorizes that account until revoked.
2. `git rm --cached .env quant_sniper_telegram.session` → commit → and **purge from history** with `git filter-repo` (or BFG) → force-push. All existing clones remain compromised until keys are rotated, so step 1 is the real fix.
3. Confirm `.gitignore:6-7` (`.env`, `*.env`) and `:47-48` (`*.session*`) stay in place. No secrets are hardcoded in source — all reads go through `os.environ`/`load_dotenv` [OBS], so once rotated and untracked the exposure is closed.

*(There is no other credential exposure: a broad regex sweep for inline keys/tokens across `*.py/*.json/*.yml/*.bat/*.md` found none [OBS].)*

---

## 1. What this trades

**[OBS] Instrument class:** Indian **cash equities** (spot stocks), no derivatives/options/futures.

- **Universe:** `approved_universe.json` — **78 symbols**, 77 NSE (`.NS`) + 1 BSE (`532714.BO`), large/mid-cap (RELIANCE, HDFCBANK, INFY, TCS, ADANIENT, …).
- **Benchmark / regime index:** NIFTY 50 (`^NSEI`) — `regime_manager.py:67` `BENCHMARK = "^NSEI"`.
- **The only ETFs** appear in the Pool-A **defensive** branch: `GOLDBEES.NS` (gold) + `EBBETF0430.NS` (Bharat Bond 2030 debt) — `paper_trader.py:538-545` `GOLD_DEBT_ALLOC = {"GOLDBEES":0.70,"EBBETF0430":0.30}`.
- **Market segment:** NSE main board (README:8 "continuously scans the NSE (Indian Stock Market)").

**[OBS] Time horizon:** daily-bar swing/position trading — **not intraday**.
- Signals use daily candles everywhere (`regime_manager.py:351` `period="18mo"` no interval ⇒ daily; `archive/pool_a_daily_scanner_api.py:238` `interval="1d"`; `pool_b_scanner.py:503` `period="18mo"`). Intraday bars (`1m..15m`) are used **only** for dashboard mark-to-market, never for signals (`pool_b_scanner.py:635-651`).
- Cadence: Pool A momentum rebalances on a **63-trading-day** throttle (`paper_trader.py:242`); Pool A XGBoost scanner holds up to **20 days** (`archive/pool_a_daily_scanner_api.py:62` `HOLD_DAYS=20`); Pool B accumulates over weeks/months.
- Run time: **15:20 IST, weekdays** (cron `50 9 * * 1-5` = 09:50 UTC, `trading_bot.yml:6`).

**Money:** 100% simulated. `TRADING_MODE=paper`, `LIVE_TRADING_ENABLED=false` are hardcoded at the workflow and CI-wrapper level (`trading_bot.yml:18-19,62-63`; `run_daily_paper_bot_ci.py:66-68`).

---

## 2. The strategy

The system is a **dual-pool** design gated by a market-regime switch. **Important:** production Pool A currently only *advises* (shadow), and the AI/quality/LLM filters advertised in the README are **not in any execution path** (see §10).

### 2.1 Market regime — `regime_manager.py` (single source of truth) [OBS]
- Rule: `^NSEI` last close vs its **200-day SMA** (`:68` `SMA_PERIOD=200`; `:230` `above_sma = last_close > sma200`; `:233` `"BULL" if above_sma else "BEAR"`).
- Flip needs **2 consecutive confirming closes** (`:73` `CONFIRMATION_DAYS=2`; `:256-266`); a 0.01% dead-band holds the current regime near the line (`:79` `SMA_BOUNDARY_PCT=0.0001`).
- Cache `master_regime.json`, valid only if stamped today **and** ≥15:20 IST (`:143`); stale warning after 3 days (`:82`). Fail-**safe** default = BULL on fetch error (`:88`, `:392-406`).
- **Current live state [OBS]:** `master_regime.json` = **BEAR** (NIFTY 24319.3 vs SMA200 24783.09, −1.87%, `confirmation_count: 56`).

### 2.2 Pool A — PRODUCTION path: XGBoost daily scanner (SHADOW / non-mutating) [OBS]
`archive/pool_a_daily_scanner_api.py::run_daily_scanner` — this is what the CI job runs for Pool A.
- **Universe/timeframe:** NIFTY 50, daily, `LOOKBACK_PERIOD="2y"` (`:62`).
- **Entry:** XGBoost `xgboost_meta_classifier.json` (16 features incl. `Sector`); buy when `probability > 0.60` (`:64` `BUY_THRESHOLD=0.60`), fill free slots up to `MAX_OPEN_POSITIONS=10` (`:63`), ranked by probability.
- **Exit:** `STOP_LOSS` at `entry − 2·ATR`; `TAKE_PROFIT` at `entry + 3·ATR`; `TIME_EXIT` at `HOLD_DAYS=20` (`:67-68`, `:574-582`).
- **Sizing:** ATR-risk model, `TRADE_RISK_PCT=0.10` (`:66`; via `archive/risk_manager.py:70-84`).
- **Critical caveat:** it **does not trade** — output is a candidate sheet only: `"trade_allowed": False … "trade_sheet_type": "SCANNER_CANDIDATES_ONLY" … "contains_executable_orders": False` (`:730-736`). It writes `archive/pool_a_daily_trade_sheet.json`, never `paper_trades.json`.

### 2.3 Pool A — LEGACY executor: momentum + gold/debt (`paper_trader.py`, NOT in CI) [OBS/INF]
The *mutating* Pool A engine. Wired only to a **local Windows Task Scheduler** path, not GitHub Actions (see §3).
- **Capital:** `CAPITAL=500000` (`:33`).
- **BULL entry:** 252-day momentum `Close[-1]/Close[-252]-1` (`:220`), ranked desc; sector cap 2 (`:252-259`); RF ML veto `rf_champion_v2.joblib`+`scaler_v2.joblib`, buy if `prob_buy ≥ dynamic threshold` (`:417`); take **top 6** (`:41` `TOP_N=6`, `:433`).
- **Dynamic ML threshold** by regime/vol (`:794-805`): VIX>20 → 0.69; BULL → 0.59; BEAR → 0.69; else 0.64.
- **Sizing:** inverse-vol × **Half-Kelly** `HALF_KELLY=0.3162` (`:39`, `:468-469`); fear/greed multiplier is currently hard-1.0 (`:27-28`).
- **BEAR:** dumps equities → **70% GOLDBEES / 30% EBBETF0430** rotation (`execute_gold_debt_rotation:637`; entry filters `:605-620`; ₹1,000 min trade). **[OBS] This produced the current frozen `paper_trades.json` (GOLDBEES/EBBETF, entry 2026-04-23, cash ₹543).**
- **Dead within this file:** an entire mean-reversion sleeve `MR_*` incl. a 5% stop (`:44-50`) is **defined but never referenced** — see §7.

### 2.4 Pool B — bear-market dip buyer (`pool_b_scanner.py`, LIVE / mutating) [OBS]
The **only pool that mutates paper state in CI.** Regime gate: BULL ⇒ idle (exits only); BEAR ⇒ full scan (`:2046-2068`).
- **Capital/slots:** `POOL_B_CAPITAL=500000` (`:166`), `STANDARD_CAPITAL=450000` (`:168`), `EMERGENCY_VAULT=50000` (`:167`, T3 only), `MAX_POSITIONS=8` (`:169`), `SLOT_BUDGET=56250` (`:171`), `MIN_TRADE_VALUE=5000` (`:173`).
- **Tranche entries** (below own 200-SMA; `check_tranche_conditions:751-770`): **T1** `close ≤ SMA200×0.95` (RSI bypassed); **T2** `≤0.90 AND RSI<40`; **T3** `≤0.85 AND RSI<35` (`:182-189`). RSI = Wilder via EWM `com=13` (`:526-534`).
- **Sizing:** T1 = 50% of slot budget ≈ ₹28,125 (`:192,781`); T2 = leftover slot budget (+small vault top-up); T3 = vault only, `min(vault, 25000)` per rescue (`:816`).
- **Ranking before fill:** T3 > T2 > T1, then deeper discount, then lower RSI, then symbol (`:866-873`). New T1 blocked when 8 slots full; T2/T3 exempt (`:1721`).
- **Exit — baseline (default):** 28% hard stop from weighted-avg entry (`:177` `STOP_LOSS_PCT=0.28`) **OR** 2 consecutive closes above own SMA200 (`:179` `EXIT_DAYS_ABOVE=2`, `:1319-1353`).
- **Exit — alternate modes** (`POOL_B_EXIT_MODE`, default `baseline`): `recovery_trend` (mark recovery, then 3×ATR trailing stop) and `hybrid_partial` (sell 50% on recovery, trail rest) — `:1356-1540`. **Warning in docs:** do not switch off `baseline` in production until shadow trial completes (`SYSTEM_AUDIT.md:213`).

### 2.5 Filters that are built but NOT wired to live trading [OBS]
- **Quality/fundamental:** `quality_filter.py` (ROE>15, D/E<0.5, OCF/NP>0.70, 5Y-EPS-CAGR>0; `:35-40`) writes `filtered_universe.json` which **no module reads** (dead-end). `fundamental_filter.py` ("Iron Gate": pledge<5, D/E<0.5, ROCE>15, 0<PEG<1.5, CFO>0) is the *only* fundamental gate that reaches production — and only because it **manually** rebuilds `approved_universe.json` offline from a local Screener.in Excel (`:81-83`). Nothing automates that refresh.
- **AI risk filter (Google Gemini):** `gemini_risk_filter.py` (`gemini-2.0-flash`, SEBI-ban/fraud/bankruptcy screen, fail-closed to `[]` on error) is **shadow-only and never called in production**. Both pools explicitly bypass it (`pool_b_scanner.py:1680` "Gemini Risk Filter disabled; executing without NLP veto"; `paper_trader.py:23,315`). Its only importer is `test_live_pipeline.py`. **← contradicts the README (§10).**
- **Breakout "Config 466"** (252-day-high breakout + 1.5× volume + SMA50>SMA200, 2×ATR stop / 3×ATR trail): research/shadow only, "decoupled from the production trading engine" (`BREAKOUT_PIPELINE_STATUS.md:5-19`).

---

## 3. Architecture

**[OBS] Style: a monolith of loosely-coupled Python scripts; the filesystem (JSON files) is the message bus.** No database, queue, service mesh, or long-running process. `regime_manager.py:4-5` is the designated hub ("All files … must import from this module").

- **Coupling:** shared JSON on disk written atomically (`runtime_utils.safe_write_json`, temp + `os.replace`, `:69-84`) and re-read downstream; plus direct function imports for tight paths (`regime_manager`, `state_validator`, `execution_router`, `runtime_utils`, `sector_map`, `notifier`). Exactly one subprocess boundary: the sentiment stage.
- **Two automation lanes (GitHub Actions):**
  1. **`trading_bot.yml`** (`50 9 * * 1-5`, 15:20 IST) → `python scripts/run_daily_paper_bot_ci.py` → 2 warning-only shadow monitors → commit-back of **only** `paper_trades.json dip_buyer_trades.json master_regime.json` (`:263`), guarded by an allowlist that fails the job if any other artifact is staged (`:270-279`).
  2. **`ml_accuracy_tracker.yml`** (`45 10 * * 1-5`, 16:15 IST) → `python model_accuracy_tracker.py` → commits `model_predictions/insights/health.json`.
- **The real daily pipeline** (`run_daily_paper_bot_ci.py:323-330`), 6 ordered stages, each PASS/WARN/FAIL to `daily_bot_ci_report.{json,md}`:
  1. Environment & safety (non-critical) — re-forces paper mode.
  2. Sentiment engine (non-critical) — subprocess `python sentiment_engine.py --run`, 25-min timeout; failure = WARN.
  3. **State validation (critical)** — `state_validator.validate_state_before_trading`.
  4. **Pool B scanner (critical)** — `pool_b_scanner.run_scan()`; mutates `dip_buyer_trades.json`.
  5. **Pool A XGBoost scanner (critical)** — advisory sheet only (§2.2); hard-fails if `archive/xgboost_meta_classifier.json` is missing (`:210-212`).
  6. **Pre-execution stale-signal validator (critical)** — `research/pre_execution_stale_signal_validator.run_validation`.
- **Boundaries:** two independent "pools" (A, B) + a shared regime/state/IO/router core + a large, deliberately non-mutating `research/` shadow layer.

**[OBS] Key asymmetry:** In CI, **Pool B mutates** state and is committed back; **Pool A is read-only** (scanner emits a sheet, never writes `paper_trades.json`). The execution router is additionally **monkey-patched to a no-op in CI** (`_disable_execution_router`, `run_daily_paper_bot_ci.py:181-206`) — even dummy order logging is suppressed during automation.

**[INF] Two execution lineages:**
- **CI / Linux lineage** — Pool A(XGBoost, committed model) + Pool B; the only lineage that survives a clean clone and runs daily.
- **Local / Windows lineage** — `paper_trader.py` (mutating Pool A momentum/gold-debt) + `master_moc_pipeline.py` (RF MOC), wired via `run_main_paper_daily.bat` + `setup_scheduler.py` Windows Task Scheduler. These import `msvcrt` (`execution_router.py:21`) and **cannot even import on the Linux CI runner** [OBS]. The repo self-documents this: `research/pool_a_activation_path_audit.py:428` "The GitHub workflow does not run `paper_trader.py`, the mutating paper executor."

---

## 4. Data & Broker

### 4.1 Data sources [OBS]
- **Primary market data:** **yfinance** (Yahoo) — `yf.download(...)` across the codebase; `.NS` symbols, `^NSEI`/`^CNXAUTO`/`^NSEBANK` indices.
- **Caches:** `data_cache/{SYMBOL}.csv` (cache-first, yfinance fallback); `download_nifty500_cache.py` (NIFTY 500, 2014-2024); `extended_data_cache/*.parquet` (macro, sector strength, ML features).
- **NSE scraping** (`data_pipeline_extended.py`): cookie'd `requests.Session` against nseindia.com with **5 rotating spoofed User-Agents** (`:50-56`) — bhavcopy + FII/DII (`/api/fiidiiTradeReact`). *Operational/ToS risk flag [INF].*
- **Other feeds:** NSE constituent CSVs (`universe_sync.py`, `pool_b_scanner.py:437`), Yahoo search API (`ticker_mapper.py`), news RSS via `feedparser`, screener.in via BeautifulSoup, chittorgarh IPO via Playwright, StockInsights AI, Reddit via `praw`, Telegram via `telethon`, FinBERT via HuggingFace.

### 4.2 Broker [OBS]
- **Zerodha Kite Connect** (`kiteconnect`) is the **only order path** — `kite_executor.py::KiteBroker.place_order`. **Angel One SmartAPI** (`archive/angel_one_engine.py`) is **data-only** and archived.
- **Order chain:** pools → `execution_router.route_dummy_order` (always logs `dummy_broker_logs.json` first, `:173`) → **gate** `live_trading_enabled()` → `kite_executor.place_order`.
- **The exact live gate** (`runtime_utils.py:93-98`): requires **both** `TRADING_MODE=="live"` **AND** `LIVE_TRADING_ENABLED ∈ {1,true,yes,confirm,confirmed}`. Re-checked at the executor (`kite_executor.py:130-133` → returns `"simulated_order_id_00000"` if not armed). **Double-gated.**
- **[INF] Can it trade live today? No.** All launchers force paper; no file sets `live`/`true` anywhere; `.env` has **no** `KITE_*` keys, so the executor falls to simulation even if flags were flipped; and `kiteconnect` is **not in `requirements-ci.txt`**, so it isn't even installed in automation. Arming live requires a deliberate 3-step act (both env flags + valid Kite key/token + install the SDK).

### 4.3 Credentials [OBS] — see §0 for the exposure
- Loaded from a gitignored (but **committed** — §0) `.env` via `load_dotenv` + `os.environ`. Full expected surface is in `.env.example` (Kite×3, Angel/SmartAPI×8, Telegram×4, Reddit×3, Gemini, StockInsights).
- Read sites: `GEMINI_API_KEY` (`gemini_risk_filter.py:22`, `sentiment_engine.py`, `news_filter.py:263`, `dashboard_v2.py:2821`); `KITE_*` (`kite_executor.py:40-42`); Telegram (`notifier.py:7-8`, `social_sentiment.py`); Reddit (`social_sentiment.py:160-162`). All optional to boot in paper mode — `health_check.py:87-102` warns, never fails, on unset keys.
- **CI secrets** (GitHub → `trading_bot.yml:59-61`): `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (all optional; missing → WARN, `run_daily_paper_bot_ci.py:144-154`).

### 4.4 External dependencies to run
Yahoo Finance · NSE archives/API · Google Gemini API · HuggingFace (FinBERT) · Telegram Bot + user API · Reddit API · screener.in · chittorgarh.com · StockInsights AI · (optional/live) Zerodha Kite · (archived) Angel One SmartAPI. Python libs in `requirements.txt`; **`requirements-ci.txt` is a trimmed subset that deliberately drops the broker/heavy-scrape SDKs** (`kiteconnect`, `smartapi-python`, `pyotp`, `backtrader`, `playwright`, `optuna`, `plotly`, `matplotlib`, …), reinforcing the paper-only CI posture.

---

## 5. What actually runs (maturity classification)

**[OBS] Ratio:** 324 non-venv `.py` files — `research/` 178, root 119, `archive/` 22. **[INF] ~5-6% is live daily-path code (~15-20 files); ~94% is research/backtest/one-off/archive** (self-labeled: `SYSTEM_AUDIT.md:47`).

**Tests [OBS]:** 11 real assertion tests + 3 print-only smoke scripts, all at repo root (no `tests/` dir). **No pytest config; pytest is in neither requirements file; neither workflow runs it** → the suite is a **local developer gate, not enforced in CI**. A stale `.pytest_cache` records 2 vault failures against *renamed* tests (current status unknown; nothing was run).

| Component | Bucket | Evidence |
|---|---|---|
| `regime_manager.py` | **Tested** | 401 LOC; `test_regime_manager.py` (29 tests, mocks `yf.download`) — best-engineered unit |
| `pool_b_scanner.py` (vault path) | **Tested** | `test_vault_logic.py` (~13 tests) exercises tranche/vault; full scan itself untested |
| `risk_analyst.py` | **Tested** | `test_risk_analyst.py` |
| `research/pre_execution_stale_signal_validator` etc. | **Tested** | `test_pre_execution_stale_signal_validator.py`, `test_data_integrity_promotion_checklist.py` (21 asserts), `test_data_freshness_guard.py`, `test_hmm_regime_detector_validation.py`, `test_full_system_last_6m_backtest.py` |
| `state_validator.py` | **Impl., untested** | CI-critical stage; no dedicated test |
| `master_moc_pipeline.py` | **Impl., untested** | Real RF MOC pipeline; not referenced by CI; standalone `__main__` only |
| `paper_trader.py` | **Impl., untested** | Full engine; **not in CI**, `msvcrt`-bound (Linux-unimportable), Task-Scheduler-run |
| `execution_router.py` | **Impl., untested** | Dummy shim works; Windows-coupled via `msvcrt` |
| `dashboard_v2.py` | **Impl., untested** | 3,721 LOC Streamlit; degrades gracefully via `try/except` research imports |
| `health_check.py` | **Impl., untested** | Is itself the smoke harness |
| `kite_executor.py` | **Stubbed/dormant** | Fully built live broker, safety-gated off (`:131` "Order NOT sent") — never fires |
| `gemini_risk_filter.py` | **Stubbed/unwired** | Real Gemini call, disconnected from execution (shadow only) |

- **Referenced-but-missing:** **none** in active paths — every local import in the 10 entry points resolves [OBS].
- **No classic code stubs** (`NotImplementedError`/empty `pass` bodies) anywhere [OBS]. The only inline placeholders: `data_pipeline_extended.py:670` `sector_relative_strength = 0.0 # Placeholder`; `stock_selection.py:35` `# Hack if single column`.
- **ML artifacts [OBS]:** all present locally (`rf_champion_v2.joblib`, `rf_sniper_model.pkl` 9.8 MB, `scaler*`, `archive/xgboost_meta_classifier.json` 3.2 MB **git-tracked**). But `.gitignore` ignores `*.joblib`/`*.pkl`/`models/`, so **on a fresh CI checkout the RF momentum/MOC models are absent** → `paper_trader`/`master_moc` degrade to no-ML (handled gracefully). The committed XGBoost model is the one ML brain that survives a clean clone. `model_health.json` is missing (read defensively).

**Bottom line [INF]:** what genuinely runs daily and unattended is: sentiment collection → state validation → **Pool B dip-buyer (mutating)** → Pool A XGBoost **advisory** sheet → freshness validator → commit state back. Everything glossier (momentum executor, RF MOC, Kite broker, Gemini veto) is either local-only, dormant, or shadow.

---

## 6. Risk controls

| Control | Present? | Evidence | Notes |
|---|---|---|---|
| Paper↔live safety gate | **YES (2-key, default paper)** | `runtime_utils.py:87-98`; enforced at `execution_router.py:176` **and** `kite_executor.py:130-133` | Strongest control in the system; fail-safe by default |
| Sector cap (Pool A) | YES | `sector_map.py:20` `MAX_PER_SECTOR=2`; `paper_trader.py:256` | Max 2 names/sector |
| Max positions | YES | Pool A `TOP_N=6` (`paper_trader.py:41`); Pool A scanner 10; Pool B `MAX_POSITIONS=8` (`pool_b_scanner.py:169`) | |
| Position sizing | YES | Half-Kelly×inv-vol (`paper_trader.py:468-469`); ATR-risk 10% (scanner); slot budget (Pool B) | |
| Stop loss — Pool B | YES (28% hard + ATR trail) | `pool_b_scanner.py:177,1329,1369,1453`; trail `:1413,1516` | Trail only in non-baseline modes |
| Stop loss — Pool A momentum | **ABSENT** | — | No per-position stop; downside bounded only by 200-SMA regime flip + rebalance |
| Stop loss — MOC pipeline | **ABSENT** | `master_moc_pipeline.py` | Pure entry simulation |
| **Max-drawdown / circuit breaker / kill switch** | **ABSENT (runtime)** | drawdown only in backtests (`combined_portfolio.py:416+`, `advanced_tax_backtest.py:363`) | **No daily-loss limit or equity halt in the live path — key gap before any live cutover** |
| Fail-closed on broker auth failure | YES | `kite_executor.py:136-138` (returns `None`, no send) | |
| Fail-closed on data/API failure | **MIXED** | regime keeps last value (`regime_manager.py:392-406`, fail-*safe*); **`master_moc_pipeline.py:96` macro fetch → 0.0 is fail-*open*** → VIX=0 picks the most *aggressive* threshold | The MOC fail-open is a latent hazard [INF] |
| Rate limiting / batching | YES (data/LLM only) | Gemini 15 RPM sleep 5 (`gemini_risk_filter.py:74-76`); news/social/fundamental backoffs | **None** in Pool A/B/MOC yfinance loops |
| State validation before trading | **YES (Pool A) / NO (Pool B)** | called `paper_trader.py:758`, `run_daily_paper_bot_ci.py:175`; **`pool_b_scanner.py:63` imports it but has zero call sites** | Asymmetric safety; Pool B's own sync check is warning-only (`state_validator.py:256` `is_valid=True` hardcoded) |
| Order error handling | Weak | router log-and-continue (`execution_router.py:188-193`); **Pool B `except Exception: pass`** (`pool_b_scanner.py:1153,1237,1302`) | Pool B route failures are **silently swallowed** |
| Atomic JSON writes + backup | YES | `runtime_utils.py:69-84` (temp+`os.replace`), corrupt-JSON backup `:53-66` | |
| Cross-process order-log lock | YES (best-effort) | `execution_router.py:63-100` (`msvcrt`, 10×0.3s) | On lock-fail: "writing anyway (best effort)" — not fail-closed |

**Explicitly absent:** runtime max-drawdown/kill switch; Pool A per-position stops; Pool B pre-trade state gate; rate-limiting on the price-fetch loops; loud handling of order-route failures.

---

## 7. Loose ends

**TODO/FIXME markers [OBS]:** 54 total in scope; **~46 are resolved `BUG FIX`/`HOTFIX` annotations**, ~8 genuinely open. **Zero markers in any active entry point.**

**Genuine open TODOs:**
- `research/pool_b_current_universe_governance_scope.py:240,247,254,261,275` — 5 point-in-time universe data tasks (`"status":"TODO"`).
- `research/pool_b_exit_experiment.py:939` — historical Mode-2 backtest "intentionally left as TODO."
- `research/breakout_robustness_experiment.py:583` — portfolio equity-curve build TODO.
- `run_main_paper_daily.bat:8` — `:: TODO: Test manually before scheduling.`

**Known-issues ledger (in `CODING_CONTEXT.md`, documentation not code):** BUG-4 ML veto "INTENTIONALLY SKIPPED" (`:458`); BUG-6 Pool A cash accounting on repeat runs (`:461`); BUG-7 bare `except:` clauses (`:465`); BUG-8 `sentiment_filter.py` silent API failures (`:468`); BUG-13 walk-forward survivorship bias (`:477`); BUG-14 PAYTM still in a universe list (`:480`).

**Dead code / disabled paths [OBS]:**
- **Pool A mean-reversion sleeve** — `paper_trader.py:44-50` (`MR_UNIVERSE`, `MR_MAX_POSITIONS=2`, `MR_RSI_*`, `MR_SL_PCT=0.05`, `MR_TIME_EXIT_DAYS`) defined, **never referenced** ⇒ the advertised 5% Pool A stop is **not active** [INF].
- `NIFTY_EMA_PERIOD=50` (`paper_trader.py:36`) unused (docstring still claims an "EMA-50 Engine" — stale).
- `validate_state_before_trading` imported but never called in `pool_b_scanner.py:63`.
- LLM veto disabled/shadow (`master_moc_pipeline.py:291-292` `approved_setups = dict(buy_signals)` passes everything).
- Router no-op fallback on import failure (`pool_b_scanner.py:71`).
- Redundant dual dry-run mechanisms in Pool B (env `POOL_B_DRY_RUN` `:172` + `--dry-run` lambda rebinding `:2275`).

**Hardcoded / magic / inconsistent values [OBS]:**
- **Inconsistent starting capital:** `paper_trader.py:33` & `state_validator.py:33` = ₹500,000 vs `master_moc_pipeline.py:310,327` = ₹100,000 (5%/trade). [INF] discrepancy across Pool A entry points.
- **Inconsistent max-positions in dashboard:** `dashboard_v2.py:2180` Pool A default 10 vs `paper_trader.py:41` `TOP_N=6`.
- Inline ticker lists: `MANUAL_EXCLUDE=['PAYTM','ZOMATO','NYKAA','POLICYBZR','FSNCRECA']` (`paper_trader.py:57`); fallback universe `["RELIANCE","TCS","HDFCBANK","INFY"]` (`:67`).
- MOC magic thresholds `0.64/0.69/0.59/0.69`, VIX cutoff 20, `MOC_EXECUTION_LIMIT=5` (`master_moc_pipeline.py:28,218-233`).
- **Temporary design (documented):** the workflow's Git-as-state-store is explicitly marked interim — `trading_bot.yml:259-262` "Remove this allowlist after a proper bootstrap/state persistence design replaces Git as the paper-state store."
- No hardcoded absolute paths in entry points (all use `os.path.dirname(os.path.abspath(__file__))`); the `run_main_paper_daily.bat` local path `E:\Python\python_youtube\project` is the only environment assumption.

---

## 8. State of play & next work items

**Maturity [OBS]: automated PAPER trading (simulated), deliberately locked below live.**
- Governance lock `docs/strategy_dossiers/V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md` (2026-06-15): label `V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT`. **Blocked:** tiny-paper, production, live router, broker/execution. **Allowed:** dashboard/research shadow comparison only. Open blockers in its ledger: `HMM_REQUIRES_RETRAIN_WRAPPER`, `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING`, `LOW_VOL_PIT_SECTOR_BLOCKER`, `POOL_B_WATCH_OR_GOVERNANCE_BLOCKER`. Stated next task: *"MOVE_TO_NEXT_PROJECT_MODULE_OR_BUILD_HMM_RETRAIN_WRAPPER."*
- `FEATURE_ROADMAP.md`: 97 catalogued features — 21 existing / 35 partial / 37 missing / 4 future. Notably **"Maximum drawdown killswitch — missing", "VaR — missing", "Kelly sizing — partial", "Zerodha Kite API integration — partial", "End-of-day PnL reconciliation — missing".** Live-broker work is P3 and explicitly gated behind a completed paper validation window.
- **[OBS — CORRECTED 2026-08-01 via `gh`] Automation is HEALTHY, not dormant.** The earlier "dormant" inference was wrong: it was based on the **stale local clone**. GitHub Actions shows the Daily Paper Trading Bot workflow **green every day** (latest success 2026-07-31, both schedule + dispatch); the ML tracker workflow is green too; the last *failures* were 2026-05-19→28 (fixed by May 28). Remote `main` HEAD is `7e781ec` "Automated paper state update" (2026-07-31), and the local clone (`b3b4a65`, 2026-06-24) is **54 commits behind** remote main — pure staleness, not dormancy. The daily job only commits when `paper_trades.json`/`dip_buyer_trades.json`/`master_regime.json` actually change, so quiet days produce a green run with no commit.

**Likely next work items, in dependency order [INF, grounded in the repo's own ledgers]:**
1. **Security first (blocks everything):** rotate all committed secrets + purge `.env` and `.session` from history (§0).
2. **Confirm the runtime is alive:** check the last `trading_bot.yml` run status; decide whether the local Windows Task-Scheduler lineage (`paper_trader.py`) is still meant to run, and if so resolve the **double-execution / write-contention** risk (GitHub 15:20 IST vs `pool_b_scanner.register_scheduler` 16:05 IST; and `paper_trader` vs `master_moc` both writing `paper_trades.json`).
3. **Decide Pool A's identity:** production is currently a *non-mutating* XGBoost scanner while `paper_trades.json` sits frozen on GOLDBEES/EBBETF (2026-04-23). Either wire an executor for the scanner's sheet or formally retire `paper_trader.py`.
4. **Close the risk gaps before any live discussion:** add a runtime max-drawdown/kill switch; give Pool B the pre-trade state gate it already imports; stop silently swallowing Pool B order errors; fix the MOC fail-open macro fallback; add rate-limiting to the price-fetch loops.
5. **Enforce the tests:** add `pytest` to `requirements-ci.txt` and a CI test job (the good tests already exist but nothing runs them); confirm the 2 stale vault failures are resolved.
6. **Governance blockers** (only if pursuing promotion): HMM retrain wrapper, child-order execution-cost proof, Pool B PIT/survivorship certification, universe expansion audit — per `MASTER_REMAINING_TASKS_LEDGER.md`.
7. **Only then**, per the roadmap's own rule, consider the Kite live path — never before the paper validation window and reconciliation tooling exist.

---

## 9. Open questions (could not be resolved read-only)

1. ~~Is the daily GitHub Action currently passing/committing?~~ **RESOLVED 2026-08-01:** yes — green daily through 2026-07-31; the local clone is just 54 commits behind remote main (see §8).
2. **Is the local Windows Task Scheduler lineage active?** If yes, `paper_trader.py` + `master_moc_pipeline.py` both mutate `paper_trades.json` with different capital/sizing — how is write contention avoided?
3. **What (if anything) executes Pool A now?** The CI Pool A stage is advisory-only; the frozen ETF positions suggest Pool A execution is dormant pending "activation."
4. **Are the present `.env` values live?** Confirmed populated (8 keys) but values not inspected; treat as live and rotate.
5. **Gemini/Kite intent** — roadmap (planned live activation) or dead code to prune? Both are fully built but unreachable.
6. **Pool B state-gate omission** — deliberate or a wiring bug?
7. **How often is `approved_universe.json` regenerated?** It is a manual, offline `fundamental_filter.py` output with no automation.

---

## 10. Doc-vs-code discrepancies (verify docs against code, not the reverse)

- **README:** "Before any trade is executed, the selected tickers are parsed through … Google Gemini API" — **FALSE in code.** Gemini is shadow-only and never called by either live pool (§2.5). No LLM veto is in any execution path.
- **README:** describes an actively-trading dual-pool paper system — but production Pool A is a **non-mutating advisory scanner**, `paper_trader.py` is **not in CI**, and `paper_trades.json` is **frozen** since 2026-04-23. Only Pool B actually trades in automation.
- **README §"100% Serverless":** state is persisted by **committing JSON back to the repo**, which the workflow itself flags as a temporary hack (`trading_bot.yml:259-262`).
- **SYSTEM_AUDIT.md:229:** "`.env` has been removed from Git tracking" — **FALSE**; `.env` (and the Telegram session) remain tracked in `HEAD` (§0).
- **`paper_trader.py:2-5` docstring:** "EMA-50 Engine … BEAR → Mean Reversion v2" — **stale**; the code uses 200-SMA regime + gold/debt, and the MR sleeve is dead config (§7).
- **PROJECT_BRIEF.md** (2026-04-06) and **FEATURE_ROADMAP.md / SYSTEM_AUDIT.md** (2026-05-11) predate the June governance lock and the strategy-arena era; treat `V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md` (2026-06-15) as the current source of truth.

---
*End of audit. Generated read-only on 2026-07-30 against commit `b3b4a65`. No code, config, or state was modified.*
