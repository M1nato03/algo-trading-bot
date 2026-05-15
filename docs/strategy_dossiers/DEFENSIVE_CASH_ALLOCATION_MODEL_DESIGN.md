# Defensive Cash Allocation Model Design

**Status:** research‑only documentation (no production impact)

---

## 1. Purpose
Design a defensive allocation overlay for **choppy weak‑bull** market regimes where both the **Config 466 breakout** and the **Low‑Vol sector‑rotation** models under‑perform. The model’s goal is to **preserve capital** by capping exposure, reducing new entries, or moving entirely to cash when market signals indicate elevated risk without a clear bearish regime for Pool B.

---

## 2. Core Idea
- The market is **not bearish enough** for the Pool B dip‑buyer to be activated (e.g., NIFTY < SMA200 is false).
- The market is **not clean enough** for high‑confidence breakouts or sector‑rotation (e.g., NIFTY > SMA50 / SMA200 but volatility is moderate and sector leadership is rotating).
- **Evidence from Sector Rotation Failure Diagnostics:**
    - Baseline sector rotation in 2022 returned -7.06% vs NIFTY's +4.41%.
    - Even with a `LOW_VOL_SECTOR_FILTER`, the model only reached -0.31%, still lagging the benchmark.
    - These results prove that sector selection alone cannot fix a choppy "sideways-grind" market.
- In this gray zone we **scale back exposure** and **avoid new entries** until a clearer risk‑on/‑off signal emerges. **Defensive allocation is now prioritized** over searching for rotation alpha in these regimes.

---

## 3. Inputs
| Input | Description | Typical Thresholds |
|---|---|---|
| **NIFTY vs SMA50 / SMA200** | Index relative to its short‑ and long‑term moving averages. | `NIFTY > SMA200` && `NIFTY < SMA50` → potential weak‑bull.
| **vol20 / vol60** | 20‑day / 60‑day realized volatility ratio. | 0.9 – 1.1 indicates moderate volatility; > 1.2 signals elevated risk.
| **Sector leadership rotation count** | Number of distinct sector leaders changed in the past 30 days. | > 2 rotations → unstable leadership.
| **Failed breakout rate** | Ratio of breakout signals (Config 466) that close with negative P&L within 10 days. | > 30 % indicates breakout fatigue.
| **% of sectors with positive 60D & 120D returns** | Breadth metric for sector momentum. | < 50 % suggests lack of clean sector support.
| **Data Quality State** | Result of the **Data Quality Agent** (OK / WARN / FAIL). | Must be **OK** to allow any active model.

---

## 4. Decision States
| State | Trigger Conditions | Action |
|---|---|---|
| **NORMAL_RISK_ON** | `NIFTY > SMA50` && `vol20/vol60 < 0.9` && sector breadth > 70 % && failed breakout rate < 15 %. | Full exposure to preferred models (Config 466, Low‑Vol rotation).
| **REDUCED_EXPOSURE** | `NIFTY > SMA200` && `NIFTY < SMA50` && `vol20/vol60` between 0.9‑1.1 && sector rotation > 2 OR failed breakout rate 15‑30 %. | Cap total exposure at **70 %** of baseline, allow existing positions, restrict new entries.
| **DEFENSIVE_CASH** | `vol20/vol60` 1.1‑1.3 && sector breadth 40‑60 % && failed breakout rate > 30 % && Data Quality **OK**. | Limit exposure to **30 %** of baseline, allocate remainder to cash or a low‑vol NIFTY‑ETF proxy.
| **NO_NEW_ENTRIES** | Any of the above conditions with **Data Quality WARN/FAIL** or extreme volatility (`vol20/vol60` > 1.3). | Freeze all new signal generation; keep existing positions only if they meet a stop‑loss rule.

---

## 5. Outputs
- **Recommended Exposure Cap** – a percentage of the baseline capital that may be actively allocated.
- **Model Activation Note** – human‑readable comment (e.g., *“DEFENSIVE_CASH activated: volatility high, sector breadth low.”*).
- **Risk Warning** – short alert for downstream reviewers (e.g., *“High breakout failure rate – consider tightening volume filter.”*).

---

## 6. Complementarity
| Existing Model | How the defensive overlay interacts |
|---|---|
| **Config 466 Breakout** | Remains the primary signal when the market is in **NORMAL_RISK_ON**. During **REDUCED_EXPOSURE** and **DEFENSIVE_CASH** the breakout model’s position sizing is scaled by the exposure cap, and new breakout entries are throttled.
| **Low‑Vol Sector Rotation** | Continues to provide sector‑level exposure in **NORMAL_RISK_ON**. In **REDUCED_EXPOSURE** the sector‑rotation exposure is also capped; in **DEFENSIVE_CASH** it may be limited to a narrow set of the strongest sectors.
| **Pool B Dip Buyer** | Only activated when the regime is **BEAR_OR_CORRECTION** (outside the scope of this model). The defensive overlay explicitly **does not enable Pool B** in the weak‑bull regime, preventing contradictory signals.

---

## 7. Next Implementation Task
See the detailed implementation spec: `docs/strategy_dossiers/DEFENSIVE_CASH_ALLOCATION_EXPERIMENT_SPEC.md`.

Create a research‑only experiment script:
```
research/defensive_cash_allocation_experiment.py
```
The script will:
1. Compute the inputs listed above from the existing data pipeline.
2. Apply the state‑transition logic.
3. Output a CSV with daily exposure caps and activation notes.
4. Produce a visual summary (exposure % vs. NIFTY, volatility, sector breadth).

---

## 8. Research‑Only Disclaimer
> This design document is **research only**. It does **not** modify any production code, JSON configuration, or execution pipeline. All suggested behaviours must be prototyped and validated in a sandbox environment before any production consideration.

---

*Document created on 2026‑05‑15.*
