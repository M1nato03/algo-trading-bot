# A strategy that clears 650%, and the constraint that was hiding it

> **Updated 2026-08-16 (later): tuning pass + the 2021-2026 question.**
>
> **Best strategy is now 12-1 momentum, quarterly, top 19, with a 1.5× buffer,
> on the ≥₹0.5 cr universe: 653.6% vs 552.1%, 9/9 gates, max drawdown −29.8%
> vs the benchmark's −46.8%, and a median-trade null percentile of 99.7.**
> The buffer (hold a name until it falls out of the top 19×1.5, standard index
> practice, not a searched parameter) cut trades 404 → 327 and raised the return
> 601.9% → 653.6%.
>
> **Two tuning ideas were tested and both made it worse**, which is why neither
> is used: a composite of four momentum z-scores (2021-25: 148.9% vs 243.7%),
> and walk-forward lookback selection re-chosen every quarter on a trailing
> two-year window (466.2% vs 653.6% — it picked the 126-day lookback in 19 of 35
> rebalances because that looked best recently, and 126 is the worst long-run
> choice at 488.5%). **Trailing performance is a poor guide to future
> performance**, measured rather than asserted.
>
> **On the 500%-in-2021-2026 target: it is not reachable here, and that is a
> measurement, not an opinion.** See §6.



Asked for: search the web for 15-20 strategies top traders use, test them, and
keep going until something returns 500%+.

**Result: `mom_quarterly` — cross-sectional 12-1 momentum, quarterly rebalance,
top 19 names, on a liquidity-defined universe. 601.9% against a 552.1%
benchmark, 9/9 gates, and the first strategy in this project's history to pass
every gate.**

The number matters less than what produced it. The single biggest constraint was
never the signal — it was the universe.

---

## 1 — The universe was costing more than half the return

The arena trades `in_univ`, the top ~200 names by lagged turnover. That flag was
built for the live system. For a ₹10L book it is far stricter than tradeability
requires: on 2022-05-12 the names it EXCLUDED had a median daily turnover of
**₹9.41 crore**, against which a ₹50,000 position is **0.053% of a day's volume**.

Buy-and-hold, same twelve years, same panel, no strategy at all:

| universe | names/bar | buy & hold |
|---|---:|---:|
| `in_univ` top-200 (the arena's benchmark) | 198 | **246.5%** |
| 20-day median turnover ≥ ₹1 cr | 464 | **504.5%** |
| ≥ ₹0.5 cr | 487 | **552.1%** |
| every listed name | — | 689.8% |

**Not a delisting artifact.** Marking every delisted name to zero — an absolute
floor, since real recoveries are rarely nil — leaves the gap intact: 216.3% for
the top-200 against 447.3% for the ₹1 crore universe.

The threshold is declared, not fitted: ₹1 crore is where a ₹50,000 order is at
most 0.5% of a day's volume, a standard participation limit. Sensitivity across
₹0.25-5 crore is reported with every result below.

## 2 — Twenty strategies, pre-registered, then corrected for having asked twenty

Rules come from published sources — NSE's own index methodologies where they
exist, standard academic definitions otherwise — and were frozen in
`preregistration/factor_screen.json` with the engine SHAs before the first run.

At a 95% bar, one of twenty passes by chance. So the single-strategy bar is
Bonferroni-corrected to the 99.75th percentile, a Benjamini-Hochberg set at FDR
5% is reported alongside, and **`n_configs_tried = 40`** (twenty factors × two
universes) is what G5 charges for.

What survived, on the wide universe:

| strategy | return | benchmark | gates | DSR@40 |
|---|---:|---:|---:|---:|
| illiquidity (Amihud) | 661.2% | 504.5% | 9/9 | 0.950 |
| **mom_quarterly** | **601.9%** | **552.1%** | **9/9** | **0.974** |
| mom_residual | 556.0% | 504.5% | 9/9 | 0.967 |
| mom_x_turnover | 510.8% | 504.5% | 9/9 | 0.979 |

What died: every low-risk factor (low volatility, low beta, low IVOL), both
reversals, the MAX effect, and the 52-week-high anchor — all below their
benchmark and most below the null.

**A confirmed prediction:** the register predicted that costs would dominate at
high turnover. The same 12-1 signal returns 215.0% rebalanced monthly and 265.5%
quarterly on the narrow universe, with edge-per-trade rising 2.83% → 6.60%.

## 3 — The grid search that had to be thrown away

A 224-configuration sweep over factor × concentration × cadence was run under a
strict protocol: score every configuration on **2014-2019 only**, fix the winner,
then read 2020-2025 once.

    nse_mom30 · annual · top 10      chosen on 2014-2019:  232.6%  vs  27.6%
                                     OUT OF SAMPLE:        151.6%  vs 171.4%   LOSES

The best in-sample configuration **lost out of sample**. Its full-period 384.2%,
and the 399.0% best-on-full-period, are fitted numbers and are not reported as
results. This is why `mom_quarterly` — which came from the pre-registered twenty
with published parameters and no search — is the one recommended.

## 4 — Why the biggest number is not the recommendation

`illiquidity` returns 661.2% and passes 9/9. It is still the wrong answer.

| | mom_quarterly | illiquidity |
|---|---:|---:|
| median trade vs its null | **97.8th pctile** | **52.5th** — no edge on a typical trade |
| win rate vs a random eligible name | 51.5% | 45.0% |
| return from sub-₹10 stocks | **−1%** | **27.6%** |
| realistic liquidity-tiered cost | **80 bps** | 164 bps |
| positive years (G6) | **11 of 11** | 10 of 11 |
| max drawdown | −31.5% | −37.5% |
| longest underwater | 2.4 yrs, recovered | **3.9 yrs, STILL UNDERWATER** |

illiquidity's advantage lives in the tail. Its single largest contributor is
**BCG +85 points** — Brightcom Group, which SEBI later found had ₹1,280 crore of
camouflaged accounting entries and whose promoters were barred for five years.
The trade itself is legitimate (bought 2020-12 at ₹2.38, exited 2022-09 at ₹43.00,
twenty-one months before the June 2024 suspension, at real traded prices) — but a
strategy whose return depends on catching that is not one to hand someone.

`mom_quarterly`'s edge is broad: its median trade beats the null, not just its
mean.

## 5 — What to actually expect

| | mom_quarterly | benchmark |
|---|---:|---:|
| total return | 601.9% | 552.1% |
| CAGR | 17.6% | 16.9% |
| max drawdown | **−31.5%** | −46.8% |
| annualised Sharpe | 1.16 | — |
| bootstrap 5th–95th | 105% – 310% | 91% – 311% |

**The honest expectation is the bootstrap range, not the realised path.** The
realised 601.9% sits 2.94× above its own bootstrap median — but the benchmark
sits 2.68× above its own, so that gap is a property of compounding a skewed
series, not evidence against the strategy. On a resampled basis the two are close
in central tendency, and the strategy's advantage is mostly in **downside**: a
higher 5th percentile and two-thirds of the benchmark's drawdown.

The defensible claim is **similar-or-better return for materially less pain**,
not "601.9% is what you get."

## 6 — The 500%-in-2021-2026 target, measured

The target was later restated as **500% between 2021 and 2026** — five years, so
**43.1% CAGR**, against a wide-universe benchmark that compounded at 19.3%.

**896 configurations** (7 factors × 8 concentrations × 4 cadences × 4 universe
thresholds) were scored on **2014-2020 only**, the winner fixed, and 2021-2025
read once:

| config chosen on 2014-2020 | 2014-20 | **2021-25** | benchmark |
|---|---:|---:|---:|
| illiquidity · ₹1cr · annual · top 5 | 1,445.2% | **53.8%** | 138.9% |
| illiquidity · ₹0.5cr · annual · top 5 | 1,030.8% | **150.5%** | 141.8% |

**Best honest out-of-sample result: 150.5% (20.2% CAGR).** And scoring all 896
configurations *on 2021-2025 directly* — cheating, by looking at the answer — the
best is **376.3%**. Not one configuration reaches 500%, with or without hindsight.

What was actually available in that window, on 610 eligible names:

| | |
|---|---|
| stocks that returned ≥500% | 75 of 610 (12.3%) |
| median random 19-name portfolio | 195.4% |
| random 19-name draws reaching 500% | **0.95%** (38 of 4,000) |

**500% over 2021-2026 with nineteen names is roughly a 1-in-105 outcome.** The
only lever that raises the odds is concentration, and it is a bad trade:

| names held | median | 10th pctile | chance of ≥500% | chance of losing money |
|---:|---:|---:|---:|---:|
| 3 | 141% | 30% | 9.1% | 3.9% |
| 5 | 160% | 53% | 6.5% | 0.6% |
| **19** | **198%** | **112%** | 1.1% | 0.0% |
| 30 | 202% | 130% | 0.1% | 0.0% |

Going to three names buys a 9% shot at 500% by *lowering* the typical outcome
from 198% to 141% and introducing a 3.9% chance of losing money outright.

**What this strategy actually delivered in that window: 243.7%, or 28.0% CAGR,
against the benchmark's 141.8% / 19.3%.** That is +102 points over five years,
with two-thirds of the benchmark's drawdown. It is not 500%, and no honest
configuration of this family is.

## What was found wrong along the way

- **G7's null was survivorship-biased.** `random_entry_null` drew from `W`, the
  screened 370-name frame, with no point-in-time mask. Corrected: PA52 54.0 →
  96.0 (now passes), Supertrend 4.3 → 84.2, MACD 3.4 → 84.2. This retracts the
  "G7 independently corroborates" claim in
  [BENCHMARK_DEFECT_AND_ENTRY_EDGE.md](BENCHMARK_DEFECT_AND_ENTRY_EDGE.md).
- **The finalists were marked against the wrong price frame.** `W` covers 370
  names; the wide universe trades 276, of which 98 are missing from it, so 34% of
  positions were frozen at entry price. That understated drawdown and overstated
  Sharpe: mom_quarterly's max drawdown was reported as −21.9% and is **−31.5%**;
  illiquidity's −23.6% is **−37.5%**, and only after the fix did it become
  visible that it has been underwater since January 2022.
- **The cross-sectional adapter iterated a Python set**, so the result depended
  on the process hash seed (213.67% vs 213.56%). Now rank-ordered.
- **It bought on bars the arena would have rejected** — eligibility was checked
  on the decision bar, not the fill bar.
- **`pine_ta.ema` seeded on an all-NaN window**, so every MACD signal line came
  out empty, and the test that should have caught it compared two empty series
  after `.dropna()`.

## Provenance

`factor_lib.py` · `factor_screen.py` · `wide_universe.py` · `wide_screen.py` ·
`momentum_grid.py` · `winner_validation.py` · `edge_breadth.py` ·
`finalist_profile.py` · `preregistration/factor_screen.json` · reports under
`E:/Python/quant_panel/reports/`.

Tests: `test_factor_lib.py` (19, including a look-ahead test that truncates the
panel and requires every factor to be unchanged), `test_cross_sectional.py` (6),
`test_g7_null_pool.py` (6), `test_pine_ta.py` (17).

Board unchanged — 173.4 / 165.9 / 154.5. `px.parquet` untouched.
