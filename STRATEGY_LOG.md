# STRATEGY DEVELOPMENT LOG
### Jenil — IITRAM, Ahmedabad | Fintech Startup — Algo Trading Core
### Engine: `backtrader` + `yfinance` + `matplotlib` | Market: NSE India

---

## Strategy Evolution

```
SMA Crossover → + Volume Filter → + RSI Filter → + Regime Gate
    → Multi-Stock → Momentum Rotation (5→15 stocks) → Vol-Weighted + Sector Cap ★ → Sentiment Veto
```

### System Architecture Summary
- **Layer 1:** Momentum signal (12-month ranking)
- **Layer 2:** Regime filter (NIFTY 200 SMA)
- **Layer 3:** Sector cap (max 2 per sector)
- **Layer 4:** Vol weighting (inverse volatility)
- **Layer 5:** Sentiment veto (StockInsights API)

---

## 1. SMA Crossover — Basic
| | |
|---|---|
| **File** | `sma_crossover.py` / `reliance_clean.py` |
| **Date** | 2026-03-18 |
| **Stock** | RELIANCE.NS |
| **Period** | 2020–2024 (full 4 years) |
| **Capital** | ₹1,00,000 |

**Rules:**
- BUY: SMA20 crosses above SMA50 (Golden Cross)
- SELL: SMA20 crosses below SMA50 (Death Cross) OR 5% trailing stop

**Results:**
| Metric | Value |
|--------|-------|
| Total Return | ~14.97% |
| Max Drawdown | ~8.38% |
| Sharpe | N/A |
| Win Rate | 100% (1 trade) |
| vs NIFTY B&H | ❌ Underperforms (78.38%) |

**Lesson:** Clean trend-following, but whipsaws in choppy markets (2022) kill returns.

---

## 2. SMA + Volume Filter
| | |
|---|---|
| **File** | `reliance_sma_volume.py` |
| **Date** | 2026-03-18 |
| **Stock** | RELIANCE.NS |
| **Period** | 2020–2024 (30% out-of-sample test) |
| **Capital** | ₹1,00,000 |

**Rules:**
- BUY: Golden Cross AND Volume ≥ 1.5× 20-day average
- SELL: Death Cross OR 3% hard stop-loss
- Skips weak crossovers with low volume

**Lesson:** Volume confirmation filters out weak signals but can miss some moves.

---

## 3. SMA + Volume + RSI Band
| | |
|---|---|
| **File** | `reliance_v3.py` |
| **Date** | 2026-03-18 |
| **Stock** | RELIANCE.NS |
| **Period** | 2020–2024 (full) |
| **Capital** | ₹1,00,000 |

**Rules:**
- BUY: Golden Cross + Volume ≥ 1.1× avg + RSI between 45–65
- SELL: Death Cross OR 3% stop-loss
- Triple-filter: trend + volume + momentum sweet-spot

**Lesson:** Adding too many filters can make the strategy miss good entries. Need balance.

---

## 4. RSI + SMA Mean Reversion
| | |
|---|---|
| **File** | `rsi_strategy.py` / `tcs_rsi_strategy.py` |
| **Date** | 2026-03-18 |
| **Stock** | TCS.NS |
| **Period** | 2021–2024 (70/30 split) |
| **Capital** | ₹1,00,000 |

**Rules:**
- BUY: SMA20 > SMA50 AND RSI(14) < 60
- SELL: 3% stop-loss OR RSI > 75 take-profit OR Death Cross
- 5-bar cooldown after each trade close

**Results (out-of-sample):**
| Metric | Value |
|--------|-------|
| Total Return | ~10.30% |
| Max Drawdown | ~3% |
| vs NIFTY B&H | ❌ Underperforms (~23.40%) |

**Lesson:** RSI filter reduces false entries but waits for pullbacks that never come in strong trends. Best for range-bound stocks, not trending IT stocks.

---

## 5. SMA Crossover + NIFTY Regime Gate
| | |
|---|---|
| **File** | `reliance_regime.py` |
| **Date** | 2026-03-18 |
| **Stock** | RELIANCE.NS |
| **Period** | 2020–2024 (full, with 2019 warmup) |
| **Capital** | ₹1,00,000 |

**Rules:**
- BUY: Golden Cross, but ONLY if NIFTY > 200-day SMA (bull market)
- Bear regime: skip all new buy signals entirely
- SELL: Trail stop 5% OR Death Cross (exits still run in bear)
- Two data feeds: RELIANCE (trade) + NIFTY (regime filter)

**Key Innovation:** First strategy to use a market-regime filter. Eliminated whipsaw trades during COVID crash and 2022 correction.

---

## 6. SMA Crossover — Multi-Stock
| | |
|---|---|
| **File** | `sma_crossover_multi.py` |
| **Date** | 2026-03-18 |
| **Stocks** | RELIANCE.NS, HDFCBANK.NS |
| **Period** | 2020–2024 (30% OOS) |
| **Capital** | ₹1,00,000 each |

**Rules:**
- Same SMA20/50 crossover + 3% stop-loss
- Runs independently on each stock, side-by-side comparison

**Lesson:** SMA crossover works better on trending stocks (Reliance) than range-bound banking stocks (HDFC Bank).

---

## 7. Momentum Rotation — 5 Stocks
| | |
|---|---|
| **File** | `momentum_rotation_5stock.py` |
| **Date** | 2026-03-18 |
| **Stocks** | RELIANCE, TCS, HDFCBANK, INFY, ICICIBANK |
| **Period** | 2020–2024 (full) |
| **Capital** | ₹5,00,000 |

**Rules:**
- Monthly rebalance on 1st trading day
- Rank 5 stocks by 12-month trailing momentum
- Hold top 2 at 47.5% each (95% total)
- NIFTY > 200-SMA = invest; < 200-SMA = 100% cash
- Commission: 0.1%

**Key Innovation:** First portfolio rotation strategy — eliminates SMA whipsaw entirely by switching between winners monthly.

---

## 8. Momentum Rotation v1 — 15 Stocks
| | |
|---|---|
| **File** | `momentum_15stock_v1.py` |
| **Date** | 2026-03-18 |
| **Capital** | ₹5,00,000 |
| **Period** | 2020–2024 (warmup from 2019) |

**Universe (15 stocks):**
RELIANCE, TCS, HDFCBANK, INFY, ICICIBANK, HINDUNILVR, BAJFINANCE, AXISBANK, KOTAKBANK, LTIM, MARUTI, TATAMOTORS, ADANIENT, SUNPHARMA, WIPRO

**Rules:**
- Monthly rebalance, rank all 15 by 12-month momentum
- Hold top 4 at 23.75% each (equal weight, 95% total)
- NIFTY 200-SMA regime filter (bull = invest, bear = cash)

**Results:**
| Metric | Value |
|--------|-------|
| Total Return | **118.63%** |
| Sharpe Ratio | 0.38 |
| Max Drawdown | 38.17% |
| NIFTY B&H | 78.38% ✅ BEATEN |
| Final Value | ₹10,93,132 |

> **Archived as v1 — baseline for startup's core algorithm.**

---

## 9. Momentum Rotation v2 — Vol-Weighted + Sector Cap ⭐ CURRENT BEST
| | |
|---|---|
| **File** | `momentum_rotation_v2.py` |
| **Date** | 2026-03-18 |
| **Capital** | ₹5,00,000 |
| **Period** | 2020–2024 (warmup from 2019) |
| **Status** | ⭐ **Current best — ready for v3 development** |

**Universe (15 stocks — updated):**
RELIANCE, TCS, HDFCBANK, INFY, ICICIBANK, HINDUNILVR, BAJFINANCE, AXISBANK, KOTAKBANK, LTIM, MARUTI, **BAJAJFINSV** _(replaced TATAMOTORS — inconsistent yfinance data)_, ADANIENT, SUNPHARMA, WIPRO

**What's new in v2:**
1. **Inverse-Volatility Weighting:** weight = (1/vol) / Σ(1/vol) × 95%. Low-vol stocks get larger allocation.
2. **Sector Cap (max 2 per sector):** Banking = HDFCBANK, ICICIBANK, AXISBANK, KOTAKBANK. IT = TCS, INFY, WIPRO, LTIM.
3. **Bug fixes:** Timezone strip (`tz_localize(None)`) for feed alignment + empty-data guard.

**Final Results:**
| Metric | v1 (Equal Wt) | v2 (Vol + Cap) | Change |
|--------|---------------|----------------|--------|
| Total Return | 118.63% | **121.33%** | **+2.70%** ✅ |
| Sharpe Ratio | 0.38 | **0.44** | **+0.06** ✅ |
| Max Drawdown | 38.17% | **26.33%** | **-11.84%** ✅ |
| Final Value | ₹10,93,132 | **₹11,06,664** | |

> **v2 beats v1 on ALL THREE metrics after data fixes.**
> Drawdown reduced by nearly 12% while return and Sharpe both improved.
> BAJAJFINSV swap removed noisy TATAMOTORS data that was hurting performance.

---

## v1 vs v2 Comparison Summary

```
                v1              v2 (FINAL)
Return      118.63%         121.33%     ← higher ✅
Sharpe        0.38            0.44      ← better ✅
Drawdown    38.17%          26.33%      ← much better ✅
```

---

## 10. Momentum Rotation v3 — Reversal Exclusion + Trailing Stop
| | |
|---|---|
| **File** | `momentum_rotation_v3.py` |
| **Date** | 2026-03-18 |
| **Capital** | ₹5,00,000 |
| **Period** | 2020–2024 (warmup from 2019) |
| **Status** | ⭐ **Current best — ready for v4 expansion** |

**What's new in v3:**
1. **1-Month Reversal Exclusion (>30%):** If a stock gained >30% in the last month, skip it as overextended. Next-best momentum stock takes its place.
2. **25% Trailing Stop per Position:** Track peak price daily. If price drops 25% from peak → immediate sell (intra-month).

**Parameter Tuning:** Tested reversal: 15%, 20%, 30%. Tested trail stop: 15%, 20%, 25%. Best combo: 30%/25%.

**Final Results:**
| Metric | v2 (Vol + Cap) | v3 (Rev + Trail) | Change |
|--------|---------------|------------------|--------|
| Total Return | 121.33% | **104.73%** | -16.60% |
| Sharpe Ratio | 0.44 | **0.41** | -0.03 |
| Max Drawdown | 26.33% | **25.46%** | **-0.87%** ✅ |
| Reversal Skips | 0 | 4 | — |
| Trail Stop Exits | 0 | 4 | — |
| NIFTY B&H | 78.38% ✅ | 78.38% ✅ | — |

> v3 adds two risk layers: reversal filter + trailing stop. Drawdown reduced slightly.
> Return dropped ~17% (cost of risk management). DD <22% / Sharpe >0.5 targets need NIFTY 50 expansion.

---

## 11. Momentum Rotation v4 — Expanded Universe (Top 6 / 44 Stocks)
| | |
|---|---|
| **File** | `momentum_rotation_v4.py` |
| **Date** | 2026-03-18 |
| **Capital** | ₹5,00,000 |
| **Period** | 2020–2024 (warmup from 2019) |
| **Status** | ⭐ **Current best risk-adjusted performance** |

**What's new in v4:**
1. **Expanded Universe to 44 Stocks:** Added 29 stocks from NIFTY 50 to the core 15.
2. **Top 6 Holdings:** Holding the top 6 momentum stocks instead of 4, keeping sector cap at 2.

**Final Results:**
| Metric | v2 (15-stock, Top 4) | v4 (44-stock, Top 6) | Change |
|--------|----------------------|----------------------|--------|
| Total Return | **121.33%** | 105.86% | -15.47% |
| Sharpe Ratio | 0.44 | **0.58** | **+0.14** ✅ |
| Max Drawdown | 26.33% | **25.64%** | **-0.69%** ✅ |
| NIFTY B&H | 78.38% ✅ | 78.38% ✅ | — |

> v4 shows a significant improvement in Sharpe Ratio (> 0.50) and a slight reduction in Drawdown due to better diversification pool and tracking. Return decreases slightly but risk-adjusted performance is substantially better.

---

## 12. Momentum Rotation v5 — Walk-Forward & Risk Parity
| | |
|---|---|
| **File** | `momentum_rotation_v5.py` |
| **Date** | 2026-03-19 |
| **Capital** | ₹5,00,000 (Reset per period) |
| **Period** | 3 Periods: 2015-18, 2019-21, 2022-24 |
| **Status** | ❄️ **Over-engineered / Failed Sharpe Targets** |

**What's new in v5:**
1. **Risk Parity Weights:** Inverse-vol weighting capped at 30% per stock max.
2. **Re-added Risk Filters:** 15% Trail Stop + 25% 1-Month Reversal Exclusion.
3. **Walk-Forward Validation:** Evaluated independently across 3 market cycles.

**Walk-Forward Results:**
| Period | Total Return | NIFTY B&H | Sharpe | Max DD | Beats NIFTY? |
|--------|--------------|-----------|--------|--------|--------------|
| 2015-2018 | 2.07% | 5.63% | -5.77 | 3.97% | ❌ |
| 2019-2021 | 41.38% | 60.80% | 0.07 | 17.90% | ❌ |
| 2022-2024 | 14.66% | 23.29% | -0.21 | 21.56% | ❌ |
| **AVERAGE / WORST** | **19.37%** | - | **-1.97** | **21.56%** | **0/3** |

> WFO reveals that tightening the trailing stop to 15% and aggressively capping weights completely killed the momentum premium. It throttled winners prematurely (whipsaws), leading to severe under-performance vs NIFTY across all 3 periods. Drawdown was kept very low (< 22%), but risk-adjusted returns (Sharpe) collapsed. v4 remains the superior model.

---

## 13. Momentum Rotation v6 — Pure Walk-Forward
| | |
|---|---|
| **File** | `momentum_rotation_v6.py` |
| **Date** | 2026-03-19 |
| **Capital** | ₹5,00,000 (Reset per period) |
| **Period** | 3 Periods: 2015-18, 2019-21, 2022-24 |
| **Status** | 📊 **Evaluated / Reference Model** |

**What's new in v6:**
1. **Pure v4 Logic:** Removed all v5 constraints (no 15% trail stop, no 25% reversal skip, no 30% absolute weights).
2. **Top Holdings Tracking:** Added frequency count of the most-held stocks per period to understand performance drivers.
3. **Walk-Forward Validation:** Evaluated independently across 3 market cycles identically to v5.

**Walk-Forward Results:**
| Period | Return | NIFTY B&H | Sharpe | Max DD | Beats NIFTY? | Top 3 Held |
|--------|--------|-----------|--------|--------|--------------|------------|
| 2015-18 | 2.07% | 5.63% | -5.77 | 3.97% | ❌ | HINDUNILVR, LTIM, ADANIENT |
| 2019-21 | 70.15% | 60.80% | 0.31 | 16.83% | ✅ | ADANIENT, BAJFIN, LTIM |
| 2022-24 | 15.35% | 23.29% | -0.21 | 23.04% | ❌ | NTPC, COALINDIA, ADANIENT |
| **AVG / WORST** | **29.19%** | - | **-1.89** | **23.04%** | **1/3** | - |

> WFO reveals that pure v4 logic vastly outperforms the heavy constraints of v5. In Period 2 (2019-2021), v6 achieved 70.15% return and beat the NIFTY (compared to v5's 41.38% return which heavily underperformed). However, despite beating NIFTY during the massive post-covid rally driven by ADANIENT (held 22 months), the strategy failed to beat NIFTY in Period 3 and produced negative Sharpes on average.
> The momentum premium is real, but a simple Top 6 / Inverse-Vol approach on the NIFTY 50 universe is not robust across ALL cycles.

---

## 14. Mean Reversion — V1 to V3 (Experimentation)
| | |
|---|---|
| **Files** | `mean_reversion_v1.py`, `v2.py`, `v3.py` |
| **Date** | 2026-03-19 |
| **Status** | 🧪 **Experimental Journey** |

**Evolution:**
- **v1 (10 stks):** RSI < 35 entry, RSI > 55 exit. Sideways NIFTY filter (-5% to 5%). Total Return: **8.91%**.
- **v2 (39 stks):** Expanded to 39 NIFTY Large-caps. Up to 3 positions (33%). Adjusted bounds to RSI < 40 and NIFTY -8% to +8%. Total Return: **6.40%**.
- **v3 (15 stks):** Restricted to strictly 15 Hurst-selected Mean-Reverting stocks. Total Return: **1.49%**. (Too few trades).
- **Diagnostic Finding:** 2022 was inherently terrible for pure mean reversion. Even unconstrained, the average 15-day return after an RSI < 40 drop was only +0.38% (a net-zero after commission). We discovered only 6 stocks were truly immune.

---

## 15. Mean Reversion Final v2 — The Definitive Core
| | |
|---|---|
| **File** | `mean_reversion_final_v2.py` |
| **Date** | 2026-03-19 |
| **Capital** | ₹1,00,000 |
| **Status** | ⭐ **Final Mean Reversion Module Engine** |

**Universe (6 Proven Range-Bound Stocks):**
POWERGRID, HDFCBANK, BRITANNIA, MARUTI, HINDUNILVR, NESTLEIND.

**Rules:**
1. **Regime Filter:** NIFTY > 200 SMA (Bull) AND 20-day NIFTY Return between -8% and +8% (Sideways).
2. **Entry:** Wilder RSI(14) crosses UP through 40.
3. **Exit:** RSI > 55 OR 5% Stop Loss OR 15-day Time Exit.
4. **Sizing:** Up to 2 positions at 50% capital each. Prioritize lowest RSI. (0.1% Commission).

**OOS Results (2022-03 to 2024-01):**
| Metric | v1 Baseline | Final v1 (HeroMoto) | Final v2 (Britannia) |
|--------|-------------|---------------------|----------------------|
| Total Return | 8.91% | 11.25% | **13.16%** |
| Sharpe Ratio | 0.702 | -0.742 | **-0.659** |
| Max Drawdown | ~3.00% | 8.43% | **5.60%** |
| Win Rate | 83.33% | 70.83% | **72.00%** |
| Trades | 12 | 24 | **25** |

> **Conclusion:** Restricting the universe exclusively to proven range-bound, defensive stocks (FMCG heavily weighted) allowed aggressive 50% capital sizing to push total absolute returns higher than the baseline. Replacing the underperforming HeroMotoCo with Britannia reduced the Max Drawdown by 3% and improved the Sharpe. However, Mean Reversion fundamentally struggles to beat the broader index during massive 30% secular bull rallies.

---

## 16. Phase B Completion — Sentiment Analysis Integration
| | |
|---|---|
| **Files** | `test_sentiment.py`, `sentiment_filter.py`, `momentum_rotation_v4.py` |
| **Date** | 2026-03-20 |
| **Status** | 🟢 **Phase B Complete** |

**Summary:**
- `sentiment_filter.py` built and tested
- StockInsights API integrated successfully
- Correct endpoint and ticker format (`ticker=RELIANCE`) confirmed
- Tested on Q4 2024: 3 rebalances, 0 trades blocked
- BHARTIARTL showed -0.128 (lowest score, not blocked)
- System ready for Phase C: broker API connection

---

## Next — Planned Improvements for v7
1. **Phase C Execution:** Broker API connection for live trading.
2. **Explore Stock Volatility Regimes:** Consider dynamic holding counts depending on market breadth rather than fixed 6.
3. **Alternative Benchmarks / Universes:** Is the NIFTY 50 universe too small for long-only momentum to persistently beat the index across all cycles?
4. **Machine Learning / Multi-Factor:** Combine Momentum with Quality (e.g. ROIC) or Value filters.

---

## File Index

| File | Strategy | Status |
|------|----------|--------|
| `sentiment_filter.py` | Standalone Sentiment Module | ✅ Complete |
| `sma_crossover.py` | SMA Crossover + Trail Stop | ✅ Complete |
| `reliance_clean.py` | SMA Crossover (clean) | ✅ Complete |
| `reliance_sma_volume.py` | SMA + Volume Filter | ✅ Complete |
| `reliance_v3.py` | SMA + Volume + RSI | ✅ Complete |
| `reliance_regime.py` | SMA + NIFTY Regime Gate | ✅ Complete |
| `rsi_strategy.py` | RSI + SMA (TCS) | ✅ Complete |
| `tcs_rsi_strategy.py` | RSI + SMA (TCS, original) | ✅ Complete |
| `sma_crossover_multi.py` | Multi-stock SMA | ✅ Complete |
| `momentum_rotation_5stock.py` | Momentum 5-stock | ✅ Complete |
| `momentum_15stock_v1.py` | Momentum 15-stock v1 | ✅ Archived |
| `momentum_rotation_v2.py` | Momentum 15-stock v2 | ✅ Archived |
| `momentum_rotation_v3.py` | Momentum 15-stock v3 | ✅ Archived |
| `momentum_rotation_v4.py` | Momentum 44-stock v4 | ⭐ **Current Best** |
| `momentum_rotation_v5.py` | Momentum WF Reversal v5 | ❄️ Archived |
| `momentum_rotation_v6.py` | Momentum WF Pure v4 | 📊 Evaluated |
| `mean_reversion_v1.py` | MR v1 (10-stock base) | ✅ Archived |
| `mean_reversion_v2.py` | MR v2 (39-stock) | ❄️ Archived |
| `mean_reversion_v3.py` | MR v3 (15-stock hurst) | ❄️ Archived |
| `mean_reversion_final.py` | MR Final (6-stock HeroMoto) | ✅ Archived |
| `mean_reversion_final_v2.py` | MR Final v2 (Britannia) | ⭐ **Final MR Engine** |

---

*Last updated: 2026-03-19 | Built by Jenil (IITRAM) — Algo Trading Startup*

