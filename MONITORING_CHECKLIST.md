# Quant Sniper — 90-Day Paper Trading Monitoring Checklist

> **Freeze Period:** 07 April 2026 → 07 July 2026  
> **Status:** 🔒 STRATEGY CODE FREEZE ACTIVE  
> **Purpose:** Observe live paper-trading behaviour WITHOUT touching strategy logic.  
> Only infrastructure hotfixes (crashes, file I/O) are permitted during this period.

---

## 🔒 Code Freeze Rules (Read Before Touching Any File)

| Permitted ✅ | Forbidden ❌ |
|---|---|
| Fixing crashes / syntax errors | Changing ML threshold (0.60) |
| Dashboard display improvements | Changing EMA period (50-week) |
| Logging / alerting additions | Changing ETF allocations (70/30) |
| Adding monitoring scripts | Changing position sizing (Half-Kelly 0.3162) |
| Reading / reviewing results | Adding new indicators or signals |
| | Altering Top-N (6), sector caps, or time-stop (60 days) |

**Freeze lifts:** 07 July 2026. Schedule a review session then.

---

## 1. Daily Checks (Passive)

*Time required: ~2 minutes. Run after 8 PM IST.*

* [ ] Check Telegram at 8:05 PM IST for execution alerts.
* [ ] Verify no unhandled Python crash errors occurred (system should run silently).
* [ ] If a crash alert appears — check `paper_trading_log.txt` for the traceback.
* [ ] Confirm `paper_trades.json` is not corrupt (file size > 0 bytes).

---

## 2. Weekly Review (Active — Every Saturday Morning)

*Time required: ~15 minutes. Log findings in the table at the bottom of this file.*

* [ ] Read the Friday Tear Sheet on Telegram.
* [ ] **Monthly Returns:** Note the Realized and Unrealized PnL.
* [ ] **Regime Tracker:** Did the system switch between BULL (Equity) and BEAR (Gold/Debt)?
* [ ] **ML Drivers:** Log the most frequent features triggering the 0.60 threshold this week.
* [ ] Open the Streamlit dashboard (`streamlit run dashboard.py`) and screenshot the Portfolio Overview.
* [ ] Check `dummy_broker_logs.json` — confirm order count is growing as expected.
* [ ] Verify `anomalies.json` — any CRITICAL flags that blocked a trade this week?

---

## 3. Pool A Specifics (Momentum & Defense)

* [ ] **Defense Performance:** If in BEAR regime, verify the 70% GOLDBEES / 30% EBBETF0430 rotation is holding its value against NIFTY drawdowns.
* [ ] **ETF Entry Filter:** Did the Gold RSI-filter or Bond SMA-filter skip any tranche this week? Was that the right call in hindsight?
* [ ] **Rotation Health:** Check if any stock hit the 60-day time-stop or if the quarterly rebalance triggered properly.
* [ ] **Sector Caps:** Is any single sector dominating the Top-6 picks? Flag if > 2 from one sector slips through.
* [ ] **Regime Accuracy:** Is the NIFTY EMA-50 weekly signal giving false BEAR signals? Note the NIFTY vs EMA-50 gap each week.

---

## 4. Pool B Specifics (Dip Buyer)

* [ ] **Accumulation Slots:** How many of the 8 maximum slots are currently filled?
* [ ] **Tranche Execution:** Are stocks hitting the T1 (-5%), T2 (-10%), and T3 (-15%) SMA drops properly?
* [ ] **Exits:** Did any stock bounce back above its 200-SMA for 2 consecutive days and trigger a profit exit?
* [ ] **Stuck Positions:** Any stock held > 45 days with no bounce? Note for post-freeze review (do NOT exit manually).

---

## 5. End-of-Period Evaluation (07 July 2026)

*Complete this section when the freeze lifts. Use `results_v5_ml.txt` and `paper_trades.json` as source data.*

### Target KPIs to Hit

| Metric | Target | Actual (fill on 07 Jul) |
|--------|--------|------------------------|
| Pool A Total Return | > NIFTY 50 B&H | |
| Sharpe Ratio | > 0.50 | |
| Max Drawdown | < 15% | |
| Win Rate (closed trades) | > 55% | |
| ML Veto Accuracy | Vetoed stocks underperformed? | |
| Gold Filter Accuracy | Skipped overvalued entries? | |
| Regime Switches | Count Bull↔Bear flips | |

### Post-Freeze Decision Framework

After reviewing the 90-day results, choose one path:

1. **✅ Targets met on all 4 KPIs → Go Live** with ₹5L real capital on Zerodha Kite Connect.
2. **⚠️ Targets met on 3/4 KPIs → Extend paper trading** by 30 days with one targeted fix.
3. **❌ Targets met on < 3 KPIs → Full strategy review** — revisit universe, regime filter, and ML threshold.

---

## 6. Weekly Log (Fill In Each Saturday)

| Week | Date | Regime | Pool A Value | Realized PnL | Top ML Driver | Notes |
|------|------|--------|-------------|--------------|---------------|-------|
| W1 | 12 Apr 2026 | | | | | |
| W2 | 19 Apr 2026 | | | | | |
| W3 | 26 Apr 2026 | | | | | |
| W4 | 03 May 2026 | | | | | |
| W5 | 10 May 2026 | | | | | |
| W6 | 17 May 2026 | | | | | |
| W7 | 24 May 2026 | | | | | |
| W8 | 31 May 2026 | | | | | |
| W9 | 07 Jun 2026 | | | | | |
| W10 | 14 Jun 2026 | | | | | |
| W11 | 21 Jun 2026 | | | | | |
| W12 | 28 Jun 2026 | | | | | |
| **Final** | **07 Jul 2026** | | | | | **Freeze lifts** |

---

## 7. System Architecture Reference (Quick Lookup)

| Component | File | Runs |
|-----------|------|------|
| Main execution engine | `paper_trader.py` | Daily via Task Scheduler |
| Strategy backtester | `momentum_rotation_v5_ml.py` | On-demand |
| Bear dip buyer | `bear_dip_buyer.py` | Daily via Task Scheduler |
| Dashboard | `dashboard.py` | On-demand (`streamlit run dashboard.py`) |
| Execution log | `dummy_broker_logs.json` | Auto-appended each run |
| Portfolio state | `paper_trades.json` | Auto-saved each run |
| Anomaly flags | `anomalies.json` | Auto-generated |
| Telegram alerts | `notifier.py` | Called by `paper_trader.py` |

---

*Last updated: 07 April 2026 — Freeze initiated by Jenil (IITRAM)*
