# HMM posture via an index hedge — the cost lever works

Damping the switch frequency failed: all 15 configs kept the drawdown benefit and
none recovered return, because the switches carry the signal
(`HMM_SWITCHING_HYSTERESIS.md`). That left one lever — attack the **cost of
acting**, not how often we act.

Liquidating a cash book to go defensive costs ~50bps of the whole book each way.
Shorting an index future against it costs a few bps on **one** instrument. This
tests whether the same posture series, expressed that way, changes the verdict.

**It does, and by a wide margin.**

## Result — equal-weight PIT book, 2021-02 to 2025-12

| route | cost | total | max DD | vs no overlay | DD saved |
|---|---:|---:|---:|---:|---:|
| no overlay | — | 229.9% | −23.6% | — | — |
| liquidate the cash book | 50 bps/side | 179.3% | −8.9% | **−50.6** | +14.7 |
| index hedge | 2 bps/side | **287.7%** | −14.3% | **+57.8** | +9.3 |
| index hedge | 5 bps/side | 279.2% | −14.5% | +49.3 | +9.1 |
| index hedge | 10 bps/side | 265.5% | −14.8% | **+35.6** | +8.8 |

Even at a deliberately generous **10 bps per side** — five times the realistic
futures charge, chosen so a result that only survives optimistic costs would be
visible — the hedge route beats doing nothing by **+35.6 points of return while
also cutting drawdown by 8.8 points**. Against liquidating, it is **+108 points**.

**The trade is not free, and the direction matters.** Liquidation protects better
(−8.9% vs −14.3%), because selling removes everything while a hedge removes only
market exposure and leaves the book's own idiosyncratic moves. The hedge buys
about **two-thirds of the protection at a small fraction of the cost** — and
unlike liquidation, it does not destroy the return while doing it.

## Three ways this could have been fake, all tested

**Could it be the equal-weight-minus-Nifty spread rather than the timing?** At a
measured beta near 1.0, a fully hedged book is market-neutral, and what it earns
is the spread of equal-weight PIT over cap-weighted Nifty. That spread is
positive over this sample, so *any* hedging schedule collects some of it.

> Always-hedged control: **68.9%**, against 229.9% for no overlay at all.
> The spread alone is not the source — permanent hedging is much worse than
> doing nothing.

**Could any schedule with this much hedging have worked?** The posture runs were
block-shuffled 200 times, preserving the posture mix, the run lengths and
therefore the switch count, destroying only *when* each posture occurs.

> Random timing: median **134.1%**, p95 **180.4%**. The real posture scores
> **279.2%** — the **100th percentile** of 200 shuffles.

**Could the regime labels have been fitted on the days they label?** This was the
biggest risk: an in-sample HMM would produce exactly this result and mean nothing.

> **0 of 1324** posture rows carry `train_window_end >= date`. The model is
> retrained monthly on an expanding window from 2018-01-02 — **65 retrains**,
> every label produced strictly out of sample.

The hedge ratio is also trailing: beta is a 120-day rolling estimate shifted one
day, asserted by prefix replay, so the hedge on date *d* is sized without knowing
what happens on *d*.

## What this does not establish

- **One book, one sample.** Equal-weight PIT, 2021-2025. It has not been run on
  PA52 or through the 9 QS-VALIDATE gates.
- **Not modelled:** futures basis (they diverge from spot), margin and margin
  calls.
- **The system cannot execute it.** The paper/shadow system is cash equities
  only. This is a research result that implies a capability decision, and the
  decision is the user's.
- **3 configs tried** (the cost levels), passed to the deflated Sharpe gate. The
  120-day beta window was fixed in advance and not searched — stated so the count
  is not read as more honest than it is.

## Lot granularity — tested, and it did not kill the result

This was flagged as *"the one unmodelled item most likely to shrink the result
rather than merely qualify it"*, so it was tested before anything was built on
top. Index futures trade in whole lots, and at the window's median Nifty of
19,274 one contract is worth ₹4.8L (lot 25), ₹9.6L (lot 50) or ₹14.5L (lot 75) —
**48%, 96% and 145% of a ₹10L book.** The 0.4 / 0.7 postures have no fine
representation at that size.

The hedge was re-run rounded to whole contracts, sized off **live compounding
equity** (a static base would flatter the small books), across 3 lot sizes × 5
book sizes.

| ₹10L book | total | vs no overlay | mean hedge error | days no hedge placeable | days over-hedged |
|---|---:|---:|---:|---:|---:|
| lot 25 | 278.5% | **+48.6** | 0.030 | 0 | 219 |
| lot 50 | 269.9% | **+40.0** | 0.064 | 76 | 320 |
| lot 75 | 250.1% | **+20.2** | 0.118 | 112 | 214 |

**All 15 combinations beat no-overlay.** The constraint did shrink the result —
+57.8 unconstrained down to +20.2 in the worst cell — but did not reverse it. The
reason is compounding: the book grows from ₹10L toward ₹33L, so the lot becomes a
smaller fraction of it and the constraint eases as the sample runs.

The worst cell deserves the most doubt, because there the hedge is effectively
**binary — 0 or ~145% of the book** — with 112 days where a hedge is wanted and
none can be placed. A result there could easily be a lumpy instrument getting
lucky. It is not:

> ₹10L / lot 75, 200 block-shuffles: real **250.1%**, random median **128.3%**,
> p95 179.5% — the real posture at the **100th percentile**.

The prediction that this constraint would materially shrink the result was
directionally right and overstated in magnitude. It is recorded that way.

Lot-size history is not authoritative anywhere in this repo, which is why three
plausible sizes are run as a sensitivity rather than one asserted number.

## Where this leaves the HMM

The prior verdict was "the regime call carries information but the
implementation destroys more than it adds". The implementation was the problem,
and it was the *execution route*, not the switching frequency. Expressed through
a hedge rather than a liquidation, the same signal turns from **−50.6 points**
into **+35.6 to +57.8 points**, and still lowers drawdown.

Lot granularity is now tested and survived. Next, in order: run it on the **PA52
book**, then through **all 9 QS-VALIDATE gates**. Basis and margin remain
unmodelled, and the system is still cash-only — so the open question is no longer
"does this work" but "is it worth acquiring a futures capability to run it".

## Provenance

`E:/Python/quant_panel/hmm_hedge_overlay_experiment.py` ·
`E:/Python/quant_panel/hmm_hedge_lot_granularity.py` ·
`reports/hmm_regime/hmm_hedge_overlay_experiment.csv` ·
`reports/hmm_regime/hmm_hedge_lot_granularity.csv` · `run_ledger.jsonl`.
`px.parquet` untouched.
