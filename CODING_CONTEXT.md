# CODING_CONTEXT.md — Quant Sniper Algo Trading System
## Complete Technical Reference for Any AI Assistant
### Last Updated: 2026-03-25 12:55 IST | Author: Jenil (IITRAM, Ahmedabad)

> **PURPOSE**: This file contains everything needed to resume development on this project.  
> Read this FIRST before touching any code.

---

## 1. PROJECT IDENTITY

| Field | Value |
|-------|-------|
| **Name** | Quant Sniper: Dynamic EMA-50 Combined Engine |
| **Version** | Dynamic v8 (EMA-50 Combined Engine) |
| **Goal** | Algo trading system for NSE India, targeting retail investors |
| **Root** | `e:\Python\python youtube\project\` |
| **Venv** | `e:\Python\python youtube\project\.venv\` |
| **Engine** | backtrader + yfinance + scikit-learn + streamlit |
| **Market** | NSE India (National Stock Exchange) |
| **Currency** | INR (₹), formatted Indian style: ₹1,00,000 |
| **Default Capital** | ₹5,00,000 |
| **Commission** | 0.1% per trade (Zerodha estimate) |
| **Risk-Free Rate** | 7% (for Sharpe calculation) |

---

## 2. EXACT FILE STRUCTURE

```
e:\Python\python youtube\project\
│
├── .env                              # API keys (STOCKINSIGHTS_API_KEY, GEMINI_API_KEY)
├── .venv\                            # Python virtual environment
│
├── ─── STRATEGY SCRIPTS ─────────────────────────────────────────
├── sma_crossover.py           (16 KB)  # v1: SMA(50/200) crossover on RELIANCE
├── reliance_sma_volume.py     (12 KB)  # v2: + volume ≥ 1.5× 20d avg filter
├── reliance_v3.py             (12 KB)  # v3: + RSI(14) 45-65 band filter
├── rsi_strategy.py            (15 KB)  # v4: RSI < 60 entry, > 75 exit on RELIANCE
├── tcs_rsi_strategy.py        ( 8 KB)  # v4b: Same RSI strategy on TCS
├── reliance_regime.py         (13 KB)  # v5: + NIFTY > 200 SMA regime gate
├── reliance_clean.py          (13 KB)  # Clean version of RELIANCE SMA strategy
├── sma_crossover_multi.py     (12 KB)  # v6: RELIANCE vs HDFCBANK side-by-side
├── momentum_rotation_5stock.py(20 KB)  # v7: top 2 of 5 stocks by 12M momentum
├── momentum_15stock_v1.py     (21 KB)  # v8: top 4 of 15 stocks, equal weight
├── momentum_rotation.py       (15 KB)  # Legacy momentum (superseded by v2+)
├── momentum_rotation_v2.py    (23 KB)  # v9: + inverse-vol weight + sector cap 2
├── momentum_rotation_v3.py    (28 KB)  # v10: + 30% reversal exclusion + 25% trail
├── momentum_rotation_v4.py    (29 KB)  # v11: 44-stock expanded universe ⭐ BEST
├── momentum_rotation_v5.py    (33 KB)  # v12: WF + risk parity — FAILED ❄️
├── momentum_rotation_v5_ml.py (31 KB)  # v16: ML sniper veto 🔥 CURRENT ENGINE
├── momentum_rotation_v6.py    (23 KB)  # v13: Pure v4 walk-forward (44 stocks)
├── momentum_rotation_v7_n200.py(30 KB) # v17: NIFTY 200 universe walk-forward
├── momentum_rotation_v4_wf.py ( 7 KB)  # Walk-forward helper/wrapper for v4
│
├── ─── BEAR MARKET MODULES (POOL B) ──────────────────────────────
├── bear_dip_buyer_v4.py       (12 KB)  # Pool B standalone accumulator
├── bear_gold_debt.py          ( 6 KB)  # Pool A bear module backtester
├── bear_defensive_rotation.py ( 5 KB)  # Rejected strategy
│
├── ─── MEAN REVERSION ────────────────────────────────────────────
├── mean_reversion_v1.py       (11 KB)  # RSI < 30 entry, basic
├── mean_reversion_v2.py       (14 KB)  # Multiple exit rules, expanded
├── mean_reversion_v3.py       (12 KB)  # Parameter tuning iteration
├── mean_reversion_final.py    (11 KB)  # Production-ready v1
├── mean_reversion_final_v2.py (11 KB)  # Production-ready v2 ⭐ FINAL MR ENGINE
│
├── ─── ML PIPELINE ───────────────────────────────────────────────
├── ml_data_prep.py            ( 3 KB)  # Feature engineering → ml_features.csv
├── ml_features.csv            (6.8MB)  # Generated dataset (~40K rows × 6 features)
├── ml_model_train.py          ( 3 KB)  # RandomForest training + evaluation
├── rf_sniper_model.pkl        (504 KB) # Trained model (joblib serialized)
├── scaler.pkl                 ( 1 KB)  # StandardScaler for feature normalization
│
├── ─── INFRASTRUCTURE ────────────────────────────────────────────
├── dynamic_universe.py        ( 6 KB)  # Builds filtered stock list → universe.py
├── universe.py                ( 1 KB)  # Generated output: 39 stocks (2026-03-19)
├── download_nifty500_cache.py ( 4 KB)  # Bulk download NIFTY 500 → data_cache/
├── data_cache\                (342 CSV) # Historical OHLCV data for ~342 stocks
├── dashboard.py               (10 KB)  # Streamlit dashboard — reads daily_prices.json
├── daily_updater.py           ( 5 KB)  # Post-market price updater (Mon-Fri 3:45 PM)
├── daily_prices.json          ( 1 KB)  # Daily portfolio snapshot (written by daily_updater)
├── paper_trader.py            ( 8 KB)  # Paper trading with regime filter + Kelly sizing
├── paper_trades.json          ( 3 KB)  # Current paper portfolio state
├── paper_trading_log.txt      ( 0 KB)  # Append-only paper trade log
├── portfolio_summary.json     ( 0 KB)  # Legacy dashboard data (superseded by daily_prices)
├── sentiment_filter.py        ( 3 KB)  # StockInsights API sentiment wrapper
├── news_filter.py             ( 8 KB)  # Sector-level news veto (RSS + Gemini API)
├── news_cache.json            ( 3 KB)  # Cached RSS headlines (24h TTL)
├── news_sentiment.json        ( 1 KB)  # Gemini-classified sector sentiment
├── combined_portfolio.py      (30 KB)  # Combined momentum + MR backtest engine
├── telegram_alert.py          ( 1 KB)  # Telegram API wrapper for MLOps anomaly alerts
├── results_combined.txt       (145 KB) # Combined portfolio single-run results
├── results_combined_walkforward.txt (5 KB) # Combined walk-forward P1/P2/P3
├── setup_scheduler.py         ( 1 KB)  # Legacy scheduler scaffold (superseded by Task Scheduler)
│
├── ─── RESULTS FILES ─────────────────────────────────────────────
├── results_15stock.txt        (86 KB)  # v8 results
├── results_v3.txt             (83 KB)  # v10 results
├── results_v4.txt             (134 KB) # v11 monolithic 2020-2024 ⭐
├── results_v4_dynamic.txt     (44 KB)  # v4 with dynamic universe
├── results_v4_dynamic_fixed.txt(125 KB)# v4 dynamic universe fix
├── results_v4_dynamic_walkforward.txt (259 KB) # v4 WF (3 periods)
├── results_v4_sentiment_test.txt(197 KB)# v4 + sentiment test
├── results_v5.txt             (195 KB) # v12 (failed risk parity)
├── results_v5_ml.txt          (183 KB) # v16 ML sniper (Q4 2024)
├── results_v5_ml_sweep.txt    (593 KB) # Threshold sweep 0.52-0.60
├── results_v6.txt             (171 KB) # v13 walk-forward 44-stock ⭐
├── results_v7_n200.txt        (70 KB)  # v17 walk-forward 168-stock ⭐
├── results_mr_v1.txt          ( 2 KB)  # MR v1 results
├── results_mr_v2.txt          ( 3 KB)  # MR v2 results
├── results_mr_v3.txt          ( 2 KB)  # MR v3 results
├── results_mr_final.txt       ( 4 KB)  # MR final v1 results
├── results_mr_final_v2.txt    ( 4 KB)  # MR final v2 results
├── sweep_output.txt           (678 KB) # ML threshold sweep raw output
├── kelly_analysis.json        (28 KB)  # Trade-by-trade Kelly data (12 trades)
│
├── ─── ANALYSIS & DIAGNOSTIC FILES ──────────────────────────────
├── STRATEGY_LOG.md            (18 KB)  # Full strategy evolution history
├── CODING_CONTEXT.md          (THIS FILE)
├── model_report.txt           ( 1 KB)  # Basic RF report
├── model_report_balanced.txt  ( 1 KB)  # Balanced RF report
├── model_report_threshold.txt ( 1 KB)  # RF at 0.60 threshold
├── indicator_analysis.txt     ( 1 KB)  # Technical indicator screening
├── indicator_analysis_multi.txt( 2 KB) # Multi-indicator results
├── mean_reversion_stock_selection.txt ( 4 KB) # MR stock screening
├── 2022_diagnostic.txt        ( 2 KB)  # 2022 bear market analysis
├── comp.txt, error.log, error.txt, nse_dir.txt  # Various logs
│
├── ─── UTILITY / ONE-OFF SCRIPTS ────────────────────────────────
├── calc_ev.py                 ( 2 KB)  # Expected value calculator
├── check_libs.py              ( 0 KB)  # Library version checker
├── analyze_2022.py            ( 4 KB)  # 2022 bear market analyzer
├── get_diagnostics.py         ( 2 KB)  # Universe diagnostic tool
├── get_mom_2022.py            ( 2 KB)  # 2022 momentum checker
├── indicator_eval.py          ( 6 KB)  # Single indicator evaluator
├── indicator_eval_multi.py    ( 8 KB)  # Multi-indicator evaluator
├── stock_selection.py         ( 4 KB)  # Stock selection helper
├── run_comparison.py          ( 5 KB)  # Strategy comparison runner
├── test_sentiment.py          ( 1 KB)  # Sentiment API test
│
└── ─── CLEAN REBUILD DIRECTORY ──────────────────────────────────
    clean_rebuild\
    ├── README.md                      # Rules: 2015-19 train, 2020-22 val, 2023-24 holdout
    ├── phase1_indicator_selection.py   # Tests 8 indicators, selects RSI(14) cross 40
    ├── phase1_results.txt             # RSI(14) selected
    ├── phase2_stock_selection.py       # Screens stocks for mean-reversion
    ├── phase2_results.txt             # 10 mean-reverting stocks found
    ├── phase3_strategy.py             # Validation backtest engine
    ├── phase3_validation_results.txt  # Phase 3: 25.47% return, 65.79% WR
    └── holdout_results.txt            # Holdout: -0.54% return (degraded)
```

---

## 3. STRATEGY FILE DESCRIPTIONS (EVERY FILE)

### Single-Stock SMA Strategies (Archived — Learning Portfolio)
| File | What It Does |
|------|--------------|
| `sma_crossover.py` | Golden/Death cross (SMA 50/200) on RELIANCE with 5% trailing stop |
| `reliance_sma_volume.py` | Same + volume must be ≥1.5× its 20-day average on crossover bar |
| `reliance_v3.py` | Same + RSI(14) must be between 45-65 at entry to avoid overbought |
| `rsi_strategy.py` | Pure RSI mean reversion on RELIANCE: buy RSI<60, sell RSI>75, 5-bar cooldown |
| `tcs_rsi_strategy.py` | Same RSI strategy on TCS to test sector generalization |
| `reliance_regime.py` | SMA crossover + only trade when NIFTY > its 200-day SMA (regime filter) |
| `reliance_clean.py` | Clean refactored version of the RELIANCE strategy |
| `sma_crossover_multi.py` | SMA crossover run on RELIANCE and HDFCBANK simultaneously |

### Momentum Rotation Strategies (Active Development)
| File | What It Does |
|------|--------------|
| `momentum_rotation_5stock.py` | Ranks 5 stocks by 12M return, holds top 2, equal weight, monthly rebalance |
| `momentum_15stock_v1.py` | 15-stock universe, holds top 4, equal weight + NIFTY regime filter |
| `momentum_rotation.py` | Legacy version (superseded) |
| `momentum_rotation_v2.py` | Top 4 of 15, **inverse-volatility weighting**, sector cap max 2 per sector |
| `momentum_rotation_v3.py` | Same + 30% reversal exclusion + 25% trailing stop per position |
| `momentum_rotation_v4.py` | **44-stock** NIFTY large-cap, top 6, inverse-vol, sector cap 2. **Best single-run** |
| `momentum_rotation_v5.py` | v4 + 15% trail + 30% weight cap + walk-forward. **FAILED** — over-constrained |
| `momentum_rotation_v5_ml.py` | **CURRENT ENGINE** — v4 base + ML Random Forest probability veto + sentiment + Kelly sizing + 60-day time stop |
| `momentum_rotation_v6.py` | Pure v4 logic, walk-forward across 3 periods (2015-18, 2019-21, 2022-24) |
| `momentum_rotation_v7_n200.py` | Same as v6 but with **~168-stock NIFTY 200 universe** + data_cache support |
| `momentum_rotation_v4_wf.py` | Walk-forward infrastructure wrapper for v4 |

### Mean Reversion Strategies
| File | What It Does |
|------|--------------|
| `mean_reversion_v1.py` | RSI(14) < 30 entry, basic exit rules, 6 defensive stocks |
| `mean_reversion_v2.py` | Expanded with multiple exit rules (RSI>55, stop loss, time exit) |
| `mean_reversion_v3.py` | Parameter tuning iteration |
| `mean_reversion_final.py` | Production-ready engine v1 |
| `mean_reversion_final_v2.py` | **FINAL MR ENGINE** — RSI(14) cross 40 entry, RSI>55 / 5% SL / 15-day time exit |

---

## 4. EXACT PARAMETERS — v4 STRATEGY

**File**: `momentum_rotation_v4.py` (and identically in `momentum_rotation_v6.py`)

```python
class MomentumRotationV4(bt.Strategy):
    params = dict(
        momentum_period = 252,    # 12 months of trading days for return calculation
        vol_period      = 20,     # 20-day rolling window for volatility calc
        top_n           = 6,      # Hold the top 6 stocks by momentum
        total_alloc     = 0.95,   # 95% of portfolio value allocated (5% cash buffer)
        nifty_sma       = 200,    # 200-day SMA for NIFTY regime filter
    )
```

**Universe** (44 stocks, hardcoded):
```
RELIANCE, TCS, HDFCBANK, INFY, ICICIBANK, HINDUNILVR, BAJFINANCE, AXISBANK,
KOTAKBANK, LTIM, MARUTI, BAJAJFINSV, ADANIENT, SUNPHARMA, WIPRO, NESTLEIND,
ULTRACEMCO, ASIANPAINT, TITAN, HCLTECH, TECHM, POWERGRID, NTPC, ONGC,
COALINDIA, JSWSTEEL, TATASTEEL, HINDALCO, DRREDDY, CIPLA, DIVISLAB,
BHARTIARTL, BRITANNIA, EICHERMOT, M&M, HEROMOTOCO, BAJAJ-AUTO, LT,
SBILIFE, HDFCLIFE, SBIN, INDUSINDBK, PIDILITIND, UPL
```

**Backtest Constants**:
```python
CAPITAL    = 500000      # ₹5,00,000
COMMISSION = 0.001       # 0.1% per trade
BENCHMARK  = "^NSEI"     # NIFTY 50 index
PERIOD     = "2020-01-01" to "2024-01-01"  # Monolithic run
WARMUP     = "2018-12-01" # 13 months before start for momentum calc
```

**Key Logic Flow** (each month):
```
1. Check NIFTY close > NIFTY SMA(200)? → Bull or Bear
2. If BEAR: sell all positions, sit in cash
3. If BULL: rank all stocks by 12-month return
4. Apply sector cap (max 2 per sector), select top 6
5. Calculate inverse-vol weights: weight_i = (1/vol_i) / Σ(1/vol_j) × 0.95
6. Sell any held stocks not in new top 6
7. Buy/adjust positions to match target weights
```

**Result** (2020-2024): Return 105.86%, Sharpe 0.58, DD 25.64%

---

## 5. EXACT PARAMETERS — v7 NIFTY 200 STRATEGY

**File**: `momentum_rotation_v7_n200.py`

```python
class MomentumRotationV7(bt.Strategy):
    params = dict(
        momentum_period = 252,    # Same as v4
        vol_period      = 20,     # Same as v4
        top_n           = 6,      # Same as v4
        total_alloc     = 0.95,   # Same as v4
        nifty_sma       = 200,    # Same as v4
    )
```

**Universe** (~171 stocks defined in `NIFTY_200_STOCKS` list):
```
NIFTY 50 Core (43 stocks):
  RELIANCE, TCS, HDFCBANK, INFY, ICICIBANK, HINDUNILVR, BAJFINANCE, AXISBANK,
  KOTAKBANK, MARUTI, SUNPHARMA, TITAN, ASIANPAINT, WIPRO, HCLTECH, ULTRACEMCO,
  NTPC, POWERGRID, ONGC, COALINDIA, LT, SBIN, BAJAJFINSV, NESTLEIND, BRITANNIA,
  JSWSTEEL, TATASTEEL, HINDALCO, DRREDDY, CIPLA, DIVISLAB, BHARTIARTL, EICHERMOT,
  M&M, HEROMOTOCO, BAJAJ-AUTO, ADANIENT, ADANIPORTS, INDUSINDBK, SBILIFE,
  HDFCLIFE, TECHM, TATAMOTORS

Next 50 (29 stocks):
  LTIM, PIDILITIND, HAVELLS, DABUR, MARICO, GODREJCP, MUTHOOTFIN, CHOLAFIN,
  SHRIRAMFIN, ICICIGI, TATACONSUM, APOLLOHOSP, FORTIS, HAL, BEL, BHEL, CONCOR,
  IRCTC, PFC, REC, ADANIPOWER, ADANIGREEN, DMART, TATAELXSI, PERSISTENT,
  COFORGE, MPHASIS, KPITTECH, MAXHEALTH

Midcap 100 + Additional (~99 stocks):
  ABB, ACC, AMBUJACEM, ASHOKLEY, AUROPHARMA, BANKBARODA, BERGEPAINT, BIOCON,
  BOSCHLTD, CANBK, COLPAL, CROMPTON, CUB, CUMMINSIND, DLF, GAIL, GLAND,
  GLENMARK, GMRINFRA, GODREJPROP, IDFCFIRSTB, IEX, IGL, INDIANB, INDHOTEL,
  INDUSTOWER, IOC, IRFC, IPCALAB, JINDALSTEL, JUBLFOOD, LAURUSLABS, LICHSGFIN,
  LICI, LUPIN, MGL, MANAPPURAM, MFSL, MOTHERSON, NAM-INDIA, NATIONALUM,
  NAUKRI, NMDC, OBEROIRLTY, OFSS, PAGEIND, PETRONET, POLYCAB, PIIND, PNB,
  SAIL, SBICARD, SRF, SIEMENS, SYNGENE, TATACOMM, TATAPOWER, TORNTPHARM,
  TRENT, UBL, UNIONBANK, UPL, VEDL, VOLTAS, ZEEL, ZYDUSLIFE, PHOENIXLTD,
  SUZLON, FEDERALBNK, KALYANKJIL, BSOFT, DEEPAKNTR, ALKEM, APLLTD, ASTRAL,
  BALKRISIND, BATAINDIA, CANFINHOME, COROMANDEL, ESCORTS, EXIDEIND, HDFCAMC,
  HONAUT, IDEA, JKCEMENT, JSL, LALPATHLAB, MCX, METROPOLIS, MRF, NAVINFLUOR,
  RAJESHEXPO, RAMCOCEM, STAR, SUNTV, TATACHEM, TORNTPOWER, TVSMOTOR, WHIRLPOOL
```

**Data Loading**: Checks `data_cache/{TICKER}.csv` first, fallback to `yfinance`.

**Sector Map**: 14+ sectors with ~170 stocks mapped. MAX_PER_SECTOR = 2.

**Walk-Forward Periods** (fresh ₹5L capital each):
```python
PERIODS = [
    ("2015-01-01", "2018-12-31"),   # Period 1
    ("2019-01-01", "2021-12-31"),   # Period 2
    ("2022-01-01", "2024-01-01"),   # Period 3
]
GLOBAL_WARMUP = "2013-12-01"        # 13 months before earliest period start
GLOBAL_END    = "2024-01-01"
```

**Results**:
| Period | Active Stocks | Return | Sharpe | Max DD | NIFTY | Beat? |
|--------|--------------|--------|--------|--------|-------|-------|
| P1 (2015-18) | 157 | -12.59% | -1.94 | 22.05% | 29.39% | ❌ |
| P2 (2019-21) | 167 | 60.92% | 0.21 | 13.23% | 60.80% | ✅ |
| P3 (2022-24) | 168 | 80.54% | 0.40 | 29.94% | 23.29% | ✅ |
| **Average** | — | **42.96%** | **-0.44** | — | — | **2/3** |

---

## 6. EXACT PARAMETERS — v5_ML (CURRENT ENGINE)

**File**: `momentum_rotation_v5_ml.py`

```python
class MomentumRotationV5_ML(bt.Strategy):
    params = dict(
        momentum_period = 252,
        vol_period      = 20,
        top_n           = 6,
        total_alloc     = 0.32,   # 32% — Half-Kelly sized allocation
        nifty_sma       = 200,
        ml_threshold    = 0.52,   # Locked ML confidence veto threshold
    )
```

**Additional Layers (beyond v4)**:
- **ML Sniper Veto**: loads `rf_sniper_model.pkl` + `scaler.pkl`, computes ML probability for each candidate stock. If `P(up) < 0.52`, the stock is vetoed.
- **Sentiment Veto**: calls `sentiment_filter.should_skip_trade(ticker)` — blocks stocks with StockInsights sentiment score < -0.3.
- **60-day Time Stop**: If a position is held >60 days and is currently negative, force exit.
- **Kelly Sizing**: total_alloc reduced from 0.95 to 0.32 based on half-Kelly calculation.

**ML Feature Extraction (inline in rebalance)**:
```python
features = {
    'Dist_SMA_200': (close - sma200) / sma200 * 100,
    'HV_20':        20-day stdev of log returns × √252,
    'MACD':         EMA(12) - EMA(26),
    'MACD_Signal':  EMA(9) of MACD,
    'MACD_Hist':    MACD - MACD_Signal,
    'RSI_14':       Wilder RSI(14)
}
# Features are scaled via scaler.pkl, then passed to rf_model.predict_proba()
```

---

## 7. PAPER TRADING SETUP

### paper_trader.py (Updated 2026-03-25 — 4 bugs fixed)

**Logic Flow**:
```
Step 0: NIFTY REGIME CHECK (downloads NIFTY, calcs smoothed Weekly W-FRI EMA-50)
  ├── If BEAR → Execute Mean Reversion v2 logic on 6 MR stocks (buy on RSI < 40)
  └── If BULL → Execute Momentum v5_ML logic (sell MR stocks if any)
Step 1: Rank DYNAMIC_UNIVERSE by 12M momentum
Step 2: Sentiment filter (StockInsights API) → keep first 6 approved
Step 2b: MACRO NEWS FILTER (news_filter.py)
  ├── Load news_sentiment.json (classified by Gemini API)
  ├── Check if stock's sector has 3+ HIGH-confidence NEGATIVE headlines
  └── If VETOED → skip stock, print "📰 VETOED by news"
Step 3: Position sizing — inverse-vol weights × HALF_KELLY (0.3162)
  └── if shares < 1: SKIP (price too high for allocation)
Step 4: Sell dropped positions
Step 5: Buy new positions
  └── Belt-and-suspenders MANUAL_EXCLUDE check before every buy
  └── Sector news veto check (is_sector_vetoed()) before every buy
  └── MLOps Anomaly Veto: `check_anomaly_block()` blocks trades if Level 1 (HIGH > 2.5 Z) hit in 3 days, or Level 2 (Isolation Forest) + Level 1 hit triggers a CRITICAL 5-day block.
Step 6: Save to paper_trades.json + paper_trading_log.txt
```

**Key Constants**:
```python
HALF_KELLY = 0.3162        # Half-Kelly allocation (v4: 193 trades, 71.5% WR)
NIFTY_SMA_PERIOD = 200     # Same regime filter as backtest engine
MANUAL_EXCLUDE = ['PAYTM', 'ZOMATO', 'NYKAA', 'POLICYBZR']
```

**Current State** (`paper_trades.json`, last rebalance **2026-03-25**):
```
Cash: ₹4,93,736  (100% cash — BEAR regime detected)
Positions: NONE (all sold on 2026-03-25 due to BEAR regime)
Total P&L: -₹6,264 (-1.25% from ₹5,00,000)
```

### daily_updater.py (NEW — added 2026-03-25)

**Purpose**: Post-market daily portfolio snapshot. Runs Mon-Fri at 3:45 PM IST.

**What it does**:
1. Loads `paper_trades.json` for current positions
2. Fetches closing prices from yfinance for each holding
3. Calculates unrealized P&L per position (₹ and %)
4. Checks NIFTY regime (bull/bear via SMA-200)
5. Saves to `daily_prices.json` with rolling 90-day history

**Output** (`daily_prices.json`):
```json
{
  "last_updated": "2026-03-25 12:51:42",
  "latest": {
    "regime": {"regime": "BEAR", "nifty": 23416, "sma200": 25257, "gap_pct": -7.29},
    "portfolio": {"cash": 493736, "holdings_value": 0, "total_value": 493736, ...},
    "holdings": [{"stock": "...", "current_price": ..., "unrealized_pnl": ..., ...}]
  },
  "history": [/* up to 90 daily snapshots */]
}
```

### dashboard.py (Updated 2026-03-25)

**Data Source**: Reads from `daily_prices.json` (no live yfinance calls = instant load).

**Sections**:
1. **📡 Market Regime** — BULL/BEAR indicator with NIFTY vs SMA-200 gap
2. **💰 Portfolio Status** — Total value, cash, holdings value, overall P&L from ₹5L
3. **📊 Current Holdings** — Table with current price, unrealized P&L ₹/%, days held
4. **📜 Trade History** — All trades with entry/exit/P&L (warning: pre-2026-03-25 = buggy data)
5. **📈 Equity Curve** — Line chart from `daily_prices.json` history array

**Run**: `streamlit run dashboard.py` → opens at `localhost:8501`

### Windows Task Scheduler

| Task Name | Schedule | Script | Status |
|-----------|----------|--------|--------|
| `AlgoTrader_Monthly_Rebalance` | 1st of month, 10:00 AM | `paper_trader.py` | ✅ Ready |
| `AlgoTrader_Daily_Update` | Mon-Fri, 3:45 PM | `daily_updater.py` | ✅ Ready |

**Data Flow**:
```
paper_trader.py (monthly) → paper_trades.json → daily_updater.py (daily) → daily_prices.json → dashboard.py (instant read)
```

---

## 8. ALL KNOWN BUGS AND ISSUES

### ✅ FIXED BUGS (as of 2026-03-25)

| Bug | Issue | Fix Applied |
|-----|-------|-------------|
| BUG-1 | PAYTM bought despite exclusion | Belt-and-suspenders exclusion guard added before every buy in `paper_trader.py` |
| BUG-2 | HEROMOTOCO bought with 0 shares | `if shares < 1: continue` guard added |
| BUG-3 | No NIFTY regime filter | `check_nifty_regime()` function added — bear = sell all + return |
| BUG-5 | total_alloc=0.95 not Kelly | Changed to `HALF_KELLY = 0.3162` |
| BUG-12 | Dashboard shows stale data | Rewritten to read `daily_prices.json` with pre-computed prices |

### 🟡 REMAINING ISSUES (Not Yet Fixed)

**BUG-4: Paper trader doesn't use ML veto** — INTENTIONALLY SKIPPED
- ML model has 1% recall at 0.60 threshold. Not reliable enough for live use.

**BUG-6: Paper trader cash accounting on subsequent runs**
- Allocation based on `portfolio['cash']` not total portfolio value.
- Impact: After selling and re-entering, allocation may be based on partial cash.

**BUG-7: `paper_trader.py` bare `except:` clauses** (lines 42, 67)
- Should be `except Exception:` to avoid catching KeyboardInterrupt.

**BUG-8: `sentiment_filter.py` silent API failures**
- Returns `0` (neutral) on timeout/error. All failures pass stocks through.

**BUG-9: v5_ML docstring says "v4"** — cosmetic, low priority.

**BUG-10: `data_cache/` may be stale** — run `python download_nifty500_cache.py` to refresh.

**BUG-11: KOTAKBANK sector map naming** — cosmetic, works correctly.

**BUG-13: Survivorship bias in walk-forward tests**
- Current NIFTY constituents applied retroactively to 2015. Cannot be fixed without historical constituent data.

**BUG-14: `universe.py` still contains PAYTM** (NEW)
- `dynamic_universe.py` should exclude PAYTM during generation, but it passes through.
- Mitigated by the belt-and-suspenders buy guard in `paper_trader.py`.
- Proper fix: Re-run `python dynamic_universe.py` to regenerate `universe.py`.

---

## 9. ALL BACKTEST METRICS (REFERENCE TABLE)

### Momentum Strategies — Single-Run

| Version | File | Period | Return | Sharpe | Max DD | NIFTY B&H | Beat? |
|---------|------|--------|--------|--------|--------|-----------|-------|
| v1 SMA | sma_crossover.py | 2018-24 | 47.32% | 0.37 | 25.80% | — | — |
| v2 +Vol | reliance_sma_volume.py | 2018-24 | 49.97% | 0.43 | 20.36% | — | — |
| v3 +RSI | reliance_v3.py | 2018-24 | 50.58% | 0.44 | 19.82% | — | — |
| v8 15-stk | momentum_15stock_v1.py | 2020-24 | 98.96% | 0.55 | 29.28% | ~78% | ✅ |
| v9 InvVol | momentum_rotation_v2.py | 2020-24 | 115.29% | 0.60 | 25.73% | ~78% | ✅ |
| **v11 (v4) ⭐** | **momentum_rotation_v4.py** | **2020-24** | **105.86%** | **0.58** | **25.64%** | **78.38%** | **✅** |
| v12 (v5 RP) | momentum_rotation_v5.py | 2020-24 | FAILED | — | — | — | ❌ |
| v16 (v5 ML) | momentum_rotation_v5_ml.py | Q4 2024 | 0.58% | -10.04 | 1.65% | -8.34% | ✅ |

### Walk-Forward: v6 (44 stocks) vs v7 (168 stocks)

| Period | v6 Return | v6 Sharpe | v7 Return | v7 Sharpe | Sharpe Winner |
|--------|-----------|-----------|-----------|-----------|---------------|
| P1 (2015-18) | 2.07% | -5.77 | -12.59% | -1.94 | v7 (+3.83) |
| P2 (2019-21) | 70.15% | 0.31 | 60.92% | 0.21 | v6 (-0.10) |
| P3 (2022-24) | 15.35% | -0.21 | 80.54% | 0.40 | v7 (+0.61) |
| **Average** | **29.19%** | **-1.89** | **42.96%** | **-0.44** | **v7 (+1.45)** |

### Mean Reversion Results

| Version | Period | Return | Win Rate | Max DD |
|---------|--------|--------|----------|--------|
| Final v2 (OOS) | 2020-22 | 13.16% | 72.00% | 5.60% |
| Clean Phase 3 | 2020-22 | 25.47% | 65.79% | 11.78% |
| Clean Holdout | 2023-24 | -0.54% | 64.06% | 14.73% |

### Kelly Criterion (from v5_ML trades)

| Metric | Value |
|--------|-------|
| Total Trades | 12 |
| Win Rate | 50.00% |
| Avg Win | +7.18% |
| Avg Loss | -6.47% |
| Full Kelly | 4.94% |
| Half Kelly | 2.47% |
| Deployed | 32% (total_alloc=0.32) |

### Combined Dynamic Portfolio (10-Year Stress Test: 2015-2024)

| Regime Filter | Return | Max DD | Sharpe | Bull Days | Bear Days | Beat NIFTY? |
|---------------|--------|--------|--------|-----------|-----------|------------|
| NIFTY B&H     | 158.85%| —      | —      | —         | —         | —          |
| SMA-200       | 124.56%| 29.37% | 0.25   | 1,672     | 549       | ❌          |
| **EMA-50** ⭐  | **198.26%**| **16.39%**| **0.54** | **1,503** | **718**   | **✅**       |

---

## 10. COMPLETED TASKS & BUG FIXES

### All 11 HIGH RISK bugs fixed (2026-04-02):
- Bug 1: pos.size==0 fix (mean_reversion_final_v2.py)
- Bug 2: Tranche constants 0.85/0.75/0.65 (bear_dip_buyer_v4.py)
- Bug 3: Position sizing = Total Equity based (paper_trader.py)
- Bug 4: Quarterly throttle — Gold/Debt bypass added
- Bug 5: Dashboard equity model fixed (dashboard.py)
- Bug 6: Isolation Forest data leakage fixed (anomaly_detector.py)
- Bug 7: Look-ahead bias fixed iloc[i-1] (ml_threshold_optimizer.py)
- Bug 8: XGBoost scaler .transform() fix (xgb_vs_rf_backtest.py)
- Bug 9: Sentiment filter import crash fixed (sentiment_filter.py)
- Bug 10: .NS.NS double suffix fixed (ml_data_prep.py)
- Bug 11: Atomic write fix (ticker_mapper.py)

---

## 11. HOW TO RUN ANY SCRIPT

```bash
# Activate environment
cd "e:\Python\python youtube\project"
.\.venv\Scripts\Activate.ps1

# Momentum backtests
python momentum_rotation_v4.py             # v4 monolithic (20-24)
python momentum_rotation_v5_ml.py          # v5 ML current engine
python momentum_rotation_v6.py             # v6 walk-forward 44 stocks
python momentum_rotation_v7_n200.py        # v7 walk-forward 168 stocks

# Mean reversion
python mean_reversion_final_v2.py          # MR final engine

# Infrastructure
python dynamic_universe.py                 # Rebuild universe.py
python download_nifty500_cache.py          # Refresh data cache
python daily_updater.py                    # Fetch prices + update daily_prices.json

# ML pipeline
python ml_data_prep.py                     # Generate features
python ml_model_train.py                   # Train model

# Paper trading
python paper_trader.py                     # Monthly rebalance (run 1st of month)

# Dashboard
streamlit run dashboard.py                 # Launch web UI (localhost:8501)
```

---

## 12. CURRENT SYSTEM STATUS (as of 2026-03-25 12:55 IST)

| Field | Value |
|-------|-------|
| **Market Regime** | 🔴 **BEAR** — Checked weekly vs W-FRI smoothed EMA-50 |
| **Portfolio** | ₹4,93,736 (BEAR — 70% GOLDBEES + 30% EBBETF0430) |
| **Overall P&L** | -₹6,264 (-1.25% from ₹5,00,000) |
| **Last Updated** | 2026-04-02 |
| **Next Rebalance** | June 2026 (63 trading days from March 25) |
| **All 11 bugs** | FIXED ✅ |
| **Daily Update** | Runs Mon-Fri at 3:45 PM |
| **Anomaly Engine** | `anomaly_detector.py` Level 1 (Z-Score) & Level 2 (Isolation Forest) actively vetoing structural extremes |
| **Quarterly Test** | Custom Vectorized Knitter processing Monthly vs Quarterly Rebalance models over 10-years with 0.35% Slippage + 20% STCG friction |

---

## 13. BEAR MARKET MODULE RESEARCH (Completed 2026-03-31)

### Files Created Today:
- bear_dip_buyer.py — v1, 35 elite stocks, 15/25/35% thresholds
- bear_dip_buyer_v3.py — NIFTY 200 universe, individual stock exit
- bear_dip_buyer_v4.py — FINAL, 28% SL, 8 positions, T1 RSI bypass ⭐
- bear_defensive_rotation.py — ETF rotation (rejected)
- bear_gold_debt.py — 70% GOLDBEES + 30% Bharat Bond ⭐

### Final Results:
| Strategy | Avg Return | Max DD |
|----------|-----------|--------|
| Cash | 0.00% | 0% |
| Gold/Debt 70/30 | +5.66% | 7.75% |
| Dip Buyer v4 | +5.83% | 17.96% |

### Architecture:
Pool A (paper_trader.py):
  BULL → Momentum engine (Top 6, quarterly)
  BEAR → 70% GOLDBEES + 30% EBBETF0430

Pool B (bear_dip_buyer_v4.py):
  Standalone long-term accumulator
  Entry: 5/10/15% below own 200-SMA
  T1: Price only, T2/T3: Price + RSI < 40/35
  Exit: Stock closes above own 200-SMA 2 consecutive days
        OR 28% stop loss
  Max positions: 8 (12.5% each)
  Capital: Completely separate from Pool A

---

## 14. KEY DESIGN DECISIONS

1. **Why backtrader?** — Most beginner-friendly Python backtesting engine with built-in analyzers (Sharpe, Drawdown). Future: migrate to zipline-reloaded.

2. **Why inverse-vol weighting?** — Prevents volatile stocks from dominating. Low-vol gets more allocation → improves risk-adjusted returns.

3. **Why sector cap = 2?** — Uncapped momentum concentrates in 1 hot sector (e.g., all IT in 2021). Cap forces diversification.

4. **Why NIFTY 200 SMA regime?** — Single strongest risk rule. Keeps portfolio in cash during major crashes (COVID 2020, 2022 correction).

5. **Why Half-Kelly 2.47%?** — Full Kelly assumes perfect edge estimation. Half-Kelly halves ruin risk while keeping ~75% of theoretical growth.

6. **Why 0.52 ML threshold?** — At 0.60: 98% precision but only 50/8112 signals (too few). At 0.52: more trades while still filtering worst entries.

7. **Why 6 stocks?** — 4 was too concentrated (one bad pick = huge DD). 8+ dilutes alpha. 6 is the sweet spot for this universe size.

---

*End of CODING_CONTEXT.md — If you're an AI assistant, start by reading Section 12 for current status, Sections 4-6 for strategy logic, Section 8 for remaining bugs, and Section 10 for the next task.*
