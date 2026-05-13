# Supertrend Strategy Research Decision Note

**Date:** 2026-05-12
**Status:** **REJECTED AS STANDALONE ENTRY STRATEGY**
**Decision:** Supertrend will be utilized exclusively as a **confirmation feature** within multi-factor strategies and ML models.

---

## 1. Summary of Tested Variants (A-J)

Across the NIFTY 200 universe (5-year window, 20bps cost, 10bps slippage), we evaluated 10 variants:

| Variant | Logic | Result |
|:---|:---|:---|
| **A** | **Supertrend Only** | High whipsaw, low win rate (38%). |
| **B** | **Supertrend + SMA200** | Better PF (1.68), but still vulnerable to choppy regimes. |
| **C** | **Supertrend + Market Regime** | Heavy lag; underperformed Variant B. |
| **D** | **Supertrend + Volume Surge** | **Best Variant (PF 1.85, Avg Ret 3.28%)**. |
| **E** | **Supertrend + ATR Trailing Stop** | Improved median return but reduced total profit. |
| **F** | **Supertrend + ADX14 > 20** | Significant reduction in trades; "Double Lag" problem. |
| **G** | **Supertrend + Strong ADX (>25)** | Entered trends too late; performance degraded. |
| **H** | **Supertrend + ADX + Volume** | Strong signal but very low trade frequency. |
| **I** | **Supertrend Pullback Entry** | **Failed (Win Rate 24%, 68% Whipsaw)**. Caught "falling knives." |
| **J** | **Supertrend + 5d Cooldown** | Incremental improvement in risk; reduced rapid whipsaws. |

---

## 2. The Winning Configuration: Variant D
**Variant D (Supertrend + Volume Surge)** outperformed all others by requiring institutional conviction (Volume > 1.5x average) alongside the price flip. This filter effectively removed "ghost breakouts" and focused on high-momentum thrusts.

---

## 3. Why Standalone Supertrend Failed
1. **Low Win Rate (33% - 38%):** Even with filters, it relies on rare, massive runs to offset frequent small losses.
2. **Negative Median Trade:** Most trades resulted in a loss, making the equity curve mentally difficult for retail investors.
3. **Whipsaw & Drawdown:** High sensitivity to local volatility leads to premature exits and "sawtooth" equity behavior.
4. **The Lagging Issue:** As a trend-following indicator, price has often already moved 5-10% before the signal flips.

---

## 4. Why ADX and Pullbacks Didn't Save It
* **ADX Double Lag:** Combining two lagging indicators (Supertrend and ADX) resulted in entering trades right as they were becoming overextended.
* **Pullback Weakness:** Buying pullbacks based on a lagging channel (without structural support/demand zone filters) often caught stocks during a legitimate trend breakdown.

---

## 5. Implementation Strategy Going Forward
Supertrend will **not** be used for primary entry. Instead, it will be integrated into the **feature_registry.json** for use in:
1. **Binary Confirmation:** Use `supertrend_direction` as a gate for other momentum signals.
2. **Volume-Confirmed Thrusts:** Focus on signals where `supertrend_volume_confirmed` is true.
3. **Risk Sizing:** Use `supertrend_stop_distance_pct` to dynamically reduce position size on wide-stop entries.
4. **Safety Gates:** Enforce `cooldown_active_after_exit` to prevent revenge trading or "wash" trades in choppy zones.

---

## 6. Recommendation
**No production integration as an entry generator.** Revisit during the **Pool A multi-factor scoring phase** to use these as inputs for the XGBoost meta-classifier.

---
*Research synthesized by Antigravity AI Engine.*
