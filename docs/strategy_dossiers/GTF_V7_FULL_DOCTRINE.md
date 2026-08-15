# GTF with the doctrine it was never given

**Reported result: 14.0%, 5/9 gates, NOT CERTIFIED** — worse than v4's 20.7%.

That is the pre-registered configuration and it is what stands. But the number is
dominated by an arbitrary rule in *our harness*, not by the strategy, and two of the
four levers improved things substantially on their own. Both facts are below.

Logged as `GTF_DOCTRINE_FULL_v7`, `n_configs_tried=6`.

---

## What v7 changed

Four things GTF teach that our rig had never allowed. All four on together, as one
pre-registered configuration — not sixteen combinations with the best one reported.

| lever | what it does |
|---|---|
| `allow_short` | supply zones traded as shorts, mirrored throughout: proximal = lowest body, distal = highest wick, entry on a rise, stop above, trend gate requires DOWN, curve requires HOC/VHOC |
| `score_floor = 6` | the score as a ranking with a 6/7 floor (Ep8), not a hard 7/7 cutoff |
| `risk_sizing` | size so a stop-out costs 0.5% of capital, capped at 15% of the book per name |
| notional-aware book | admission walks the cash instead of counting slots — with variable size a 19-slot rule would have allowed 2.85× leverage |

**Equivalence check first**: v7 with all three flags off reproduces v4 **exactly** —
80/80 symbols, 125 trades each. Without that, a change in the result could not be
attributed to the levers rather than to the rewrite.

---

## The per-lever decomposition — diagnostics, not candidates

| config | signals | book | shorts | capped | return | utilisation | gates |
|---|---|---|---|---|---|---|---|
| v4 baseline (all off) | 352 | 352 | 0 | 0 | 20.7% | 20.6% | 5/9 |
| + shorts only | 366 | 366 | 14 | 0 | 18.5% | 21.5% | 5/9 |
| **+ score floor 6 only** | 1,332 | 1,193 | 0 | 0 | **42.6%** | **62.0%** | 5/9 |
| **+ risk sizing only** | 352 | 350 | 0 | 203 | **27.7%** | 20.6% | **6/9** |
| **v7 ALL FOUR (reported)** | 1,392 | 747 | 40 | 397 | **14.0%** | 44.1% | 5/9 |

Two levers clearly help on their own:

- **the score floor doubles the return** (20.7% → 42.6%) and triples capital
  utilisation. This is the single biggest finding: the 7/7 cutoff was throwing away
  93% of surviving signals, and GTF's own Ep8 says a 6/7 is tradeable.
- **risk sizing reaches 6/9 gates**, the best any GTF configuration has scored in this
  project, at 27.7%.

Shorts contributed almost nothing — 14 to 40 trades. This was stated *before* the run:
in a bull market the weekly trend is rarely DOWN and the monthly curve rarely high, so
the short side barely fires. It is not that the short logic failed; it is that this
window gave it nothing to do.

---

## Why the combination is worse than its parts

This is the part that matters, and it is a defect in our harness rather than in GTF.

| | |
|---|---|
| signals generated | 1,392 |
| trades the book could fund | 747 |
| **refused for cash** | **645 (46%)** |
| gross P&L of the 747 taken | **+59.9%** |
| gross P&L of the 645 refused | **+83.8%** |

**The book took the worse half.** Admission is first-come-first-served, and with risk
sizing producing 15%-of-book positions only about six fit at once, so nearly half the
signals are dropped by *arrival order* rather than by merit.

The two levers interact badly in a way I should have anticipated: the score floor
multiplies signals roughly fourfold, while risk sizing multiplies position size
threefold. Sizing constants chosen for a 352-signal strategy are wrong for a
1,392-signal one. That is a mismatch in my pre-registered configuration, and the
pre-registration is why it gets reported rather than quietly re-tuned.

The concentration also wrecks the risk-adjusted numbers: annualised Sharpe falls from
**0.81 (v4) to 0.09 (v7)**, and the bootstrap CI blows out to [−67.0%, +82.8%] with
P(≤0) = 0.412. Fifteen-percent positions make the equity curve violent.

One thing did improve markedly: **G8 realized rose from 29.2% to 57.8%** — the closed
trades stand on their own far better than v4's.

---

## Two reporting errors found and fixed while doing this

**G3 was comparing different bases.** It prints "without top-3: 42.7%" next to a
headline of 14.0%, which reads as *dropping the three best names triples the return*.
It does not: 42.7% is gross over all 1,392 signals while 14.0% is the cash-constrained
book. On v4 the two bases were close (20.7% vs 21.0%) and the discrepancy was
invisible. The gate is unchanged so every logged result stands; the line now names its
base.

**My own capital line had the same fault.** The first version printed the strategy's
return on *deployed* capital beside the benchmark's on *total* capital — 100.5% against
49.6% — inviting the conclusion that GTF wins 2×. On a common base it loses by ~2.4×
either way. Two numbers in one sentence with different denominators is how a
fair-comparison fix becomes a worse distortion than the thing it was fixing.

---

## Where this leaves it

Jenil's challenge was that the rig was constraining the strategy rather than measuring
it. **That was correct**, and the decomposition proves it: freeing the score floor
doubles the return and triples capital use; risk sizing reaches the best gate count GTF
has managed. The rig was hiding real behaviour.

What the rig was *not* doing was inventing a loss. Even the best single lever (42.6%)
sits far below the 240.8% benchmark, and the combined configuration is worse than
either lever alone because of an admission rule that discards half the signals at
random.

**The honest next step is one specific fix, not another sweep.** `qs_validate.admit`
already carries a `rank_key` parameter, unused, whose own docstring says arrival order
"is not a choice, it is the absence of one". Ranking same-day candidates by GTF's own
7-point score is doctrine, uses only information available at the signal bar, and
directly addresses the measured defect.

That is **v8**, and it is a new pre-registered configuration with `n_configs = 7` — not
a patch to v7. v7's 14.0% stays on the record exactly as it came out.

---

# v8 — both defects fixed, and it got worse

**Reported result: 7.6%, 5/9 gates.** Logged as `GTF_DOCTRINE_RANKED_v8`.

Two fixes, both derived rather than searched:

1. **Ranked admission** — same-day candidates ordered by GTF's own 7-point score.
2. **Derived sizing** — because ranking alone could not have been enough: half of v7's
   rejections happened on days when the book was already full from earlier entries,
   which no same-day ordering can reach. Sizing was derived from structure, with no
   P&L anywhere in it:

   ```
   expected concurrency = 1392 signals × 12.6 bars / 1216 days = 14.5 positions
   target notional each = 1 / 14.5                             = 6.9% of capital
   median stop distance = 5.16% of entry
   risk_frac            = 0.069 × 0.0516                       = 0.35%
   per-name cap         = 1.5 × target                         = 10%
   ```

Both equivalence checks pass: v8 reproduces v7 exactly under `V7_EQUIV` and v4 exactly
under `V4_EQUIV`.

| config | signals | book | return | utilisation | mean score | gates |
|---|---|---|---|---|---|---|
| v7 as it ran (arrival order) | 1,392 | 747 | 14.0% | 44.1% | 6.26 | 5/9 |
| v7 sizing + **ranked** admission | 1,392 | 729 | **3.2%** | 42.7% | 6.33 | 5/9 |
| derived sizing + arrival order | 1,392 | 1,077 | 10.2% | 57.0% | 6.26 | 5/9 |
| **v8 both fixes (reported)** | 1,392 | 1,068 | **7.6%** | 57.3% | 6.28 | 5/9 |

The mechanical fixes worked — the book funds 1,068 of 1,392 signals instead of 747, and
utilisation rises from 44% to 57%. The returns went the other way.

## Ranking by GTF's own score makes it worse

14.0% → 3.2% at v7's sizing. This is not what the raw data predicts: 7/7 signals return
1.664% per rupee of notional against 6/7's 0.978%, so the score genuinely ranks. But
prioritising high-score signals concentrates the book into a smaller, more correlated
set, and the timing collapses:

**G7 falls to the 8.3rd percentile of random entry timing** (median 74%). v4 sat at the
65th. A strategy whose entry timing is worse than three-quarters of random alternatives
is not being helped by its selection rule.

## The root cause: risk sizing halves the diversification

This is the finding worth keeping, and it contradicts one of GTF's own teachings.

| sizing | position size | concurrent positions at ~60% utilisation |
|---|---|---|
| flat ₹50k | 5% of capital | ~12 |
| risk-based, 10% cap | 10% of capital | ~6 |

GTF's profile is a **41.8% win rate with a 2.3:1 payoff** — average win +10.31%, average
loss −4.51%. That profile needs *many small bets*, not few large ones: the edge is real
but thin, so the outcome depends on the law of large numbers doing its work. Halving the
number of concurrent positions doubles the variance and the thin edge disappears into it.

The gates say exactly that:

| | v4 | v8 |
|---|---|---|
| annualised Sharpe | 0.81 | **0.02** |
| bootstrap 95% CI | [−4.9%, +45.9%] | **[−69.6%, +74.1%]** |
| P(≤0) | 0.054 | 0.468 |

**Risk-based position sizing is wrong for this strategy at this scale.** That is a real,
specific, transferable finding — and it is the opposite of what the doctrine teaches.

## And the edge dilutes as signals are added

| configuration | trades | net per trade after 50bps |
|---|---|---|
| v4 doctrine-literal (7/7, flat) | 352 | **+1.180%** |
| score floor 6 (flat sizing) | 1,332 | +0.823% |
| v8 full (shorts + 6/7 + risk sizing) | 1,392 | +0.650% |

Every relaxation buys volume at the cost of quality. That is not fatal on its own —
1,332 × 0.823% is more total edge than 352 × 1.180% — but combined with halved
diversification it is.

## What survives, and how it is being tested

One configuration outperformed everything: **score floor 6 with flat sizing — 42.6%**,
double v4's 20.7%, at 62% capital utilisation and the same 5/9 gates.

**That is not a claim. I selected it after seeing it**, which is exactly the move this
apparatus exists to prevent. It is a hypothesis, and there is only one honest way to
evaluate it: on data that has never been used.

So a confirmation panel is being built over **457 names that were never in the top 200**
— genuinely untouched by any of the seven trials. Their yfinance reference was never
fetched, so their corporate actions have until now been handled by the heuristic
fallback alone, the same path that let Asian Paints' 1:10 split book as a real −90.02%
day. They are unusable until that is fixed, which is what the build does. The main panel
is left alone so today's logged results do not go stale.

If the score-floor-6 configuration holds up there, it is real. If it does not, it was
selection, and GTF is finished.
