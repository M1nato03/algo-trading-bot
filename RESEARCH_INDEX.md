# Quantitative Research Index

This document maintains a prioritized index of academic and quantitative finance papers evaluated for the project. It maps each paper to practical algo-system actions, ensuring research translates directly into backtests, metric upgrades, risk filters, or system improvements.

## P0: Core System Upgrades (High Priority)
*These papers actively drive immediate modifications to system infrastructure, risk management, or reporting.*

### Performance vs Turnover: A Story by 4,000 Alphas
- **Concepts**: Turnover sensitivity, slippage drag, cost-adjusted profit factor, edge degradation under real-world friction.
- **Action**: Add turnover, average holding period, trade count, transaction cost sensitivity, and slippage sensitivity metrics to standardized backtest reports.
- **Status**: Implemented (see [standardized_backtest_metrics.py](file:///e:/Python/python_youtube/project/research/standardized_backtest_metrics.py)).
- **Label**: **Metric/reporting upgrade**

## P1: Algorithm Enhancements (Next Up)
*These papers inform the logic of the next generation of predictive models or execution algorithms.*

### Volatility Is (Mostly) Path-Dependent
- **Concepts**: Zumbach effect, path-dependency of volatility, asymmetric reaction to past price trends.
- **Action**: Use later for volatility/regime engine upgrades and Pool B sector-level activation logic to distinguish "Calm Pullbacks" from "Unstable Crashes."
- **Status**: Pending implementation.
- **Label**: **Risk-filter idea**

## P2: Foundational Concepts (Medium Priority)
*These papers provide conceptual frameworks for future strategies.*

### Price Dynamics in a Markovian Limit Order Market
- **Concepts**: Microstructure, limit order book dynamics, quote transition probabilities.
- **Action**: Extract concepts around liquidity, execution probability, and price dynamics for future execution router upgrades.
- **Status**: Research phase.
- **Label**: **Learn only**

### Prediction Market Liquidity & Arbitrage
- **Concepts**: Automated market makers (AMMs), arbitrage constraints, information incorporation speed.
- **Action**: Extract concepts around liquidity, arbitrage, and market efficiency. Might inspire cross-asset pairs trading or mean reversion edge cases.
- **Status**: Research phase.
- **Label**: **Learn only**

## P3: Deep Archive (Low Priority)
*These papers are archived for advanced or theoretical research. Not slated for immediate implementation.*

### FX Dealer Market Making
- **Concepts**: Dealer inventory risk, bid-ask spread optimization in continuous markets.
- **Action**: Archive for later advanced research. Do not implement now.
- **Status**: Archived.
- **Label**: **Ignore for now**

### Multi-Asset Simulation
- **Concepts**: Correlated asset path generation, portfolio-level stress testing.
- **Action**: Archive for later advanced research. Do not implement now.
- **Status**: Archived.
- **Label**: **Ignore for now**

### VIX Smile Calibration
- **Concepts**: Local volatility surfaces, implied volatility skews.
- **Action**: Archive for later advanced research. Do not implement now.
- **Status**: Archived.
- **Label**: **Ignore for now**

### Black-Scholes for Prediction Markets
- **Concepts**: Option pricing models applied to binary event outcomes.
- **Action**: Archive for later advanced research. Do not implement now.
- **Status**: Archived.
- **Label**: **Ignore for now**

---
*Note: Every paper note must end with one of these labels: Implement now, Backtest idea, Metric/reporting upgrade, Risk-filter idea, Learn only, Ignore for now.*
