# GTF: the out-of-sample test, and a correction to what I told you

> ## ⚠️ SUPERSEDED — the headline below is wrong, see `GTF_FINAL.md`
>
> This report concludes that GTF's Ep8 claim (a 6/7 zone is tradeable) replicated out of
> sample. **The numbers in it are correct; the interpretation is not.**
>
> Every figure here is a RAW return. Decomposing each trade against what the market did
> over the same days the position was open shows the 6/7 floor raised returns by lifting
> **market exposure from 14.4% to 62.0%**, not by finding edge. Its alpha is **+0.181%**,
> which is **−0.319% after costs**. That is also why it replicated so cleanly: beta
> replicates trivially in a market that tripled.
>
> The 7/7 alpha that looked genuine (+1.304%) has a confidence interval containing zero,
> and reverses to **−1.017%** on the 2014–20 window of the same universe — which nothing
> had ever used.
>
> Read this document for the method and the out-of-sample discipline. Read `GTF_FINAL.md`
> for what the numbers mean.

**One claim of GTF's survived, and it replicated on data no trial had touched.**

It is also not a strategy that beats buying the index. Both of those are true and the
report is about holding them at the same time.

Logged as `GTF_SCOREFLOOR6_CONFIRM_v9`, `n_configs_tried=8`.

---

## First, the correction

Earlier I wrote that GTF was finished — that the zone signal was "6.1× smaller than the
cost of trading it" and the matter was closed. **That was wrong, and the error was
mine, not the data's.**

The event study measured **57,446 raw zone touches**. The strategy does not trade raw
zones; it trades the ~2.4% that survive its filters, and those carry roughly **14× the
raw edge** (+1.180% net per trade against +0.082% raw). I took a statement about the
*score in isolation* and reported it as a statement about *the system*. Those are
different claims and I conflated them.

Jenil's challenge — that the rig was constraining the strategy rather than measuring it
— was correct, and everything below follows from taking it seriously.

---

## The hypothesis, and why it needed out-of-sample data

Across v1–v8, one change produced a large improvement: relaxing GTF's hard **7/7 score
cutoff** to the **6/7 floor that Ep8 explicitly permits**. On the used window that took
the return from 20.7% to 42.6% and capital utilisation from 20.6% to 62.0%.

The 7/7 cutoff was removing **93% of surviving signals** — more than every other filter
combined.

**But I selected that configuration after seeing its number**, across eight trials. That
is precisely the move this apparatus exists to prevent, so it was a hypothesis, not a
finding, and the only honest test was on data no trial had touched.

## The confirmation universe

**400 names that were never in the PIT top 200**, each with ≥1,500 bars and ≥₹50L median
daily turnover. Disjointness is enforced at run time and the run aborts if it fails —
which it did on the first attempt, catching 12 names that had been top-200 in 2012–13
only. They were dropped rather than argued about: an out-of-sample set is worth nothing
if its cleanliness depends on which definition you pick.

These names had never been source-verified, because the yfinance reference was only ever
fetched for the PIT universe — so their corporate actions had been handled by the
heuristic fallback alone, the path that once let Asian Paints' 1:10 split book as a real
−90.02% day. `build_confirm_panel.py` fixed that first: 412 of 457 now source-verified,
1,976 reference-derived actions applied, residual >60% single-day moves **27 of
1,316,936 (0.0021%)**, and **6 of 6** hand-checked splits adjust correctly.

The main panel was left alone so today's logged results do not go stale.

## The result

| | 7/7 cutoff (control) | 6/7 floor (hypothesis) |
|---|---|---|
| signals | 214 | **1,149** |
| return @50bps | 26.2% | **73.6%** |
| return @100bps | 20.8% | **46.3%** |
| capital utilisation | 14.4% | **62.0%** |
| per-trade gross | 2.958% | 1.731% |
| gates | 6/9 | 5/9 |

**Same direction as the used window on both metrics**, and the utilisation lands on
62.0% in both — the same number, on disjoint data.

The per-trade edge falls exactly as it did before (dilution), and total edge still rises
because volume rises faster. Every part of the pattern reproduced.

Robustness on the confirmation set is better than anything the top-200 universe
produced:

| | |
|---|---|
| trades / names | 1,085 across **334** names |
| top-10 concentration | **33.3%** of P&L (v4: 65%) |
| 2021 | +40.8% |
| 2022 | +4.0% |
| 2023 | +50.3% |
| 2024 | +1.6% |
| 2025 | +4.3% |

**Positive in every one of the five years.** v4 was negative in two.

---

## What this does and does not establish

**Established.** GTF's Ep8 claim is real: a 6/7 zone is tradeable, and treating the
score as a hard cutoff rather than a ranking was destroying most of the method's value.
That effect replicated out-of-sample, in direction and in character, on 400 names no
trial had seen. It is a genuine finding about the doctrine, and our rig was suppressing
it.

**Not established.** That it beats buying the index. The confirmation universe's
equal-weight benchmark returned **321.0%** against the strategy's 73.6%. Per rupee
actually at risk that is ~119% against 321% — the same ~2.5× shortfall seen everywhere
else. And at 100bps, which is the honest cost for names this size, it is 46.3%.

It scores **5/9 gates**. It is not certified and this does not authorize trading
anything.

## The other two findings from v7 and v8, which stand

- **Risk-based position sizing hurts this strategy.** It halves the number of concurrent
  positions (≈12 → ≈6). A 41.8% win rate with a 2.3:1 payoff needs many small bets;
  halving them took annualised Sharpe from 0.81 to 0.02 and blew the bootstrap CI out to
  [−69.6%, +74.1%]. This contradicts GTF's own teaching.
- **Ranking admission by GTF's own score makes it worse** — 14.0% → 3.2%. The score does
  rank returns, but prioritising by it concentrates the book into correlated names and
  entry timing collapses to the **8.3rd percentile** of random.

## Where it actually stands

GTF is a real method with a real, thin, positive edge that our harness was hiding behind
a cutoff its own author does not require. Corrected, it makes money every year, on
unused data, across 334 names.

It still loses to buying the whole market, in every window and every universe tested.

Those two sentences are the finding. Neither cancels the other.
