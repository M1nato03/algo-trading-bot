# Quant Sniper Dynamic v8 — Project Status Brief
**Date:** 2026-04-06

---

## 1. BEAR MARKET MODULE
* **Final Architecture:** The system now utilizes a resilient "Dual-Pool" architecture to handle bear markets efficiently.
    * **Pool A (Core Momentum):** During BULL regimes, runs the core momentum engine. During BEAR regimes (NIFTY < 200 SMA), equity positions are dumped in favor of a **70% GOLDBEES + 30% Bharat Bond (EBBETF0430)** rotation. This provides a safe 5.66% avg return with only a 7.75% max drawdown compared to sitting in 0% yielding cash.
    * **Pool B (Standalone Dip Buyer):** A completely separate, long-term accumulator logic (`bear_dip_buyer_v4.py`) that activates specifically during deep distress. It scales into top fundamental stocks at 5%, 10%, and 15% below their individual 200-SMAs, and exits when the price closes above the 200-SMA for two consecutive days (or hits a 28% hard stop loss). Yields +5.83% avg return natively.
* **Rejected Strategies:** Defensive ETF rotations and complex mean-reversions within the core pool were rejected. Extensive testing proved that simple Cash or a safe Gold/Debt mix vastly outperforms complex equity hedging during protracted bear markets.

---

## 2. BUG FIXES ("The Great Bug Wash")
All 11 HIGH-RISK algorithmic and structural vulnerabilities have been successfully patched as of early April.
* **Bug 1:** Fixed `pos.size == 0` division errors in the mean reversion final engine.
* **Bug 2:** Fixed aggressive dip-buying logic by correcting tranche accumulation thresholds to 0.85/0.75/0.65 in `bear_dip_buyer_v4.py`.
* **Bug 3:** Fixed position sizing in `paper_trader.py` to calculate off Total Equity rather than just available cash, preventing allocation shrinkage over time.
* **Bug 4:** Patched the quarterly trade throttle to allow the Gold/Debt rotation to safely bypass time-locks during sudden bear regime triggers.
* **Bug 5:** Restructured the `dashboard.py` equity model to accurately reflect unrealized P&L using the new `daily_updater.py` structure.
* **Bug 6:** Eliminated data leakage (future peeking) within the Isolation Forest anomaly detection pipeline.
* **Bug 7:** Fixed severe Look-Ahead bias inside the ML threshold optimizer by shifting array tracking to `iloc[i-1]`.
* **Bug 8:** Fixed the XGBoost `.transform()` scaling function failure in the model comparison backtest.
* **Bug 9:** Patched a fatal import crash in `sentiment_filter.py` that would halt executions.
* **Bug 10:** Fixed a double suffix `.NS.NS` ticker error destroying the ML data generation pipeline.
* **Bug 11:** Enforced atomic writing in `ticker_mapper.py` to prevent corrupted JSON read/writes during concurrent processing.

---

## 3. QUALITY FACTOR RESEARCH (Weeks 7-8)
* **Research Findings:** Combining Quality factors with Momentum yielded the highest historical stability. Adding quality guardrails reduced historical max drawdowns from -70% to -62% and boosted CAGR from 14% to 17.95%.
* **Value Factor Verdict:** REJECTED for primary selection. Deep value mathematically opposes momentum. Value is now strictly used as a negative exclusion filter (e.g., rejecting extreme overvaluations like PEG > 2.0). 
* **Implementation:** A sequential filtering architecture is locked in. The engine screens for quality *first*, and only surviving stocks move to the momentum sorting phase.
* **Quality Guardrails:**
  * ROE > 15%
  * Debt/Equity < 0.5
  * OCF/Net Profit > 0.70
  * 5-Year EPS Growth > 0%
* **Current Issue (D/E Threshold):** The strict D/E < 0.5 threshold currently excludes highly liquid, high-momentum PSU Banks (like SBIN, PNB, BANKBARODA). While this protects against leverage blowups, it slightly degrades raw backtested momentum returns by ~5%. 

---

## 4. CURRENT SYSTEM STATUS
* **Paper Trader State:** The system is live but highly defensive. The active portfolio (`paper_trades.json`) is sitting in 100% Cash / Defensive allocations because the broader market regime registered as **BEAR**. 
* **Pool A Logic (Active):** Ready to execute Top 6 momentum rotation weighted by inverse-volatility on a quarterly cycle, but currently locked into its 70/30 Gold/Debt defensive posture.
* **Pool B Logic (Active):** Actively hunting for severe dips across the NIFTY 200 universe, waiting for target stocks to crash below their designated SMA-200 thresholds to deploy capital.
* **IPO Module (Parked):** Data quality issues — parked for later.
* **Pending Decisions:** Deciding whether to relax the Debt/Equity quality threshold from < 0.5 to < 1.0 to safely re-integrate momentum-heavy PSU Banks without onboarding toxic leverage.

---

## 5. NEXT STEPS
* **Decided:** Weeks 7-8 (Factor Research & Quality Integration) are fully completed. The sequential quality-to-momentum pipeline is the definitive structural framework moving forward.
* **Pending (W9-10):** Proceeding immediately to Alphalens factor testing. We must rigorously test the Information Coefficient (IC) of the ROE and D/E factors to ensure they possess true predictive power across out-of-sample data blocks.
* **Roadmap Position:** We are currently entering **Weeks 9-10**.
* *Note: Live API integration via Kite Connect is still slated as the absolute final phase, strictly pending a successful 3-month localized paper trading validation run.*
