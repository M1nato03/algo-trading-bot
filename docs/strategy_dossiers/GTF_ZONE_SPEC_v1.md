# GTF_DAILY_ZONE_PROXY_v1 — zone specification

**Status: `UNSIGNED_AWAITING_REVIEW`.** Written unattended overnight 2026-08-14.
Jenil has not signed this. Until he does, nothing here may be promoted past
`RAW_IDEA`, and the backtest that accompanies it is a research result, not a
candidate.

**Governance:** `promotion_eligible False` · `tiny_paper_allowed False` ·
`production_allowed False` · `live_router_allowed False`.
This does not authorize live trading, broker execution, tiny paper, or production
routing.

---

## What this is, and what it is not

GTF ("Get Together Finance") teach institutional demand & supply zone marking in
their free YouTube course *Trading In The Zone — Full Course (Mission 2.0)*. This
document is the executable specification derived from that teaching.

**It is named a PROXY on purpose.** GTF's method is multi-timeframe: the zone is
marked on a higher timeframe and the entry is refined on a lower one. `px.parquet`
has daily bars only, so **the lower-timeframe entry cannot be tested at all**. A
negative backtest result falsifies this daily proxy — it does not falsify GTF's
method, and reporting it as though it did would be a false claim about someone
else's course.

**Definition, never evidence.** The course is used only to define what a valid zone
*is*. It is never used as evidence that zones *work*. Three separate contaminants
make the course's own examples worthless as evidence: the instructor shows examples
that worked (pedagogical survivorship); on a chart shown after the fact the
"correct" zone is by construction the one price reversed from (hindsight
selection); and a definition informed by outcomes silently absorbs those outcomes.
The panel answers whether zones work. The course answers only what a zone is.

---

## Provenance

| | |
|---|---|
| Source | `https://www.youtube.com/watch?v=HDGNBqyEMQs` |
| Title | Ep3 — Demand & Supply in the Stock Market \| Demand & Supply Zone Marking |
| Playlist | `PLJIPsAFU4EXYRMAsPMN7QmHHoGCS6DIQ5` — Trading In The Zone, Full Course (Mission 2.0) |
| Channel | GTF - A STOCK MARKET INSTITUTE (verified via oEmbed) |
| Language | Hindi · 140 min · public, free |
| Rights posture | `PUBLIC_VIDEO_MODEL_READ_NO_DOWNLOAD` — read from its public URL by a first-party model API. Not downloaded. No verbatim transcript stored. Cards carry paraphrase only. |
| Extraction | `gemini-3.5-flash-lite`, temperature 0, 764,645 input tokens per pass |
| Passes | **2 independent passes** (25 and 33 cards). A third 429'd — the free tier throttles hard on ~765k-token requests, which incidentally confirms the key is free-tier and the spend was ₹0. |

### Cross-pass verification

Every structural rule in §A was recovered independently by both passes, with
timestamps agreeing to within seconds:

| Rule | pass 1 | pass 2 |
|---|---|---|
| demand proximal = highest **body** of base candles | 45:02 | 46:00 |
| demand distal = lowest **wick** of base candles | 45:02 | 46:11 |
| body-to-wick marking stated as its own rule | — | 55:12 |
| fresh = proximal never touched since formation | 53:04 | 53:07 |
| tested = touched, therefore played out | 53:26 | 53:39 |
| demand leg-out must be green and exciting | 13:25 | 13:25 |
| a zone has exactly three elements | 14:33 | 14:34 |
| DBR / RBR / RBD pattern definitions | 05:46 / 06:29 / 10:18 | 05:46 / 07:07 / 11:00 |
| search leftward and down from CMP | 36:26 | 36:30 |

**Numeric parameters: zero pinned, by both passes.** Neither pass returned a single
threshold — no body/range cutoff, no maximum base count, no departure multiple.
The only "numbers" recovered were structural counts (three elements, two patterns
per side). The extractor was explicitly instructed never to invent a number, and
across 58 cards at HIGH confidence it invented none. That is the strongest
available evidence that §A is real teaching rather than model confabulation — and
the direct reason every threshold in §B is marked FREE.

Pass 2 adds one grading claim not in pass 1 (17:21: *a stronger leg-out makes the
zone more powerful*). Directionally it supports `min_leg_body_mult` mattering, but
it names no number, so it enters as a falsification prediction (P3), never as a
pinned value.

Every rule below carries the `MM:SS` timestamp it came from, so any claim here can
be audited against the video in about thirty seconds.

---

## A. Structure — DOCTRINE_PINNED

These are stated explicitly by GTF. They cost no search.

| # | Rule | Source |
|---|---|---|
| A1 | A zone has exactly three components: **leg-in**, **base** (one or more candles), **leg-out**. | 14:33 |
| A2 | Both the leg-in and the leg-out must be **exciting** (large-body) candles. | 16:42 |
| A3 | The **leg-out colour determines the zone type**: green leg-out → demand, red leg-out → supply. | 13:25, 17:47 |
| A4 | The **leg-in may be either colour**. This is what produces four patterns rather than two. | 18:02 |
| A5 | **DBR** (drop-base-rally) and **RBR** (rally-base-rally) are demand. **RBD** and **DBD** are supply. DBR/RBD are reversal patterns; RBR/DBD are continuation. | 05:46, 06:29, 07:22, 10:18, 11:33, 25:34 |
| A6 | **Demand zone lines: proximal = the highest BODY of all base candles; distal = the lowest WICK of all base candles.** | 45:02 |
| A7 | **Supply zone lines: proximal = the lowest BODY of all base candles; distal = the highest WICK of all base candles.** | 76:56 |
| A8 | A zone is **fresh** if price has never returned to touch its proximal line since formation. | 53:04 |
| A9 | Once price touches or penetrates the proximal line and moves away, the zone is **tested / played out and should no longer be traded**. | 53:26 |
| A10 | A base may contain one, two, three **or more** candles. | 18:15 |
| A11 | Demand zones sit below current price, supply zones above; the search is leftward from the current-price line. | 34:21, 36:26, 37:37, 73:15, 73:48, 74:26 |

A6 and A7 are the load-bearing ones, and they were the strongest reason to read the
video rather than a written summary: the asymmetry — **body** for the entry line,
**wick** for the protective line — is exactly the sort of detail that prose
summaries flatten, and flattening it would put the stop inside the noise.

## B. Thresholds — FREE, not doctrine

> **CORRECTION, 2026-08-14 evening.** The paragraph below says "GTF states no
> numbers". That is true **of Ep3**, and it was wrong to let it stand as a claim
> about the course. Ep7 alone yields, in its first twenty minutes, a Simple Moving
> Average period of **50** and a lookback of **7 candles** — concrete parameters of
> exactly the kind Ep3 lacks. The original conclusion was an artifact of having read
> one episode of twenty, because the others exceeded the API's context window at the
> time. That limit has since been removed by clipping. Treat §B as *v1's* parameter
> provenance, not as a finding about GTF. See `GTF_ZONE_SPEC_v2.md` when it lands.

**GTF states no numbers for any of these** *(in Ep3)*. The extraction returned 25
cards at HIGH confidence with only two numeric parameters in the whole episode, both
trivially "3 components". The model was explicitly instructed never to invent a
number and it did not — which is itself the strongest evidence the extraction is
not confabulating.

So every threshold below is **my choice, not GTF's teaching**, and each is set by a
stated principle rather than by trying values.

| Parameter | Value | Why this value, given nobody states one |
|---|---|---|
| `base_body_max` | 0.50 | The only choice-free split: body is more, or less, than half the range. Makes "base" and "exciting" exhaustive and mutually exclusive, which matches GTF's strictly binary language (A2). Any other number invents a third class GTF never mentions. |
| `exciting_body_min` | 0.50 | Not independent — it is the same cut as `base_body_max`. Counts as one choice, not two. |
| `max_base_candles` | 6 | A11 explicitly declines to give a maximum. Set generously so it does not bind, and **verified inert**: only **1.69%** of the 18,378 detected zones sit at the cap. A cap that does not bind is not a search knob. |
| `min_leg_body_mult` | 1.0 | The minimal non-trivial requirement that a leg be *impulsive relative to the rest it interrupts* — leg body ≥ 1× the mean base range. Scale-free, so it needs no ATR warmup and behaves the same on a ₹50 and a ₹5,000 stock. |
| `stop_buffer_atr` | 0.0 | Stop sits exactly at the distal line. Any buffer is an unstated choice; zero is the only value that adds nothing. |
| `fresh_only` | True | **Actually pinned by A8/A9** — GTF say a tested zone should not be traded. Listed here only because it is a code flag. |
| `target_rr` | 3.0 | Fallback when no opposing supply zone exists above entry. **Weakest link in this spec** — targets are taught in Ep4, which the free-tier quota did not permit ingesting. Flagged for the morning. |
| `max_hold_bars` | 60 | Not from GTF. Present because without a time stop, losers never close and G8 becomes meaningless — which is precisely how PA52 fails. |
| `max_zone_age_bars` | 250 | ~1 year. Bounds the search; not stated by GTF. |

## C. Accounting conventions — pre-declared

| | |
|---|---|
| Entry | Zone must be **touched** on bar *i* (`Low[i] ≤ proximal`), fill at `Close[i+1]`. |
| Why not a limit fill at the proximal | This engine has no limit orders, and a limit fill would be optimistic in the worst way: on a daily bar you cannot know whether the limit filled before or after the day's move, and a demand-zone buy limit fills *precisely on the days price fell into it* — the adverse-selection case. The optimistic variant may be reported as a sensitivity, never as the headline. |
| Stop | **Close-based**: exit when `Close ≤ distal`, fill next close. Follows the PA52 precedent (`pa52_engine.py:89`). More forgiving than intrabar, fatter left tail, and it changes skew — which changes G5. |
| Target | Nearest opposing supply zone above entry that formed before the entry bar; else `entry + 3 × risk`. |
| Direction | Long only — matches PA52, Supertrend and MACD. |
| Sizing | `NOTIONAL = 50,000` fixed, unchanged. **This therefore tests GTF's zone-SELECTION claim, not GTF's risk-management claim** — under equal notional, risk per trade varies with stop width, the opposite of the doctrine. |
| Portfolio | 19-slot admission, `floor(CAP / (NOTIONAL × (1 + 50/2/10⁴)))`. |
| Costs | 50 bps round trip (25 bps/side). |

## D. Scope limits

- Daily bars only. **The lower-timeframe entry is untestable.** Weekly zones are
  resampleable; **monthly are not** — only ~13 monthly bars of warmup exist before
  the arena window.
- Zone-age left-censoring: zones may form from 2020-01-01, trades only from
  2021-02-01. A zone formed in 2019 is invisible.
- Universe 463 names (`in_univ & verified`), 2021-02-01 → 2025-12-31.
- Long only; supply zones are detected and used **as targets**, never shorted.

## E. Census — measured, no P&L

18,378 zones over 460 of 463 symbols. DBD 29.8% · DBR 26.4% · RBR 22.5% · RBD 21.3%.
Base length 1 candle 54.4%, 2 → 23.2%, 3 → 11.1%, ≥4 → 11.2%.
Zone depth median 0.50 × ATR14. Leg-out body median 1.44 × base range.
41.4% of zones are retested within 250 bars; 58.6% never are.
**6,645 tradeable demand entries** in the window — inside the pre-declared
[200, 20,000] band. Median **3** entry signals per trading day (p95 18, max 83),
comfortably below 19 slots, so the admission layer is not silently acting as the
strategy.

## F. What needs Jenil's decision

1. **`target_rr = 3.0` is a guess.** Ep4 (*Best way to mark Entry, Stoploss and
   Target*) is the authority and was not ingested — the free tier 429'd. Either
   confirm 3.0 or let Ep4 be read and this re-derived.
2. **Confidence in the pass count.** A parameter is only allowed to be pinned when
   independent passes agree. See §Provenance for how many passes actually landed;
   if only one did, treat every value in §B as unverified-single-pass.
3. **Whether a daily-only proxy is worth carrying at all**, given §D. It is
   defensible as a first pass, but it is not GTF's method.
4. **`max_hold_bars = 60`** is mine, not GTF's. It exists so G8 means something.
   A GTF purist would hold until the zone target or the stop, forever.

Related: `E:/Python/quant_panel/gtf_zone_engine.py`, `gtf_fixtures.py`,
`gtf_zone_census.py`, `gtf_preregistration.json`,
`gtf_course/raw/HDGNBqyEMQs_pass*.json`.
