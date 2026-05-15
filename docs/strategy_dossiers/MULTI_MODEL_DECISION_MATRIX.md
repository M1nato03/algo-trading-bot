# Multi-Model Decision Matrix

**Status:** research‑only documentation (no production impact)

---

| Market Environment | Environment Definition | Preferred Model | Secondary Model | Models to Reduce/Disable | Required Checks | Risk Note |
|---|---|---|---|---|---|---|
| **CLEAN_BULL_LOW_VOL** | NIFTY > SMA50 & SMA200, vol20/vol60 < 0.9, strong uptrend, liquidity ample. | Config 466 Breakout | Low‑Vol Sector Rotation | Pool B Dip Buyer (bear) | NIFTY > SMA50 & SMA200, vol20/vol60 < 0.9, volume ≥ 1.5× avg, Data Quality OK. | Breakout whipsaw risk low, but monitor sudden volume spikes. |
| **BULL_HIGH_VOL** | NIFTY > SMA200, vol20/vol60 > 1.1, trend still bullish but volatility elevated. | Low‑Vol Sector Rotation (defensive) | Config 466 Breakout (with stricter filters) | Pool B Dip Buyer (bear) | Volatility guard (>1.1) active, Market Regime Critic bullish, Corporate Action Guard pass. | Higher false‑breakout probability; use tighter stops. |
| **WEAK_BULL_CHOP** | NIFTY > SMA200, NIFTY < SMA50, sector leadership rotates > 2 times/mo, vol20/vol60 ≈ 1.0. | Low‑Vol Sector Rotation | Config 466 Breakout Quality Filter + Market Regime Critic | Pool B Dip Buyer (bear) | Check sector‑leadership persistence, vol20/vol60 ≈ 1.0, Data Quality Agent pass. | High churn; cash‑drag risk – preserve cash when signal quality drops. |
| **BEAR_OR_CORRECTION** | NIFTY < SMA200, regime = BEAR, drawdown > 5 %. | Pool B Dip Buyer | Market Regime Critic, Data Quality Agent | Config 466 Breakout, Low‑Vol Sector Rotation (optional) | Regime = BEAR, breadth negative, corporate‑action guard clean. | Concentration risk in falling sectors; enforce position‑size caps. |
| **SECTOR_DIP** | Overall market neutral, specific sector breadth negative, sector SMA200 down, vol moderate. | Pool B Dip Buyer (sector‑focused) | Low‑Vol Sector Rotation (sector filter) | Config 466 Breakout, Low‑Vol Sector Rotation (broad) | Sector dip flag, sector‑specific corporate‑action guard, Data Quality OK. | Sector‑specific fundamentals may lag; watch for stale earnings releases. |
| **UNSTABLE_CRASH** | NIFTY sharply below SMA200, vol20/vol60 > 1.5, crash flag active. | Data Quality Agent + Corporate Action Guard + Reverse DCF (defensive valuation) | Market Regime Critic | Config 466 Breakout, Low‑Vol Sector Rotation, Pool B Dip Buyer | Extreme volatility guard, data‑integrity checks, corporate‑action guard. | Preserve cash, avoid any trading; use as a safety‑net diagnostic only. |

---

> **Research‑only disclaimer** – This matrix is documentation for model selection during research runs. It does **not** modify any production code, JSON state, or execution pipeline.
