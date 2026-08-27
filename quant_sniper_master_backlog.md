# Quant Sniper v8 - Master Architecture & Backlog

> ⚠️ **SUPERSEDED 2026-05-11.** Its items live in `E:/Python/quant_panel/tasks.jsonl` and the generated `TASKS.md`, where each state has been **verified against the code** instead of trusting a claimed status. Kept for the audit trail — all 39 items were absorbed; none were ever ticked off in this file.

## 1. Current State (The Apex Predator)

* **Status:** Achieved 10.30% Net OOS Return with Max Drawdown of -8.06%. Live daily scanner (Phase 14) is operational.
* **Core Engine:** XGBoost Classifier (`Is_Prof_20D` target).
* **Execution Logic:** 20-Day Horizon, Max 10 Positions, 10% Flat Allocation, 3.0x ATR TP / 2.0x ATR SL.

---

## 2. The 39-Feature Backlog (Pending Implementation)

### 🧠 Phase A: AI & Alpha Engineering (The Brain)

1. [ ] **The Markov Regime Engine:** HMM to classify market states (Bull/Bear/Chop) and physically disconnect the bot during low-volatility chop.
2. [ ] **The Grid/Sector Matrix:** Split the single model into three distinct brains specifically trained for Small-Cap, Mid-Cap, and Large-Cap dynamics.
3. [ ] **Delivery Percentage Z-Score:** Ingesting NSE daily delivery volume data as a core XGBoost feature to track institutional accumulation.
4. [ ] **Walk-Forward Optimization:** Build an automated script that re-trains the XGBoost model on the first of every month with the newest data to prevent alpha decay.
5. [ ] **Feature Importance Telemetry:** Integrate SHAP values into the dashboard so we can see *why* the AI picked a stock (e.g., "70% due to RSI, 30% due to Sector").
6. [ ] **Earnings Calendar Blacklist:** Automatically block buy signals for any stock that has an earnings report scheduled within the 20-day holding period.
7. [ ] **Global Macro Proxies:** Feed overnight S&P 500 futures and Brent Crude oil prices into the daily scanner to adjust morning entry probabilities.
8. [ ] **FII / DII Net Flow Ingestion:** Use Foreign/Domestic Institutional cash flow data as a macro regime filter.
9. [ ] **SMOTE for Crash Data:** Synthetically over-sample historical market crashes (like 2020) so the AI learns how to short/hedge better during black swans.
10. [ ] **Sentiment Analysis Module:** Hook up a basic NLP model to scrape daily financial news headlines for our 50 tickers.

### 🛡️ Phase B: Risk Management & Portfolio Logic (The Shield)

11. [ ] **Kelly Criterion Position Sizing:** Replace the "flat 10%" rule with dynamic sizing based on the AI's exact probability score.
12. [ ] **Dynamic ATR Multipliers:** Shrink the Stop-Loss from 2.0x to 1.5x automatically when the India VIX spikes above 20.
13. [ ] **Portfolio Heat Check (Correlation Penalty):** Prevent the bot from buying 5 Bank stocks at the same time to avoid catastrophic sector risk.
14. [ ] **Trailing Stop-Loss Activation:** Once a trade hits +1.5R (halfway to Take-Profit), automatically move the Stop-Loss up to breakeven.
15. [ ] **Maximum Drawdown Killswitch:** If the overall Pool A portfolio drops by 10% in a month, hard-stop all trading instantly.
16. [ ] **Beta-Hedging Module:** If the bot is maxed out at 10 long positions, automatically buy 1 NIFTY put option to hedge the beta exposure.
17. [ ] **Value-at-Risk (VaR) Calculator:** Display the 99% daily portfolio VaR on the React dashboard.
18. [ ] **Slippage & Friction Monte Carlo:** A dashboard tool to stress-test our current portfolio against extreme bid/ask spreads.

### ⚙️ Phase C: Execution & Broker Routing (The Hands)

19. [ ] **The Options/Derivatives Layer:** Shift from buying Cash Equity to buying defined-risk Call/Put options for capital leverage.
20. [ ] **Zerodha Kite API Integration:** The final bridge to route our JSON trade sheet directly to a live Indian broker.
21. [ ] **Upstox API Fallback:** A redundant broker connection in case Zerodha's API goes down at 9:15 AM.
22. [ ] **Asynchronous Order Execution:** Fire all 10 buy/sell orders in parallel so we don't suffer from sequential slippage at the market open.
23. [ ] **Limit vs. Market Dynamic Routing:** If the ATR is high, use Limit orders; if momentum is explosive, cross the spread with Market orders.
24. [ ] **End-of-Day PnL Reconciliation:** A script that checks the broker's ledger against our local `paper_trades.json` to ensure they match perfectly.
25. [ ] **Automated Rollover:** Logic to roll over derivative contracts if the 20-day holding period crosses the monthly expiry Thursday.
26. [ ] **Telegram/Discord Webhooks:** Push the 4:30 PM JSON Trade Sheet directly to your phone as a chat message.
27. [ ] **"Paper Trade" vs "Live Trade" Master Toggle:** A hardcoded switch in the `.env` file to ensure we never accidentally send real orders during testing.

### 💻 Phase D: React Dashboard UI/UX (The Eyes)

28. [ ] **Live Equity Curve Charting:** Hook up `Chart.js` or `Recharts` to draw our PnL curve over time.
29. [ ] **AI Probability Heatmap:** A visual matrix showing the entire Nifty 50 turning green or red based on the daily scanner scores.
30. [ ] **Manual Override Buttons:** Add a "Liquidate Now" button on the UI to manually override the AI and sell a position immediately.
31. [ ] **Strategy Tear Sheet Generator:** A button to export the current Pool A performance to a professional PDF report (like institutional quants use for investors).
32. [ ] **Tax Accounting Export:** Export closed trades to a CSV formatted specifically for Indian short-term capital gains tax (STCG).
33. [ ] **Dark Mode / Light Mode Toggle:** Essential developer UI.
34. [ ] **Mobile-Responsive CSS:** Ensure the Trade Sheet table looks clean on a phone so you can check it while away from the terminal.
35. [ ] **Pool B (Control Group):** Set up a simultaneous Pool B that just buys and holds the Nifty 50 so we have a live benchmark to compare against Pool A.

### 🔬 Phase E: Advanced Mechanics (The Future)

36. [ ] **Tick-Level Order Book Imbalance:** Ingest Level 2 data to see if algorithms are spoofing the bid/ask before we enter.
37. [ ] **Dividend Yield Adjustments:** Ensure the backtester and live PnL account for dividends paid during the 20-day holding period.
38. [ ] **Sector Rotation Momentum Tracker:** A dashboard widget that shows which of the 14 NSE sectors money is currently flowing into.
39. [ ] **Pairs Trading / Statistical Arbitrage:** A separate module to look for mean-reversion trades (e.g., Long HDFC / Short ICICI) when they diverge from historical norms.

---

## 3. Master Backlog Priority Briefs

### 1. The Hidden Markov Regime Engine

**The Concept:** Implement a mathematical model to detect the current market state: High Volatility Uptrend, High Volatility Downtrend, or Low Volatility Chop.

**The Goal:** Automatically physically disconnect the XGBoost bot and sit in cash when the engine detects a Chop regime, saving us from false breakout bleed.

### 2. The Options/Derivatives Layer

**The Concept:** Upgrade the execution engine to stop buying pure Cash Equity shares and start buying defined-risk Options contracts based on the AI's directional signals.

**The Goal:** Achieve asymmetric leverage while keeping max downside strictly capped to the premium paid.

### 3. The Grid/Sector Matrix (Multi-Brain Setup)

**The Concept:** Split the single apex predator brain into three distinct models specifically trained on Small Cap, Mid Cap, and Large Cap price action.

**The Goal:** Stop forcing the AI to use the same logic for a volatile small-cap stock as it does for a slow-moving giant like Reliance, capturing better alpha in each tier.
