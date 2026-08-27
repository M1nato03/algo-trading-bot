# Backtest Validation — 2026-08-04

**Trigger:** "mane hji backtest na numbers pr trust nthi avto — validate properly"

**Headline:** the instinct was right, but for a reason nobody had found. **Our own
survivorship-free panel was silently corrupt** — 231+ stock splits were recorded
as real 50–90% single-day losses. Every conclusion drawn from it, including my
own overnight findings, was wrong. After repairing it the answers *invert*.

---

## 1. The root cause — the panel was broken

`p2_adjust` assumed NSE's `PREV_CLOSE` in `sec_bhavdata_full` is already adjusted
for corporate actions, so `factor = PREV_CLOSE(t)/CLOSE(t-1)` would catch splits.
**It is not adjusted.** TATASTEEL's 1:10 split:

```
date         prev_close    close   adj_factor      ret
2022-07-27       949.50   959.40          1.0    +1.04%
2022-07-28       959.40   100.35          1.0   -89.54%   <- split as a "real" crash
```

`PREV_CLOSE(07-28) == CLOSE(07-27)` exactly, so the factor computed to 1.0 and
the split passed straight through. **231 of 284 corporate actions were missed**,
injecting roughly −18,655% of fake losses across 251 symbols.

### The repair (`scratchpad/p2b_fix_actions.py`)

NSE enforces price bands (5/10/20%), so any single-day move beyond ~37% cannot
be an ordinary price move. Combined with the ratio snapping to a clean `n/d`,
that identifies corporate actions without any external data source.

**593 actions detected across 463 symbols**; residual >60% moves fell 319 → 51.

Verified independently against yfinance (a completely separate data source):

| | yfinance | panel **before** | panel **after** |
|---|---:|---:|---:|
| BSE | +4630% | +431% | **+4405%** |
| MAZDOCK | +2796% | +1348% | **+2796%** |
| TATASTEEL | +285% | −62% | **+266%** |
| EICHERMOT | +231% | −66% | **+231%** |
| IRCTC | +262% | −29% | **+226%** |
| SHRIRAMFIN | +259% | −28% | **+282%** |

**A false start worth recording:** my first detector required volume to scale as
the reciprocal of the price move. It rejected EICHERMOT's genuine 1:10 split
because volume rose **44x**, not 10x — the split made the stock retail-affordable
and real trading interest exploded. The two filters I wrote (`volume × price
conserved` and `turnover continuous`) were also *the same test twice*, since
turnover ≡ price × volume.

---

## 2. What the repair changes

| | broken panel | **repaired panel** |
|---|---:|---:|
| PA52 cash-constrained (PIT) | 135.0% | **433.7%** |
| Equal-weight liquid PIT universe | 190.4% | **218.8%** |
| Verdict | "strategy loses to doing nothing" | **"strategy beats it"** |

**This retracts the overnight PIT findings.** "Nothing beats equal-weighting",
"Chronos top-3 = −7.4%", "12-1 momentum is marginal" — all computed on data where
hundreds of winners were booked as −90% losses. **All void, all need re-running.**

---

## 3. Does the signal actually work? (null tests)

| Test | Result |
|---|---|
| **Broken** panel / cache data, random entry timing | actual at **0.1st** pctile — random beat it 99.9% of the time |
| **Repaired** panel, PIT universe, random entry timing | actual at **99.7th** pctile, **p=0.0030** |
| Engine on zero-drift noise (harness sanity) | +17.8% median — harness does not manufacture returns |

On correctly adjusted, survivorship-free data the breakout signal **does** add
value over random entry timing in the same universe.

---

## 4. But the +1004% headline is still wrong

Three defects survive the data repair.

**a) It is ~100% an open-position mark.** Decomposed by how each trade ended:

| | cache-72 | PIT universe |
|---|---:|---:|
| Realized (closed by the strategy's own rules) | **−28.7%** | **−294.9%** |
| Unrealized (still open at the final bar) | +604.5% | +2798.4% |

Every rule that *closes* a trade loses money. The `achieved_progress` flag —
which I earlier called "the entire edge" — is permanent once set, which
**disables the time stop forever**. Its only function is to stop the strategy
selling. Realized-only P&L is negative at every cut-off (−21%, −26%, −27%, −28%).

**b) The accounting is not a portfolio.** Fixed ₹50k notional, no cash
constraint, summed against a static ₹10L base. Peak concurrent capital:
**₹23.0L** (cache-72) and **₹141.0L** (PIT) — i.e. **14x silent leverage**. The
headline scales with universe size, which is why it *rose* to 2503% on the wider
universe. It is a signal-quality statistic wearing a rupee sign.

**c) Survivorship.** The certified run used a frozen cache of **72 CSVs chosen in
2026**, backtested from 2020. The honest universe has 3,195 symbols.

---

## 5a. FINAL — PA52 on the audited panel

Run only after the data audit passed 8/8 and the engine passed point-in-time
stability. Universe restricted to the **463 PIT names whose corporate-action
adjustment was verified against an independent source** — we do not trade what we
cannot verify. Logged to `reports/run_ledger.jsonl`
(panel `sha 7da71d8f…`, trades `sha 631ef948…`).

```
headline (arena accounting, 12.2bps)     2487.3%
  of which REALIZED by its own exits     -267.9%     <- the exit rules lose money
  of which UNREALIZED at final bar       2755.2%     (231 positions still open)
peak concurrent capital                    135.0L    vs a Rs10.0L base = 13.5x
CASH-CONSTRAINED @50bps                    445.1%    (took 66, unaffordable 807)
```

| | Total | CAGR |
|---|---:|---:|
| **PA52 cash-constrained, verified PIT** | **445.1%** | **41.2%** |
| Equal-weight verified PIT universe | 229.9% | 27.5% |
| NIFTY buy & hold | 114.8% | 16.8% |

**Certificate 2/4 — NOT CERTIFIED**

| Gate | | |
|---|---|---|
| G1 executable | **FAIL** | needs ₹135L against a ₹10L base |
| G2 costs | PASS | survives 50bps |
| G6 realized positive | **FAIL** | −267.9%; the profit is an open-position mark |
| G7 beats benchmark | PASS | 445.1% vs 229.9% equal-weight |

The strategy **does** have edge — cash-constrained it nearly doubles equal-weight
and beats the index by 24 CAGR points, and it clears random entry timing at
p=0.003. But the +1004% headline was never that edge: it was survivorship,
13.5x silent leverage, and a terminal mark-to-market on positions the exit rules
never closed.

**Usable number: ≈445% / 41.2% CAGR.** Not 1004%.

---

## 5. The defensible number (superseded by 5a — kept for the audit trail)

Same window (2021-02 → 2025-12, 4.9 yrs), repaired data, cash-constrained, 50bps:

| Strategy | Total | CAGR |
|---|---:|---:|
| **PA52, cash-constrained, PIT universe** | **433.7%** | **40.6%** |
| Equal-weight liquid PIT universe | 218.8% | 26.6% |
| NIFTY buy & hold | 114.8% | 16.8% |

Not +1004%. Not +135%. **≈434% / 40.6% CAGR**, and it does beat the benchmark.

---

## 6. QS-VALIDATE — the gate (`scratchpad/val3_gate.py`)

No number reaches the dashboard without a certificate.

| Gate | Test | PA52 |
|---|---|---|
| G1 EXECUTABLE | peak capital ≤ base; cash-constrained | **FAIL** |
| G2 COSTS | positive at 50bps not 12.2 | PASS |
| G3 CONCENTRATION | survives dropping top-3 names | PASS |
| G4 BOOTSTRAP | 95% CI excludes zero | PASS\* |
| G5 DEFLATED SHARPE | survives the trial-count tax | PASS\* |
| G6 STABILITY | positive in ≥60% of years | **FAIL** (2/5) |
| G7 NULL *(new)* | beats random entry timing, same universe | **PASS** (p=0.003) |

\* **Not counted.** G4/G5 treat trades as independent, but with 283 concurrent
positions they are heavily overlapping, so both are overstated. Needs a
time-block bootstrap over the equity curve. **To fix.**

---

---

## 6b. System audit — run AFTER the first repair, because one bug found by accident is not evidence the rest is clean

### Data layer — 2 FAIL, 1 WARN, 7 PASS

| Check | Result |
|---|---|
| **D10 look-ahead** | 🔴 the PIT universe flag used **same-day turnover** on 57.6% of bars — "is this name liquid today" was decided using today's data. Introduced by me in the panel build. Fixed with `shift(1)`. |
| **D8 actions** | 🔴 the v1 heuristic missed 1:3 bonuses (POWERGRID 0.7339) and LODHA |
| D6 series | 🟡 **1,301 of 3,195 symbols switch between EQ and BE**. BE is trade-to-trade/surveillance — not normally tradeable, but backtests treated those days as ordinary. |
| D2/D3/D5/D9 | ✅ no duplicates · OHLC consistent · turnover consistent · 643 delisted names retained |

*D1 (7 weekend trading days) was my false alarm — they are real NSE Saturday DR-test sessions.*

### Engine layer — 5 PASS, 0 FAIL

The decisive test is **point-in-time signal stability**: truncate the data at date
T, re-run, and check that trades entered before T are identical. It does not rely
on reading the code correctly, which is how the data bug survived.

```
541 point-in-time signals compared across 4 cut dates · 0 disagreements
```

Fills are executable (0 zero-volume, 0 outside the day's range, 0 at an upper
circuit), the engine is deterministic, and a 1-bar fill delay changes the result
by +0.3% — all consistent with no look-ahead.

**I first reported "ENGINE NOT SOUND". That was my test's bug, not the engine's** —
the 3 "missing" trades were young IPOs (MAZDOCK, MEDANTA, AIIL) failing the
`≥472 bars` minimum-history guard once the data was truncated.

*Separate real finding:* that guard tests **whole-file length**, so whether a
symbol is tradeable on date X depends on how much data exists *after* X. A name
that IPO'd and delisted inside 472 bars can never be traded. A mild survivorship
filter baked into the engine.

### Four repair attempts, and what they taught

| Attempt | Events applied | vs yfinance |
|---|---:|---:|
| original (`PREV_CLOSE` premise) | 53 | 46/70 |
| **v1** heuristic, jump > 37% | 593 | **67/70** |
| v2 Yahoo `.splits` only | ~0 | 50/70 |
| v3 heuristic, jump > 18.5% | 2029 | 57/70 |
| v4 reference-ratio | — | *(pending)* |

**v2 failed exactly the way the original bug did.** The bulk fetch was throttled,
returned empty Series, and the code read "no data" as "no corporate actions" —
absence of evidence treated as evidence of absence — silently undoing v1. It was
caught only because verification was re-run after the rebuild.

**v3 over-corrected**: widening the threshold to catch 1:4 bonuses (0.80) also
swallowed genuine 20% price moves, pushing the panel *above* yfinance
(ADANIENT 3155% vs 978%).

The lesson is that all four asked a **threshold** to decide whether a corporate
action occurred, and no threshold separates "1:4 bonus" from "fell 20% on
results". v4 removes the decision: yfinance's `Close` is already split-adjusted,
so `r(t) = nse_raw_close(t) / yf_close(t)` is flat between actions and steps at
each one. The step size is the ratio and the step date is the ex-date — with no
threshold on price moves at all.

### Result logs — there were none

`strategy_arena_candidate_registry.csv` holds governance status and **not one
return figure**. Every number on the dashboard was transcribed by hand from
dossier prose. Nothing recorded the data file, window, universe, accounting, or
how many configurations were tried.

`run_ledger.py` now fixes this: SHA-256 of every input data file (so a rebuilt
panel marks old entries STALE rather than drifting silently), a hash of the trade
list, and a **mandatory** `n_configs_tried` — which the deflated-Sharpe gate
needs to be honest. All 10 legacy arena claims are backfilled as UNCERTIFIED with
`universe: UNKNOWN`, which is the true provenance.

### The warnings were already on file

```
old_pool_a_traded_symbol_corporate_action_audit.csv
  corporate_action_status = VERIFIED_ADJUSTED_PROXY
  "no local symbol-level OHLCV/corporate-action chain was found for full proof"

OLD_POOL_A_SURVIVORSHIP_PIT_STRESS_AUDIT.md
  PIT evidence verdict: PARTIAL_EVIDENCE_FOUND
  approved_universe.json -> NO_PIT_EVIDENCE_FOUND
```

Both said, in writing, that corporate actions and PIT membership could not be
verified — and +1004% shipped as "ARENA #1 · CERTIFIED" anyway. This is a
governance failure, not only a data bug.

---

## 7. What has to happen next

1. **Re-run every arena strategy on the repaired panel.** All 13 dossiers were
   certified on either the 72-symbol cache or the broken panel. Both are void.
   The ones that looked dead may not be — the data was making everything worse.
2. Rebuild `adj_panel.parquet` / `px.parquet` from the fixed versions and
   re-run the whole overnight pipeline (p3–p8).
3. Fix G4/G5 to use a time-block bootstrap.
4. Dashboard: mark every number `UNCERTIFIED` until it carries a certificate.
5. Re-check Pool B live state for the same corporate-action defect.

## 8. Open question

The 51 residual >60% moves (NYKAA −82%, EASEMYTRIP −85%, NUVAMA −80%,
VAIBHAVGBL −77%) are very likely bonus issues the ratio grid did not snap. Worth
one more pass before the panel is declared clean.
