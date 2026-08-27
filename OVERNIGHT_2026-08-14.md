# Overnight run — 2026-08-14

Three tasks: **#1 PIT sector membership · #2 decision journal · #3 HMM
certification**. All three moved from `OPEN` to `PARTIAL` with evidence. Nothing
was promoted, and `px.parquet` was not touched, so every existing
`run_ledger.jsonl` entry stays valid.

---

## #1 — PIT sector membership: the diagnosis was wrong, not the verdict

The dossier said "4 required sources, 0 found" and read as hopeless. The verdict
was right; the reason was not.

**Every sector source in the repo is a change-event stream. None states who the
members ARE at a date.** Rolling `IndexInclExcl.xlsx` forward proves it:

| Index | forward-rolled | actual | missing |
|---|---:|---:|---|
| Nifty Bank | **8** | ~12 | HDFCBANK, ICICIBANK, SBIN |
| Nifty Auto | **4** | ~15 | — |

Those three banks were founding members, so no inclusion event exists for them.
It is a *kind-of-data* problem, not a coverage problem — and the fix is one cheap
step nobody took: **fetch a current roster, roll the deltas backward.**

**Method**

1. **Anchor** — NSE Indices' published constituent files, 21 of 22 indices, ISIN
   complete. Nifty Private Bank uses the slug `niftypvtbank`; the obvious one
   404s, and the recorded `FAILED` row is why that was visible rather than
   silently missing.
2. **Deltas** — 235 dated events from 12 press releases. Inclusions 117 vs
   exclusions 118: the near-balance replacements should show.
3. **Backward roll** — un-apply each delta from the anchor.
4. **Renames** — 10 events remapped via `nse_symbol_changes.csv`
   (`ADANITRANS→ADANIENSOL`, `SUVENPHAR→COHANCE`…). Without this the set
   operations never reconcile.

**Self-checks**

- Newest segment equals the anchor: **21/21 indices, exactly**
- Member counts constant in **17/21** indices — NSE sector indices are
  fixed-size, so drift means a symbol did not reconcile. The 4 that drift are
  marked `SIZE_DRIFT_ON_BALANCED_REVIEW` and dropped to `MEDIUM_OFFICIAL_DERIVED`,
  not smoothed away. One is a genuine resize (Consumer Durables 15→13, +1/−3).

**Result: `PIT_sector_membership` → `REDUCED_TO_WARN`.** Coverage is **49/64
rebalance dates (77%)**, below `build_pit_universe.py`'s 85% bar, so it does not
clear. 1,997 proven rows, 412 placeholder.

The recovery sweep pulled **2 of the 4** missing releases from those dates —
`ind_prs10032021.pdf` and `ind_prs20092021.pdf` — but neither is a sectoral
review, so both add **zero** events:

| recovered | effective | actually contains |
|---|---|---|
| `ind_prs10032021.pdf` | 2021-03-31 | Alpha 50, High Beta 50, Low Volatility 50, NIFTY100 Alpha 30 / Low Vol 30 |
| `ind_prs20092021.pdf` | 2021-09-30 | NIFTY Midcap Select |

NSE published the strategy and sectoral reviews as separate releases on those
dates, and only the strategy ones survive in the archive. Coverage stays 77% —
verified by inspecting both files, not assumed from the event count.

---

## #2 — Decision journal: git was the archive

`archive/pool_a_daily_trade_sheet.json` is overwritten daily, so one snapshot
exists on disk. But CI commits state back to the repo — **git history held 40
versions**. Same for `dip_buyer_trades.json` (164 commits) and `master_regime.json`
(97).

**261 entries, 2026-03-20 → 2026-08-11:** 181 scanner `SKIPPED`, 30 Pool B buys,
22 Pool B exits/sells, 25 Pool A trades, 3 regime changes.

**The number nobody had: what the Pool A freeze cost.** All 181 skipped
candidates replayed under their own published stop, target and 20-day horizon:

| exit | n | avg | total |
|---|---:|---:|---:|
| STOP_LOSS | 90 | −4.69% | −208,881 |
| TAKE_PROFIT | 58 | +7.23% | +205,368 |
| TIME_STOP | 33 | +1.70% | +28,259 |
| **all** | **181** | **+0.29%** | **+24,746** |

Win rate 45%. **+0.29% per trade before costs → roughly −0.21% at 50bps.** The
freeze cost nothing and probably saved money. That decision was taken on a regime
call; this is the first time it has been measured.

Caveat stated in the output: these are overlapping single-position outcomes, not
a portfolio — Pool A could not have held all 181 at once, so the honest reading is
the per-trade edge, not the summed rupees.

---

## #3 — HMM: certified by contribution, and the defect is switching

QS-VALIDATE's gates assume something that trades. HMM classifies. So the
certifiable object is the **difference the overlay makes** — same book, with and
without the posture scaler, and **switching charged** at 50bps × |Δscaler|. Every
prior HMM comparison used gross returns, which silently gifts the overlay 196
free round trips.

| Book | base | overlay gross | overlay **net** | max DD |
|---|---:|---:|---:|---|
| Equal-weight PIT | 229.9% | 297.8% (+67.9) | **179.3% (−50.6)** | −23.6% → **−8.9%** |
| PA52 (₹119L base) | 207.6% | 253.0% (+45.4) | **147.9% (−59.7)** | −25.3% → **−10.7%** |

**The regime call carries real information — it more than halves drawdown on both
books. The implementation destroys more than it adds.** 196 switches, median
posture run **2 days**, 134 of 203 runs under 5 days. The recorded blockers
(`switching WARN`, 202 switches) are exactly right and now quantified.

The defect is switching frequency, not the classifier. Hysteresis or a minimum
hold is the obvious next experiment, and it has a clear target: the overlay needs
to keep its drawdown benefit while giving back less than ~50 points of return.

---

## Bugs found and fixed during the run

- **PDF section bounding** — the last heading's section ran to end-of-document and
  swallowed the broad-market lists: one file parsed to 722 events for a single
  index. Bounded to the next heading at any level.
- **Two file generations** — 2022-24 releases use flat `15) Nifty Auto`, 2025+ use
  grouped `2) sectoral:` → `a) Nifty Auto`. Category-based bounding silently
  dropped 9 of 12 files.
- **Substring index matching** — "Nifty Financial Services **Ex-Bank**" merged into
  Financial Services. Now matched exactly against the fetched roster names.
- **Interval shift** — emitting segments *after* un-applying dropped the anchor
  segment entirely and shifted every interval one step early.
- **Compounding a non-return series** — PA52's daily marks divided by a ₹10L base
  produced "returns" past −100%; compounding sent the curve negative and printed
  −100% base / +96,738% overlaid. Normalised to the ₹119L actually employed. Same
  class as the −181.9% drawdown bug from 2026-08-12.
- **HTML served as CSV** — the Private Bank slug returned 78KB of HTML with
  status 200; the required-columns check caught it.

---

## State

Board: **49 items · 5 done · 22 partial · 19 open · 3 dead**, 49/49 verified
against code, all 6 consolidation checks passing.

`px.parquet` untouched by design, so PA52 / MACD / Supertrend certifications
remain valid and no re-certification is owed.
