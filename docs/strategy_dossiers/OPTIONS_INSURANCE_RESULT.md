# Can bought protection make leverage survivable?

Twelve years of equity work ended at one wall. The index returned about 15% a year with a
**−54% drawdown**, and that drawdown is what makes leverage impossible — the margin call
arrives before the recovery does. Stock selection could not improve it across eight
strategies. Risk sizing could not: vol-targeting has to *forecast* the drawdown, and the
one that mattered arrived with volatility at 16.8% against a 16.6% median. Completely
unannounced.

Options remove the forecasting. You do not time the crash; you pay a known price for a
known payoff. If the drawdown can be capped cheaply enough, leverage becomes possible —
and leverage was the one lever never available.

That is the whole question, and this is the answer.

---

## The data

NSE F&O bhavcopy, NIFTY futures and options, **2,715 trading days from 2015-01-01 to
2025-12-31**. Zero gaps over ten days, zero failed downloads, both feed schemas handled.
₹0 — the archives are free.

## What insurance costs, measured not modelled

No Black-Scholes, no implied vol, no assumed rate. Every month a ~5% out-of-the-money put
is bought on the first trading day after the previous expiry and held to settlement. What
is recorded is rupees paid and rupees received.

| year | premium paid | payoff received | net cost |
|---|---|---|---|
| 2015 | 5.78% | 3.56% | +2.22% |
| 2016 | 5.35% | 8.51% | −3.16% |
| 2017 | 2.44% | 0.00% | +2.44% |
| 2018 | 4.56% | 5.93% | −1.37% |
| 2019 | 4.35% | 0.00% | +4.35% |
| 2020 | 16.25% | 20.09% | −3.84% |
| 2021 | 7.25% | 0.00% | **+7.25%** |
| 2022 | 6.74% | 0.77% | **+5.97%** |
| 2023 | 2.13% | 0.00% | +2.13% |
| 2024 | 3.66% | 3.21% | +0.45% |
| 2025 | 2.64% | 0.00% | +2.64% |
| **all 130 expiries** | **61.14%** | **42.07%** | **+19.07%** |

**Net cost of continuous protection: 1.73% a year**, against 5.56% a year of gross
premium. The difference is what the puts paid back.

Insurance was net-profitable in **3 of 11 years**. It paid for itself in 2016, 2018 and
2020, and cost money in the other eight — 2021 alone cost 7.25% and paid nothing at all.

One month carries most of the payoff:

| entry | expiry | premium | payoff | net |
|---|---|---|---|---|
| 2020-02-28 | 2020-03-26 | 0.90% | **17.57%** | −16.67% |
| 2016-10-28 | 2016-11-24 | 0.30% | 3.28% | −2.98% |
| 2024-09-27 | 2024-10-31 | 0.25% | 3.21% | −2.95% |

A 0.90% premium returned 17.57% in March 2020 — nineteen times over, in four weeks.

## Seven defects found before any of this was believed

Every number above survived a hunt for the reason it might be wrong. Six of the seven
defects were found by reading the output rather than by being told, and each would have
produced a confident, plausible, wrong answer.

| # | defect | what it would have done |
|---|---|---|
| 1 | `settle` is **zero** for every expiring option in the legacy feed — all 256 contracts on 25-Jun-2015 — while `close` matches intrinsic to 0.60% | every put expires worthless; "insurance does not work" for a reason unrelated to insurance |
| 2 | payoff booked only at expiry, never marked daily | insured and naked drawdowns came out identical (−48.1% vs −47.6%) |
| 3 | put **value** tracked and differenced | insured looked *worse* than naked, which is impossible; the entry jump counted as a gain and the expiry value vanished instead of converting to cash |
| 4 | a 917-day hole in the store, from three stray files left by a hand-check | the gap booked as **one day's return**, and CAGR divided by a 5.7-year day count across a 9.5-year span |
| 5 | the put pinned to the opening rupee while futures scaled with equity | a book up 40% carried 1.4× the notional and insured 1.0× of it — under-hedged by everything it had made |
| 6 | the equity benchmark had **no dividends** (`auto_adjust=False` reads `Close`, not `Adj Close`) | biased entirely one way, in favour of the options route being evaluated |
| 7 | the 2024 feed names instruments `IDF`/`IDO`, not `FUTIDX`/`OPTIDX` | 2024-08 to 2025-12 downloaded, parsed and loaded perfectly and **matched nothing** — 1.4 years silently missing, and the table simply stopped early without complaint |

Defect 7 is the one worth remembering. The ingest *detected* the schema cutover rather
than hardcoding it — that part worked. What it did not do was translate what the two feeds
**mean**. Normalising column names while leaving the values inside them alone produces
files that load cleanly and match nothing.

The expiry mechanics were then **re-verified on the new schema** rather than assumed to
carry over, and that turned up an eighth trap: in the 2024+ feed an option's `settle` is
the *underlying's* settlement price — a different field wearing the same name.

| 2025-06-26 expiry, 282 contracts | median \|value − intrinsic\| |
|---|---|
| `close` | **₹0.35** |
| `settle` | ₹25,549.00 |

Using `close` throughout is what makes this harmless, and it is now verified on both
feeds rather than one.

## The cash a futures book does not spend

The correction that mattered most was not a bug — it was something missing.

Holding index exposure through futures does not consume capital. Only margin is posted,
roughly 15% of notional, and the rest is free to earn. Every earlier version modelled a
futures book whose owner kept the money under a mattress.

The arithmetic says exactly how much was missing. A long future earns the spot move minus
(r − q), because F = S(1 + r − q)t. Add interest r on the capital and the total is
**spot + q — the index total return**, which is what owning the shares outright pays.

That identity is a test, not a convenience. A fully collateralised 1× futures book *must*
land on the index's total return, and it was landing six points below.

The rate comes out of the same file as everything else: the near/next calendar spread
prices (r − q) directly at **4.65%/yr**, so r = **6.05%**. With the credit applied, the
1× naked book moves 5.9% → **12.3%**, which is NIFTY's total return. The identity holds.

Earning it in practice requires *pledged* liquid funds rather than idle cash with the
broker, and pledged collateral takes a haircut. The full rate on the full capital is the
optimistic end of what is reachable.

## The controls

- **Negative control.** Naked 2× must collapse through March 2020 or the puts are not
  attached and no number may be read. It fell **−60.0%**; the insured book fell −31.5%.
  This control caught two separate accounting bugs before it ever passed.
- **The benchmark is like-for-like.** Not the equity work's headline number, which is a
  different index over a different window — and not the equal-weight index either, which
  rebalances 200 names *daily*, uncosted and unrunnable. The benchmark is the 1× naked
  line in the same table: same instrument, same days, same accounting.
- **Liquidity.** The chosen strike must have actually traded. Checked on all 113 entry
  days: the 5% OTM put traded every time (median 5,503 contracts). The 10% and 15% OTM
  legs did not, on 7 days each — an untraded strike still prints a carried-forward close,
  and buying at a price nobody offered is free money here and unobtainable in life.
- **Per-year reporting throughout.** Insurance is cheap for years and then pays for
  itself in a week; a mean across the window buries both facts.

## What is still not modelled, and it matters

- **Margin.** A 2× book on ₹10L carries ₹20L of notional. Mark-to-market losses are
  debited daily in cash, so a 40% intra-month fall calls the cash long before the put
  pays at expiry. A result that only works at 2× may not be reachable.
- **Costs.** Roughly 0.3–0.6%/yr per unit of leverage: twelve futures rolls, twelve option
  rolls, and STT on any exercise.
- **Lot granularity.** Lot size cancels out of the arithmetic — everything is a fraction
  of notional — but it does not cancel out of real life. With NIFTY near 22,000 and a lot
  of 50, one contract is ~₹11L. On ₹10L of capital the available exposures are 1.1×, 2.2×,
  3.3×. There is no 1.0× and no 2.0×.

---

## The result

Eleven years, ₹10L of capital, 132 monthly put rolls.

| book | CAGR | max drawdown | ₹10L becomes |
|---|---|---|---|
| **own the index** (1.0× naked) | 12.3% | −38.3% | ₹35.9L |
| 1.0× + puts | 11.0% | **−20.9%** | ₹31.4L |
| 1.5× naked | 14.4% | −52.8% | ₹44.0L |
| 1.5× + puts | 12.8% | −31.0% | ₹37.5L |
| 2.0× naked | 15.8% | −64.4% | ₹50.0L |
| 2.0× + puts | 14.1% | −41.0% | ₹42.8L |

The protection works exactly as advertised. At 1× it cuts the drawdown from −38.3% to
−20.9% for 1.3 points of return. The negative control confirms the puts are attached:
naked 2× fell **−60.0%** between February and April 2020 while the insured book fell
−31.5%, so **insurance absorbed 28.5 points** of the crash.

And the structure does what it was built to do — 2× with protection returns 14.1%, more
than owning the index, at a drawdown close to the index's own.

### But the whole margin is three weeks

| book | CAGR full | CAGR ex-COVID | maxDD full | maxDD ex-COVID |
|---|---|---|---|---|
| 1.0× naked | 12.3% | **15.0%** | −38.3% | −21.8% |
| 1.0× + puts | 11.0% | 12.1% | −20.9% | −18.7% |
| 2.0× naked | 15.8% | **21.9%** | −64.4% | −44.5% |
| 2.0× + puts | 14.1% | 16.4% | −41.0% | −39.6% |

Remove February–April 2020 and protection loses at every leverage, by a wider margin than
it wins by with them included. Outside the crash the puts cost 2–5 points a year and buy
2–3 points of drawdown. The structure is a bet that a crash arrives.

### Cheaper protection: three shapes, fixed before the run

Pre-registered, all three reported, trial count 3. No fourth was added after seeing these.

| variant | gross premium | 1.0× CAGR | 1.0× maxDD | 2.0× CAGR | 2.0× maxDD |
|---|---|---|---|---|---|
| A — put 5% OTM | 5.58%/yr | 11.0% | −20.9% | 14.1% | −41.0% |
| **B — put 10% OTM** | **1.94%/yr** | **11.8%** | −24.9% | **15.3%** | −46.5% |
| C — spread 5%/15% OTM | 4.60%/yr | 11.1% | −32.4% | 13.9% | −57.6% |

**B is the real finding.** A tenth out of the money costs **a third of the premium** and
still cuts the drawdown from −38.3% to −24.9%. Most of what the 5% put charges is spent
insuring falls shallow enough not to matter.

**C is dominated and can be dismissed.** The spread costs more than B *and* protects worse
on both axes, because selling the 15% put caps the payoff precisely when the crash is
large enough to care about. That is the trade it makes explicit: it sells the part of the
distribution the whole exercise exists to buy.

## The verdict: matched risk, and a bootstrap

The nine gates could not be used, and saying so is better than faking it. `qs_validate`
scores a list of trades with entries and exits; this is a continuously held futures book
with a rolled option overlay and no discrete trades to score — the same limitation already
reported for the fully-invested equity basket. A harness that cannot represent the book
cannot validate it.

So the question the gates exist to answer was asked directly. Lever the insured book until
its drawdown **equals** the index's, then read off the difference in return. The matching
leverage is itself estimated from the data, so it is re-solved inside every bootstrap draw
— matching once and bootstrapping around it would treat a fitted number as known and
report an interval narrower than the truth. Blocks are 21 days, because an i.i.d.
resample would scatter March 2020 across the sample and destroy the clustering that *is*
the result.

| | |
|---|---|
| full sample, index | 12.6% at −38.3% |
| full sample, insured levered 1.64× | 14.6% at −38.3% |
| **full-sample edge** | **+2.00 points/yr** |
| bootstrap median edge | **−0.23 points/yr** |
| 95% interval | **[−3.29, +7.47]** |
| draws above zero | **46.9%** |

**The interval includes zero, and the median draw is negative.** The +2.00 on the full
sample is not what this structure typically produces — it is what it produced given where
the one crash happened to fall. Move the blocks around and it is a coin flip: 46.9%.

Costs finish it. At the median matching leverage of 1.22× they run ~0.4–0.7%/yr against
~0.3–0.6% for holding the index — so the small negative gets slightly more negative.

## What this means

**Insurance is priced about right.** That is not a disappointing finding, it is what an
efficiently traded option market is supposed to do, and it is the same answer this project
has reached eight times: there is no free lunch on this panel, in this market, in this
decade.

The important distinction is between an *edge* and a *transformation*:

- **There is no edge.** Buying protection does not make money. At matched risk it is
  indistinguishable from owning the index, before costs and slightly worse after.
- **There is a real transformation, at a fair price.** A 10% OTM put rolled monthly takes
  the drawdown from −38.3% to −24.9% and costs about half a point of return a year. That
  is a genuine change in the shape of the ride, honestly priced. Whether it is worth
  paying for is a question about what drawdown a person can actually sit through — a
  preference, not an edge.

And the one durable, transferable finding: **if protection is bought, buy it 10% out of
the money, not 5%.** A third of the premium for very nearly the same protection. That
result was pre-registered against three shapes, all three reported, and it is the only
thing here that would change what someone does.

## Why this was a different bet, and why it still lost

Every retracted finding in this project claimed that some signal predicts returns. This
one did not. It claimed that a known payoff was cheap enough to make leverage survivable
— nothing had to be forecast, which is exactly why vol-targeting's failure did not apply.

It lost anyway, and for a cleaner reason: the price was fair. That is a better way to lose
than the previous six, because nothing had to be retracted. The controls were built before
the numbers, the defects were found before the conclusion, and the answer came out the
same whichever way it was cut.
