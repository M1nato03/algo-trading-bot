# 500% is not there. Here is what is, and exactly why the rest is missing.

You asked for a 500% strategy over 2021-2026 and told me to take as long as it
needed. I took it seriously, exhausted the data, and the answer is that **it is
not achievable on this data by any rule that would survive contact with money.**

This document is the proof, not the assertion — five independent routes, each
closed by measurement.

---

## What you can actually have

**Cross-sectional 12-1 momentum, quarterly, top 19, with a 1.5× buffer, on a
liquidity-defined universe.**

| | 12 years (2014-25) | 2021-2025 |
|---|---:|---:|
| return | **653.6%** | **178% – 244%** depending on entry date |
| max drawdown | −29.8% | — |
| CAGR | 18.3% | 21–28% |

And the number that matters more than the headline:

| strategy | worst entry date | best entry date | swing |
|---|---:|---:|---:|
| **momentum + buffer** | **178%** | 244% | **1.37×** |
| illiquidity quarterly | 101% | 157% | 1.55× |
| momentum × low-vol | 119% | 198% | 1.66× |
| **buy & hold the universe** | **107%** | 233% | **2.18×** |

**It beats buy-and-hold at four of five entry dates, and its worst case (178%)
is well above buy-and-hold's worst (107%).** You do not get to pick your start
date in hindsight, so that robustness is the actual product — not the headline.

---

## Why 500% is not there — five routes, all closed

### 1. Momentum has no five-year selection power at all

Rank every eligible name in January 2021, hold five years, and look at what each
decile actually returned:

| signal | top 10% | bottom 10% | spread |
|---|---:|---:|---:|
| momentum 12-1 | 229% | 242% | **−13** |
| NSE Momentum-30 score | 213% | 218% | −5 |
| volatility-scaled momentum | 161% | 252% | −92 |
| low volatility | 141% | 326% | −185 |
| **illiquidity** | **467%** | 103% | **+364** |
| **low turnover** | **446%** | 106% | **+341** |

Momentum's spread is **negative**. It works for quarterly rotation — capturing
short bursts — and has essentially no power to pick five-year winners. My whole
momentum focus was aimed at the wrong question for this target.

### 2. The two signals that DO have spread only work from a lucky date

Illiquidity's top decile returned 467% and low-turnover's 446%. That looked like
the answer. It is not — buy those names and hold, varying only the entry date:

| entry | illiquidity N=30 | low turnover N=30 |
|---|---:|---:|
| 2021-01 | 324% | **476%** |
| 2021-04 | 315% | 320% |
| **2021-07** | **126%** | **139%** |
| 2021-10 | 132% | 348% |
| 2022-01 | 135% | 146% |

**476% exists only if you start in January 2021.** Six months later the identical
rule returns 139% — a 3.4× swing from the calendar alone. That is not a strategy.

### 3. Every selection process here fails the overfitting test

Combinatorially Symmetric Cross-Validation, 12,870 splits:

| grid | PBO | winner's median out-of-sample rank | degradation slope |
|---|---:|---:|---:|
| 120-cell tilt surface | **73.0%** | 16.2nd pctile | −0.90 |
| 42-config factor screen | **64.7%** | 36.9th pctile | −0.97 |
| 20-config momentum family | 62.3% | 37.5th pctile | −0.82 |

A slope near −1 means a better backtest predicts a correspondingly worse future.
And with full hindsight — scoring all 896 configurations directly on 2021-2025 —
the maximum is **376.3%**. **Even cheating does not reach 500%.**

### 4. The universe is already maxed out

Liquidity thresholds from ₹0.10 crore to ₹5 crore of daily turnover all return
**212–219%** over 2021-2025. Going further down-cap adds nothing but
untradeability. This lever is closed.

### 5. The one documented answer needs data that does not exist here

Indian evidence is specific: **quality × momentum beat the Nifty in every regime
from 2008 to 2024.** Quality needs ROE, debt/equity and earnings-growth
variability. This panel has prices, volume, turnover and delivery percentage —
no fundamentals.

What exists in the repo is a **current snapshot** from yfinance: today's ROE for
35 names, no history, no announcement dates. **Using today's ROE to pick stocks in
2021 would select companies that turned out profitable** — the most severe
look-ahead available, and it would manufacture a spectacular fake result.

Can it be obtained? `yfinance` returns **5 quarters** of financials and 3 of
balance sheet, period-end dated, with no announcement dates. A 2021-2025 backtest
needs ~20 quarters × 700 names, dated by announcement. NSE's XBRL archive has it
from 2015, but that is ~28,000 filings behind Cloudflare — and the bypass
machinery required is exactly what this repo's own intake policy rejects.

**So the missing ingredient is a data-acquisition project, not a research one.**

---

## What 500% would actually require

| route | what it needs | status |
|---|---|---|
| **Fundamental data** | ~20 quarters × 700 names, announcement-dated | a paid feed (CMIE, Capitaline, Refinitiv) or a licensed XBRL pull |
| **Leverage ~1.8×** | margin, and tolerance for a ≈−47% drawdown | you ruled it out |
| **Luck on the entry date** | starting in January 2021 specifically | not a strategy |
| **Shorting** | F&O account | **does not help the target** — with no leverage a short swaps long exposure for short, and the market compounded at 25.7%/yr. It is a drawdown lever, not a return lever. |

---

## What I got wrong on the way here, in order

1. **Reported 601.9% / 653.6% / 865.5% as results** before running the test that
   could invalidate them. PBO existed the whole time; I ran it last instead of
   first, and only when pushed.
2. **Focused on momentum for a five-year buy-and-hold question** when momentum's
   five-year decile spread is −13. The right signal for that question was
   illiquidity, and it turned out to be date-dependent anyway.
3. **Quoted the 2021-2025 benchmark as 141.8%** by slicing a series that began in
   2014. Measured properly — buy in January 2021 — it is **214.2%**, which moved
   the target from 3.5× to 2.33×.
4. **Ran the shuffled-timing null and called it validation.** It answers "is this
   config's timing better than random", never "was picking this config the
   overfit".

---

## The recommendation

**Buy the momentum + buffer book. Expect ~20-28% a year, a −30% drawdown, and no
dependence on getting your start date right.** That is a good outcome. It is not
43% a year, and nothing here is.

If 500% over five years is a hard requirement, the honest path is **buy proper
fundamental data** and test quality × momentum — the one combination with
published Indian evidence behind it, and the only lever left untried for a reason
that is external to this research.

## Provenance

`factor_lib.py` · `momentum_plus.py` · `wide_universe.py` ·
`overfitting_tests.py` (CSCV/PBO) · `ensemble_and_holdout.py` ·
`pbo_factor_screen.py` · `target_2021.py` · reports under
`E:/Python/quant_panel/reports/`.

Board unchanged — 173.4 / 165.9 / 154.5. `px.parquet` untouched.
