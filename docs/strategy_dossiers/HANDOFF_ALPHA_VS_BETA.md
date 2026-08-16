# Handoff: measure alpha, not return — and three traps that cost me a day

**For whoever is working on the arena engines.** Written 2026-08-16 after taking GTF
from "certified candidate" to "no measurable edge" across nine configurations. The
method below is what did it, and it applies to PA52, MACD and Supertrend unchanged.

Nothing here touches your files. The scripts are `gtf_alpha_decomposition.py`,
`arena_alpha_decomposition.py` and `gtf_stop_overlay.py` in `E:/Python/quant_panel`.

---

## 1. Raw returns are close to meaningless in this window

The equal-weight NSE universe returned **240.8%** over 2021-02 → 2025-12, and the
small-cap slice **321.0%**. Against that, any long-only strategy holding stock part of
the time posts a big positive number and looks like it works.

GTF posted between 20.7% and 73.6% across nine configurations. **Every rupee of it was
market exposure.** Measure this instead:

```
alpha = trade return  −  what the index did over the SAME days the position was open
```

Same days, not a fixed horizon: a trade held 7 bars is charged 7 bars of market, one
held 60 is charged 60. Anything coarser lets a strategy that happens to hold through
strong stretches book the difference as skill.

Intervals must be **date-block bootstrapped** — trades cluster heavily on the same days,
and resampling them independently shrinks every interval to nothing.

## 2. What that measurement says about the engines

Run on compact reference implementations (a 252-day breakout, MACD 12/26/9, Supertrend
10/3, and a z<−2 mean-reversion counterpart) — **not** your certified adapters, because
the transcribed ones currently fail their ledger gate and I did not want to touch files
you are editing. Treat the shape as a lead, not a result about your engines.

| engine | net alpha positive | significant | mean alpha |
|---|---|---|---|
| **BREAKOUT252** | **2 of 3 slices** | **2 of 3** | **+1.428%** |
| MACD | 0 of 3 | 0 of 3 | −0.350% |
| MEANREV | 1 of 3 | 0 of 3 | +0.093% |
| SUPERTREND | 2 of 2 | 1 of 2 | +4.147% (105 and 145 trades — thin) |

Detail for the breakout, which is the interesting one:

| slice | trades | raw | market | alpha | net of 50bps | |
|---|---|---|---|---|---|---|
| top-200 2021-25 | 2,743 | 7.601% | 5.753% | +1.848% | +1.348% | **significant** |
| small-cap 2021-25 | 2,668 | 7.706% | 7.359% | +0.346% | −0.154% | not significant |
| small-cap 2014-20 | 2,416 | 9.776% | 7.685% | +2.091% | +1.591% | **significant** |

**The 52-week breakout family looks genuinely different from GTF** — significant alpha in
two independent slices spanning two different periods and two different universes. GTF
managed zero significant slices out of six. If PA52 is the engine you are working on,
this is worth running against your actual adapter before anything else.

MACD is the opposite: negative net alpha in all three, and its raw returns were the
second-best in the arena.

## 3. Three traps, each of which fooled me first

Every one of these produced a finding that looked real on the window it was found on and
died on data nothing had looked at.

**Trap 1 — ranking a set of variants on one window.** I ranked eight trend gates on
2014-2020 and re-ranked them on 2021-2025. Spearman between the two rankings was
**−0.476**: it partly *inverted*. The search winner finished last; the second-worst
finished first. A single-window ranking of near-zero-edge variants is noise, and it will
happily hand you a "discovery".

**Trap 2 — an improvement that is just more exposure.** Relaxing GTF's 7/7 score cutoff
to 6/7 took returns from 26.2% to 73.6% on an out-of-sample universe. It replicated
cleanly, and I reported it as confirmed. It was capital utilisation going from 14.4% to
62.0%. Beta replicates trivially in a rising market — **replication is not evidence of
edge unless the thing replicating is alpha.**

**Trap 3 — an overlay whose effect is really a parameter change.** Replacing fixed stops
with GTF's zone levels took a breakout engine from Sharpe 1.37 to 1.61. Then: GTF's
levels sit a median 11.0% below entry against the engine's fixed 12%, and a fixed **11%**
stop alone gave 1.51. Most of the "effect" was stop width. Against a width-matched
control the contribution was +0.06, and across 11 engine-slice combinations Sharpe
improved in only 3 — two of them on the discovery window.

**The fix for all three is the same two cheap moves:** hold a control fixed (width-matched
stop, market-adjusted return), and test on a slice nothing has looked at.

## 4. Other things that may save you time

- **`qs_validate` is now size- and side-aware.** `_sh`/`_notional`/`_pnl` fall back to
  the flat long-only book when a trade carries no `qty`/`notional`/`pnl`/`side`, so
  nothing logged moves — verified by re-running v4, which still prints 20.7% and 5/9 with
  every gate line identical. If you emit variable-size or short trades they now score
  correctly.
- **G3 prints a gross figure, not the cash-constrained one.** Harmless while notional was
  flat (20.7% vs 21.0% on v4), badly misleading under variable sizing (14.0% headline
  against 42.7% in G3). The line now names its base; the gate is unchanged.
- **G9 compares full-capital return to a fully-invested benchmark**, which double-counts
  against anything holding cash. There is now a reported (not gated) capital line showing
  return per rupee actually at risk, on a matched base for both sides.
- **Risk-based position sizing hurt a 41.8%-win-rate book badly** — it halved concurrent
  positions (~12 → ~6) and took Sharpe from 0.81 to 0.02. If you try it, watch the
  concurrency, not just the risk fraction.
- **A confirmation universe exists**: `px_confirm.parquet`, 457 names that were never in
  the PIT top 200, source-verified and corporate-action adjusted (6/6 hand-checked splits
  correct). Built separately so `px.parquet`'s SHA stays valid and nothing logged goes
  stale. Useful as untouched out-of-sample data.

## 5. URGENT — a convention mismatch that affects your shortfall decomposition

Added 2026-08-16 after finding it in my own work and then spotting the same shape in
yours. **This is not a comment on your method, which is more careful than mine was — it
is one line.**

`shortfall_decomposition.py` compares:

- **line 85** — `bench = ((1 + benchmarks(...)["PIT_BUYHOLD"]).cumprod() ...)` →
  **compounded**, reinvesting
- **line 99** — `cash_constrained(trades, CAP, COST, slots)` → **fixed base**, positions
  never grow, so it is a **simple** return

Those are different conventions, and over a twelve-year window the difference is large.
On a PIT equal-weight benchmark, 2014-2025:

| | |
|---|---|
| compounded | **409.9%** |
| simple, fixed base | **185.4%** |
| the convention alone | **224.5 points (2.2×)** |

So in "benchmark 246.5% vs MACD 173.4%", part of that 73-point shortfall is neither
exposure, nor selection, nor cost — it is the two sides being measured differently. The
decomposition sums to the gap by construction, so the artifact gets distributed across
the three buckets rather than showing up as a residual, which is exactly why it is
invisible.

**The fix is one line, either direction:**

```python
strategy_compounded = (1 + daily_equity(book, CAP, bps, closes)).cumprod().iloc[-1] - 1
# or
benchmark_simple    = benchmark_daily.sum()
```

Both are defensible. Mixing them is not. I made the same error in the opposite direction
earlier today — compounding a fixed-base P&L series, which turned a 144.3% book into
287%.

**This also affects every G9 in the ledger**, mine included, since `certify` compares
`cash_constrained` against a compounded `benchmark_pct`. The distortion scales with
window length: 1.91× over five years, 3.96× over twelve.

## 6. Where our work overlaps, so we do not duplicate

You are further along than I am on the cross-sectional question — `factor_screen.py`'s
twenty pre-registered rules with Bonferroni/BH, `momentum_grid.py`'s 2014-19 → 2020-25
protocol, and `entry_edge_null.py` are all more careful than anything I ran. I had been
about to test momentum construction variants and have **stopped**, because it would have
repeated your work.

What I have that you may not, all in files of mine (`gtf_*`, `momentum_probe.py`,
`breakout_alpha_probe.py`, `final_scoreboard.py`, `arena_alpha_decomposition.py`):

- the alpha-vs-beta decomposition and the three traps in §1-3
- **a point-in-time membership bug** worth flagging: defining a universe as "everything
  that qualified at any date in the window" let a stock that grew into the top 200 by
  2024 be tradeable in 2014. On momentum that turned a true 13.0% CAGR into an apparent
  39.3%. If any of your screens build their universe that way, it is worth ten minutes
  to check.
- `px_confirm.parquet` — 457 never-top-200 names, source-verified and corporate-action
  adjusted, built separately so `px.parquet`'s SHA stays valid

I have touched none of your files. `qs_validate.py` I edited earlier (size- and
side-aware helpers, a G3 base label, a reported capital line) and have left alone since
you started editing it.

## 7. The one-line version

Whatever the strategy, run the alpha decomposition before the backtest. It is twenty
seconds of compute and it would have saved nine configurations of work.
