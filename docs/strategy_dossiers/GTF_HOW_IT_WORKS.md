# GTF: what the method actually does, and what our rig does to it

Written before any further backtest, because the previous three reports scored the
strategy without ever describing it, and two of my conclusions were wrong as a result.

---

## Part 1 — What GTF actually teach

The premise is about **who** moves price, not about patterns. Institutions cannot fill
a large order at one price, so they leave an unfilled remainder at a level. When price
returns to that level the remainder executes and price moves away again. A "zone" is an
attempt to mark where that unfilled order sits.

### The geometry

A zone is a three-part sequence on the chart:

```
   leg-in  →  base  →  leg-out
```

- **leg-in** — a decisive candle arriving at the level
- **base** — one to six quiet candles where price pauses. "Quiet" is mechanical: body
  ≤ 50% of the candle's range. This is the institution absorbing supply
- **leg-out** — a decisive candle leaving the level. Body > 50% of range

**The leg-out's colour sets the zone type**, not the leg-in's:

| leg-in | leg-out | zone | pattern |
|---|---|---|---|
| drop | rally | DEMAND | DBR |
| rally | rally | DEMAND | RBR |
| rally | drop | SUPPLY | RBD |
| drop | drop | SUPPLY | DBD |

### The two lines — and the asymmetry that matters

For a **demand** zone: **proximal = the highest BODY of the base candles**,
**distal = the lowest WICK**.
For a **supply** zone the mirror: **proximal = the lowest BODY**, **distal = the
highest WICK**.

Proximal is where you act; distal is where you are wrong. The body/wick asymmetry is
the single most important mechanical detail in the doctrine and it is exactly what a
prose summary flattens — if you use the wick for both, the stop sits inside ordinary
noise and gets hit by nothing.

### The 7-point trade score

| component | max | rule |
|---|---|---|
| freshness | 3 | untouched since formation = 3; each prior test reduces it |
| strength | 2 | leg-out exciting = 1, leg-out gaps away = 1 more |
| time at base | 2 | fewer base candles is better; ≥6 scores 0 |

GTF teach this as a **ranking**, and Ep8 states explicitly that a 6/7 with an explosive
leg-out can outperform a 7/7. That matters enormously and our rig ignored it.

### The cascade (MIT — multiple timeframe)

- **Monthly** — *location*. Are we low on the curve (near demand) or high (near supply)?
- **Weekly** — *trend*. 50-period average read against its value 7 bars back
- **Daily** — *execution*. The actual zone, entry, stop, target

The rule that overrides: **trend beats curve**. In a strong uptrend you may buy even
when not at the extreme low of the curve.

### The trade

Enter when price touches proximal. Stop beyond distal. Target the nearest opposing
zone. Skip anything that does not offer at least 2:1. Size by **risk** — a fixed
fraction of capital lost if the stop is hit — so a wide zone gets a small position and
a tight zone a large one.

---

## Part 2 — What our rig did to it, measured

Our harness runs every strategy identically: 19 slots, ₹50,000 flat per trade,
long-only, top-200 names by turnover. Four of the teachings above are things that
harness simply cannot express.

| GTF teach | our rig | measured cost |
|---|---|---|
| demand **and** supply zones | long only | **16,699 supply zones** detected and never traded — more than the 15,947 demand zones. Half the doctrine sat unused |
| score is a **ranking**; 6/7 is tradeable (Ep8) | hard 7/7 cutoff | removes **93%** of surviving signals — more than every other filter combined |
| size by **risk** | flat ₹50k notional | conviction cannot be expressed; average capital utilisation **20.1%** |
| all liquid names | top-200 by turnover | 444 of ~4,300 names |

### Where the signals go

| stage | surviving | keeps |
|---|---|---|
| zone touches in window | 15,433 | 100% |
| weekly trend UP | 10,168 | 65.9% |
| monthly curve LOC/VLOC | 7,369 | 72.5% |
| nearest fresh zone only | 6,896 | 93.6% |
| **score 7/7** | **487** | **7.1%** |
| target clears 2:1 | 372 | 76.4% |
| **overall** | | **2.41%** |

One filter does almost all the killing, and it is the one GTF describe as a ranking
rather than a gate.

### The score is real — the cutoff is the problem

Among trades actually taken:

| threshold | trades | mean/trade | net after 50bps |
|---|---|---|---|
| 7/7 | 352 | +1.680% | **+1.180%** |
| ≥6/7 | 1,332 | +1.323% | +0.823% |
| ≥5/7 | 1,481 | +1.407% | +0.907% |

GTF are right that 7/7 is better *per trade*. But 6/7 gives 3.8× the trades, so total
edge goes from 352×1.18% to 1,332×0.82% — **about 2.6× more**. Both halves of their
claim are true; our rig implemented only one.

---

## Part 3 — What the strategy is actually like

### It has a real per-trade edge

352 trades, **+1.180% net of costs each**, 41.8% win rate, average win +10.31% against
average loss −4.51%. A 2.3:1 payoff on a sub-50% hit rate is a coherent trend-following
profile, and it is what the doctrine's "stop at distal, target the opposing zone"
produces.

**This corrects my earlier reporting.** The event study measured 57,446 *raw* zone
touches and found +0.082% against a 0.500% cost, and I reported that as "GTF has no
edge". The strategy does not trade raw zones — it trades the 2.41% that survive the
cascade, and those carry ~14× the raw edge. The event study shows the *score alone*
ranks weakly. It does not show the system has none.

### Its problem is scarcity, not accuracy

- 352 trades in five years across 444 names
- average capital deployed **₹2.01L of ₹10L (20.1%)**
- the 19 slots **never once bound** — 352 signals, 352 admitted
- mean holding period 14 bars (~0.7 months)

It is not being held back by slots or capital. It runs out of signals.

### It needs a rising market

| year | per-trade | market that year |
|---|---|---|
| 2021 | +3.70% | +57.4% |
| 2022 | −0.53% | +9.5% |
| 2023 | +4.80% | +53.8% |
| 2024 | +1.34% | +27.6% |
| 2025 | −0.16% | +2.2% |

It amplifies a rising market and earns nothing in a flat one. Note what it does *not*
do: it does not lose badly in bad years. Max drawdown across the whole period is −8.9%.
It stops earning rather than bleeding.

### Its profit is concentrated

Of 209 symbols traded, the top 10 carry **65%** of P&L and the top 20 carry **108%** —
meaning everything below the top 20 is collectively negative. This is normal for a
2.3:1 payoff profile, but it means the result depends on catching a few large winners,
not on being broadly right.

---

## Part 4 — The comparison was unfair, and that is our fault not GTF's

G9 compares full-capital return against a fully-invested benchmark. GTF uses 20.1% of
capital, so:

| | |
|---|---|
| GTF on the full ₹10L | 20.7% |
| **GTF per rupee actually at risk** | **102.9%** (~15.5%/yr) |
| benchmark, fully invested | 245.8% (~28.7%/yr) |

Still a loss — 2.4×, not the 12× the headline implied. Any strategy that holds cash is
penalised twice by that gate: once for not earning on the cash, and again by being
compared to something fully invested. The fix belongs in the measurement and applies to
PA52, MACD and Supertrend equally.

One thing I suspected and disproved: I thought the benchmark was inflated by
survivorship, because it drops names with under 90% coverage. Measured properly it is
not — including every name gives 245.8% and buy-and-hold gives 239.1%, against the
240.8% reported. The benchmark is sound.

---

## Part 5 — What follows

The strategy has never been given four things its own doctrine specifies: the short
side, the score as a ranking, risk-based sizing, and a universe wider than the top 200.
Those are not tuning knobs invented to rescue a result — each was recorded as a scope
limit at the time and each is measurable above.

`v7` will turn all four on **together, as one pre-registered configuration**, because
that is what GTF teach — not sixteen combinations with the best one reported. The
per-lever contribution will be reported as diagnostics so we learn what each did,
without any of them being selected on.

If it fails with every capability its own doctrine asks for, then it fails, and there
will be nothing left to give it.
