# Is GTF's trend GATE the problem, or the strategy?

**Answer: the strategy.** No trend gate rescues it, and the best *return* comes from
having no trend gate at all. One narrow finding survived, and it is about risk, not
return.

Artifacts: `gtf_trend_search.json`, `gtf_trend_confirm.json`,
`gtf_preregistration_v5.json` (all 8 gates declared before any ran).

---

## Design

Eight gates in three families, everything else frozen at v4. `v5(GTF_50_7)` reproduces
v4 **exactly** — 60/60 symbols, 100 trades — so any movement across rows is the gate
and nothing else.

| window | | |
|---|---|---|
| **SEARCH** 2014-01-01→2020-12-31 | 388 names, 1,665 days, benchmark **231.7%** | never used for evaluation before |
| **CONFIRM** 2021-02-01→2025-12-31 | 444 names, 1,216 days, benchmark **240.8%** | v4 baseline already exists |

## Search window — 2014-2020

| gate | return | maxDD | Ret/DD | trades | gates | family |
|---|---|---|---|---|---|---|
| IDX200 | +5.9% | −5.4% | 1.09 | 199 | 4/9 | market |
| HMM_BULL | +0.8% | −2.9% | 0.28 | 129 | 3/9 | market |
| SMA20W | +0.2% | −6.9% | 0.03 | 159 | 3/9 | per-symbol |
| GTF_50_7 | −0.7% | −8.6% | −0.08 | 231 | 2/9 | GTF as written |
| NONE | −1.8% | −10.9% | −0.16 | 302 | 2/9 | control |
| GTF_20_4 | −4.3% | −11.6% | −0.37 | 207 | 2/9 | GTF, faster |
| GOLDEN | −4.4% | −8.6% | −0.51 | 214 | 2/9 | per-symbol |
| SMA200D | −5.3% | −7.8% | −0.68 | 197 | 1/9 | per-symbol |

On seven years of never-before-used data the strategy is **flat to negative under every
gate**, against a benchmark that returned 231.7%. That alone is a harsher verdict than
2021-2025 gave.

Read on its own this table looks like a clean finding: both market-wide gates on top,
every per-symbol textbook gate below the control. It is not.

## Confirmation window — and the ranking inverted

| gate | return | maxDD | Ret/DD | trades | gates |
|---|---|---|---|---|---|
| GOLDEN | 21.3% | −6.3% | 3.40 | 326 | 6/9 |
| HMM_BULL | 9.9% | −2.9% | 3.39 | 289 | 5/9 |
| GTF_20_4 | 19.7% | −6.8% | 2.90 | 295 | 6/9 |
| NONE | **28.1%** | −10.7% | 2.62 | 428 | 5/9 |
| SMA200D | 16.8% | −7.2% | 2.33 | 295 | 5/9 |
| GTF_50_7 | 20.7% | −9.6% | 2.16 | 352 | 5/9 |
| SMA20W | 14.6% | −6.8% | 2.15 | 229 | 5/9 |
| IDX200 | 17.4% | −9.0% | 1.94 | 358 | 5/9 |

**Spearman rank correlation between the two windows: −0.476.**

| gate | search rank | confirm rank | |
|---|---|---|---|
| IDX200 | 1 | **8** | the search winner finished last |
| GOLDEN | 7 | **1** | the second-worst finished first |
| SMA20W | 3 | 7 | |
| GTF_20_4 | 6 | 3 | |
| HMM_BULL | 2 | **2** | the only rank that held |

A ranking that replicated would sit near +1. This one partly **inverted**. Choosing a
trend gate on one window is not merely uninformative about the next — over these two
windows it was actively misleading.

This is why the search window was picked before the gates were run and why all eight
are reported. Had I searched on 2021-2025 alone, `GOLDEN` at 6/9 and Ret/DD 3.40 would
have looked like a discovery. It was seventh of eight on the other seven years.

## What this does to the hypotheses

All four were written into the pre-registration before anything ran.

| hypothesis | verdict |
|---|---|
| *right idea, wrong speed* — GTF_20_4 beats GTF_50_7 | **falsified.** Faster is worse on search (−4.3% vs −0.7%) and better on confirm. Inconsistent ⇒ noise |
| *the concept works, GTF's version does not* — a textbook per-symbol gate wins | **falsified.** SMA200D and GOLDEN are the two worst on search; GOLDEN is best on confirm. Same inconsistency |
| *trend belongs at market level* — HMM_BULL or IDX200 wins | **partly.** Both top-two on search; IDX200 last on confirm. Only the HMM half survived |
| *no gate beats NONE ⇒ the strategy is the problem* | **effectively yes.** NONE has the highest return of any config on the confirmation window, 28.1% |

## The one thing that replicated

`HMM_BULL` held rank 2 in both windows, and its maximum drawdown was **−2.9% in both**
against NONE's −10.9% and −10.7%. Two independent periods, same number to one decimal.

The mechanism is visible rather than mysterious:

| | trades | win rate | summed losses | maxDD |
|---|---|---|---|---|
| SEARCH · NONE | 302 | 36.1% | −52.8% | −10.94% |
| SEARCH · HMM_BULL | 129 | 38.8% | −19.3% | −2.85% |
| CONFIRM · NONE | 428 | 42.1% | −55.5% | −10.73% |
| CONFIRM · HMM_BULL | 289 | 41.5% | −34.0% | −2.92% |

Win rate barely moves (36→39, 42→41). The HMM is not selecting better trades; it is
**not trading during bad regimes**, so losses stop accumulating. It is an exposure
timing filter, and its effect is on risk, not return — it costs 18 points of return on
the confirmation window (28.1% → 9.9%) to buy that drawdown reduction.

Whether that trade is worth making depends on what the capital is for, which is a
decision, not a backtest result.

## The HMM, and the trap that was avoided

`hmmlearn.predict()` and `.decode()` run **Viterbi over the entire observation
sequence** — the state they report for 2015 is informed by 2019. That is *smoothing*,
not *filtering*, and in a backtest it produces a spectacular and completely fictitious
equity curve. The needed quantity is `P(state_t | observations ≤ t)`, the forward
recursion alone.

So the HMM is hand-written and `hmmlearn` is not installed. Two fixtures prove the
filter is causal, and a smoothed implementation fails both:

- **truncation** — filtering a prefix must reproduce the full run on that prefix, exactly
- **future-mangling** — wrecking every observation after bar 500 must not move any value
  before it, and *must* move those after (otherwise the filter is ignoring its input
  rather than being causal)

Parameters are fitted by Baum-Welch strictly before each window's start, then frozen.
Fitted on 495 returns from 2012-13 alone, the model calls 2017 **85% bull**, 2018-19
**~33%**, and March 2020 **0% bull** — six years past the end of its training data.

## Scope

- Nothing here certifies. Best result anywhere is 6/9, and every configuration loses
  heavily to its benchmark (231.7% / 240.8%).
- The confirmation run pays `n_configs=12` — 4 family trials plus 8 gates — putting the
  G5 bar near ann SR 1.5. It was never going to certify, and was not run to.
- The 2014-2020 segment is less source-verified than 2021-2025 (78% vs 92% of in_univ
  names; yfinance covers ~28% of names delisted 2013-19). It carries more survivorship,
  which flatters **all** gates equally — fine for ranking them against each other,
  which is all it was used for.
- All eight gates ran on both windows and all sixteen results are reported. Nothing was
  logged to `run_ledger.jsonl` because nothing here is a candidate; provenance lives in
  the two JSON artifacts, each carrying its window, universe, benchmark and n_configs.

## The HMM finding was tested further, and it did not survive

The drawdown result above beat two nulls — random per-trade removal (p = 1.5% / 0.0%)
and random contiguous blackouts matched in count and length (p = 0.1% / 0.0%). On that
basis it was initially written up as a portable portfolio-level risk control. **That
was wrong, and two further tests show why.**

**1. The portable version is not significant.** Applying the regime filter POST-HOC —
drop any trade whose entry falls on a non-bull day, engine untouched — gives:

| | maxDD |
|---|---|
| baseline | −10.73% |
| regime-filtered, post-hoc | −8.50% |
| random blackouts, median of 2,000 | −9.00% |
| **p** | **33.8% — not significant** |

**2. It fails on four other strategies.** The same overlay on a 252-day breakout, MACD,
Supertrend, and a mean-reversion engine (the counter-trend case, included precisely
because a bull filter helping trend-followers would be near-tautological):

| strategy | maxDD | null-B p |
|---|---|---|
| BREAKOUT252 | −21.49% → −24.07% *(worse)* | 97.5% |
| MACD 12/26/9 | −20.48% → −15.09% | 8.5% |
| SUPERTREND 10/3 | −6.41% → −4.63% | 12.7% |
| MEANREV z<−2 | −24.38% → −25.29% *(worse)* | 98.2% |

**Why the in-engine result was so much better.** Running GTF's own trades through the
identical post-hoc path gives −8.50%, not −2.92%, at almost the same trade count (286
vs 289). The gap is the mechanism: when the gate shuts, the engine does not discard the
zone — it keeps it eligible and enters **later**, at a different price. 97% of the
gated list is still a subset of the ungated one, but the deferred entries and the
resulting admission cascade land differently.

So the effect is *"wait for the regime to turn, then take the same zone"*, not
*"abstain during bear regimes"* — and only the second is portable. The nulls were
answering "is this list better than random removals from the baseline", which is a
different question from "does regime filtering work", and the difference is exactly the
deferral.

The deferral idea is a **hypothesis**, not a result. It would need its own
pre-registered test on unused data, and both windows are now spent.

## What to take forward

1. **The trend gate is not what is wrong with this strategy.** Eight mechanisms across
   three families, two windows, and the best return in the whole experiment comes from
   removing the gate entirely.
2. **Most gate rankings are noise** — demonstrated, not asserted, by a −0.476 rank
   correlation between two windows.
3. **An overlay can pass every null inside the engine it was built for and still be
   untransferable**, because the engine reacts to the gate rather than merely obeying
   it. Test overlays post-hoc on the unmodified trade list as well; the gap between the
   two belongs to the engine, not to the idea.
4. Nothing here is a candidate for anything. The one claim that looked durable did not
   survive the test designed to break it — which is the apparatus working, not failing.
