# Do GTF's zones carry information? — the foundation test

**Answer: a real signal, and an economically dead one.** The effect is **6.1× smaller
than the cost of trading it**. GTF is closed.

Artifacts: `gtf_event_study_stage1.json`, `gtf_preregistration_v6.json` (primary,
secondaries and the two-stage rule all declared before any result existed).

---

## Why this test and not another backtest

Every earlier test ran seven layers at once — geometry, 7-point score, trend gate,
monthly curve, nearest-only, stop/target, 19-slot admission — so a failure never said
which layer failed. The trend-gate probe took one layer apart. This takes apart the
foundation.

A backtest reports ~400 trades that survived six filters. This looks at **every zone
touch before any filter: 57,446 events across 554 names and 2,891 distinct dates**,
plus 112,762 matched controls.

## The pre-registered primary — and it technically passed

> Spearman rank correlation between GTF's 7-point score and the market-adjusted
> +20-day forward return. GTF predicts positive.

**rho = +0.0096, 95% CI [+0.0013, +0.0179] — the interval excludes zero, so by the
letter of the pre-registration the primary test passed.**

It is reported that way because that is what was written down beforehand. It is also
worth almost nothing, and every other measurement says so:

- rho = 0.0096 explains **0.0092% of rank variance**
- the **best** bucket (7/7) returns **+0.082%** market-adjusted at +20 days, before costs
- round-trip cost is **0.500%**
- **the edge is 6.1× smaller than the cost of capturing it**

With 57,446 events, a rho of 0.01 clears a significance bar comfortably. That is a
statement about sample size, not about tradeability. This is the textbook case where
statistical significance and economic significance point in opposite directions, and
the honest reading is the second one.

## Every other result points the same way

**Zone touches predict market UNDERperformance.**

| horizon | zone mean | 95% CI | control mean | control CI |
|---|---|---|---|---|
| +5d | −0.053% | [−0.100, −0.007] | −0.018% | [−0.067, +0.032] |
| +10d | −0.101% | [−0.163, −0.036] | −0.129% | [−0.202, −0.055] |
| +20d | −0.214% | [−0.307, −0.123] | −0.169% | [−0.274, −0.066] |
| +60d | −0.147% | [−0.355, +0.059] | −0.369% | [−0.573, −0.148] |

Buying at a GTF demand zone loses to the market at every horizon, significantly so at
+5, +10 and +20 days.

**And zones are not distinguishable from "price just fell to a 20-day low."** The
control holds the mechanical fact fixed — price dropped to a local low — and removes
only GTF's geometry. Zones are *worse* than the control at +5d and +20d, better at
+10d and +60d. No consistent advantage. Whatever bounce exists is generic, not GTF's.

**The score ladder is not monotonic.** At +20 days, **17 of 45** score pairs are
inverted — a higher-scoring bucket returning less than a lower one. A perfect ladder
gives 0; pure noise averages 22. So it is detectably better than coin-flipping and
nowhere near the ranking GTF teach.

| score | n | +5d | +10d | +20d | +60d |
|---|---|---|---|---|---|
| 1.0 | 1,583 | −0.225% | −0.296% | −0.184% | +0.735% |
| 2.0 | 5,359 | −0.078% | +0.030% | −0.062% | +0.731% |
| 3.0 | 19,580 | −0.079% | −0.166% | −0.473% | −0.673% |
| 4.0 | 4,843 | −0.215% | −0.481% | −0.219% | +1.316% |
| 4.5 | 7,469 | +0.004% | +0.082% | +0.094% | −0.251% |
| 5.0 | 1,285 | +0.192% | +0.021% | +0.126% | +0.031% |
| 6.0 | 10,615 | −0.080% | −0.071% | −0.201% | −0.504% |
| 7.0 | 3,237 | +0.147% | +0.121% | +0.082% | +0.098% |

7/7 is positive at every horizon, which is the one encouraging line in the table — and
it is +0.082% at the primary horizon against a 0.500% cost.

**Only one of the three components carries anything.**

| component | rho at +20d | 95% CI | |
|---|---|---|---|
| freshness | +0.0114 | [+0.0030, +0.0200] | significant |
| strength | +0.0023 | [−0.0054, +0.0103] | not significant |
| time_at_base | +0.0026 | [−0.0055, +0.0107] | not significant |

GTF weight the three equally. Two of them carry no information at all; the whole of the
(tiny) signal is freshness — an untested zone is worth slightly more than a retested
one. That is the single defensible piece of the scoring doctrine, and it is still
economically dead.

## Stage 2 was pre-committed and is not triggered

The pre-registration said stage 2 — confirmation on names that were never in the
top-200 — happens only if *"the score ranks returns AND the control is flat."* The
control is not flat; it matches or beats the zones. So no stage 2, and no extension of
the environment. That condition was written down before the numbers existed precisely
so this decision would not be made after seeing them.

## Method notes that carry beyond this study

**Clustering.** 57,446 events sit on 2,891 dates; on a crash day thousands of names
touch zones at once. Every interval here is a **date-block bootstrap** — resample dates,
take all events on the sampled dates. A per-event bootstrap would have turned single
market moves into overwhelming significance.

**Delisting is kept, not dropped.** When a name stops trading inside the horizon the
forward return runs to its last available price and the event stays in the sample.
Dropping such events keeps only survivors and removes the *worst* outcomes
preferentially — which would have manufactured exactly the monotonicity being tested.

**A fixture that passed vacuously.** The causality fixture originally ran on a
generator whose candles had `Open == Close`. Zero body means no candle can be
"exciting", so no leg-out forms and no zone ever exists — the test passed on an empty
event list, "proving" causality without testing it once. That is worse than a failing
test. The generator was rebuilt to produce real leg-in/base/leg-out geometry (~30%
exciting candles, 11 zones) before the fixture was trusted.

## Verdict

GTF's demand zones are not a source of edge on daily NSE bars.

- the doctrine's scoring claim is **detectable but 6× too small to trade**
- the zones themselves **predict underperformance**, not outperformance
- they are **indistinguishable from a generic 20-day low**
- two of the three score components carry **nothing**

This was the foundation test. There is no layer beneath it to blame, and no trade
construction can rescue a signal smaller than its own transaction cost. **Closed.**
