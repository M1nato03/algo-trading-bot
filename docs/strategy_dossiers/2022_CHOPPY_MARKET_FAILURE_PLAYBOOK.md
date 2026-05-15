# 2022 Choppy Market Failure Playbook

**Status:** research‑only documentation (no code changes, no production impact)

---

## 1. What the 2022 environment looked like
- **NIFTY** was **above its SMA200** ~66% of the time, indicating a long‑term bullish backdrop.
- The index **frequently fell below SMA50** (only ~45% of days), showing short‑term weakness and frequent crossovers.
- **Sector leadership rotated aggressively** – the top‑performing sector changed month‑to‑month, with no single sector dominating for more than a few weeks.
- **Breakout clusters failed**: dozens of 52‑week‑high breakout signals produced small, rapidly reversed moves.
- **Volatility** stayed moderate (vol20/vol60 ≈ 0.96) – not a panic spike, but enough to erode breakout momentum.

---

## 2. Why Config 466 failed
- Config 466 relies on **strong trend alignment (SMA50 / SMA200)** and **high‑volume breakouts**.
- In 2022 the index was often **above SMA200 but below SMA50**, breaking the trend‑alignment assumption.
- The market was **choppy**, so many breakouts lacked follow‑through, leading to a high **whipsaw rate** and negative excess return (‑9 % vs NIFTY).
- **Portfolio constraints** (limited slots, modest position sizing) amplified the impact: many low‑quality signals crowded the limited positions, increasing friction and cash drag.

---

## 3. Why the baseline sector‑rotation model failed
- The baseline sector‑rotation model selects sectors purely on **relative strength** without any volatility guard.
- During 2022 the **leadership rotated** quickly, causing the model to flip exposure each month and suffer drawdowns when a newly‑chosen sector stalled.
- **Failure-Diagnostics Result:** Plain sector rotation is not enough to solve 2022. It frequently "chased" unstable sector rebounds in Technology and Real Estate, leading to a -7.06% return (vs +4.41% for NIFTY).
- No **defensive filter** prevented exposure to high‑volatility sectors that underperformed the benchmark.

---

## 4. Why the LOW‑VOL sector‑rotation helped
- Adding a **low‑volatility filter** (`LOW_VOL_SECTOR_FILTER`) removed the most unstable sectors from the rotation basket.
- The filtered variant reduced **churn** and limited exposure to choppy, high‑vol sectors, cutting the 2022 excess loss from ‑11 % to roughly **‑4.7 %** (Return: -0.31%).
- While it significantly reduced the damage and lowered the drawdown, it still did not beat NIFTY, proving that sector selection alone cannot overcome a hostile index grind.

---

## 5. Warning signs (early indicators)
- **NIFTY > SMA200** but **NIFTY < SMA50** for a sustained period.
- **High sector‑switching rate** – the top‑3 sectors change more than twice within a month.
- **Failed breakout clusters** – > 10 breakout signals in a week produce net negative P&L.
- **High‑vol sector rebounds** – sectors with vol20/vol60 > 1.1 repeatedly post‑breakout losses.

---

## 6. Suggested system behaviour
- **Reduce breakout aggressiveness**: tighten volume‑persistence and require a confirm‑close after the breakout day.
- **Prefer low‑vol sector exposure**: apply the LOW‑VOL filter as a default during choppy regimes.
- **Avoid high‑vol rebound chasing**: filter out sectors where volatility is rising above the 1‑month average.
- **Preserve cash** when no stable leadership is detected; allocate to a **benchmark‑participation sleeve** (e.g., NIFTY‑ETF) instead of forced breakouts.

---

## 7. What model to build later
- **Defensive cash / low‑vol allocation model** – **Priority research direction.** A rule‑based overlay that shifts capital to cash or low‑vol sectors when the warning signs appear.
- **Sector‑leadership persistence filter** – quantify how long a sector stays on‑top; only allocate if the persistence metric exceeds a threshold (e.g., 30 days).

---

## 8. Research‑only disclaimer
> This playbook is **research documentation only**. It does **not** modify any production code, JSON state, or universe files. No live‑trading or broker calls are performed. All suggested behaviours are to be prototyped in a research‑only environment before any production consideration.
