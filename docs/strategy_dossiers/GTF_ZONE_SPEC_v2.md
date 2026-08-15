# GTF_DAILY_ZONE_PROXY_v2 — zone specification

**Status: `UNSIGNED_AWAITING_REVIEW`.** Derived 2026-08-15 from eight episodes of
GTF's free YouTube course, two independent extraction passes each, then read by six
independent topic readers and partially attacked by a refutation pass.

**Governance:** `promotion_eligible False` · `tiny_paper_allowed False` ·
`production_allowed False` · `live_router_allowed False`.
This does not authorize live trading, broker execution, tiny paper, or production
routing.

---

## What changed since v1, and why v1's verdict does not stand

v1 was built from **one** episode. It scored 4/9 and I reported that as a result. It
was not one: the specification was incomplete in ways that were invisible until the
rest of the course was read.

| | v1 | v2 |
|---|---|---|
| zone selection | **every** zone traded — 2,116 trades | **nearest fresh zone per side, one at a time** |
| setup quality | no filter at all | GTF's 7-point trade score |
| direction filter | none | ITF trend gate (weekly SMA-50) |
| location | none | curve position (LOC/EQB/HOC) |
| distal line | base candles only | master rule across leg-in, base, leg-out |
| leg-out validity | breaks the base range | must also **close** beyond the leg-in extreme |
| freshness | binary, dead after one touch | scored ladder 3 / 1.5 / 0 |
| target | 3R (my guess) | 2R, bounded by the opposing zone |
| stop | exactly at distal | beyond the distal |

The single largest is the first. GTF mark **one** fresh demand zone and **one** fresh
supply zone from current price and trade those. v1 traded the entire detected
population, which is not a degraded version of the method — it is a different method.

---

## Provenance and how contradictions were settled

Eight episodes: Ep3 zone marking, Ep4 entry/stop/target, Ep6 candle anatomy,
Ep7 multi-timeframe, Ep8 trade score, Ep10 risk, Ep15 revision, Ep17 candlestick
patterns. 887 distinct claims, 220 recovered by both passes, 72 performance claims
barred from setting any parameter.

**Timestamps were repaired before this spec was written.** The clipped extractor
double-applied each clip's offset, producing citations past the end of the video
(cards at 04:51 on a 160-minute episode). 1,640 citations were corrected and verified
against measured durations. Coverage itself was complete — an earlier reading that
45% of Ep8 was never ingested was checked and found wrong.

Six contradictions were live. How each was settled:

| contradiction | resolution | basis |
|---|---|---|
| base candle body large or small | **small (<50% of range)** | The four "large" recoveries are algebraically one claim recovered four times, not four independent ones. A large-bodied base would be geometrically indistinguishable from the legs, which Ep3 requires to be exciting — the structure would collapse. A re-read framed as a forced binary at three timestamps returned SMALL, HIGH confidence, at all three. |
| proximal from ALL base candles or the FIRST | **all** | 5 passes (Ep3, Ep4) against 2 (Ep6). Ep6 also carries an inverted supply proximal and scrambled orientation labels elsewhere. |
| distal on a wick or a body | **wick** | 6+ passes against 1. |
| one touch kills a zone, or halves its score | **halves its score** | The scored ladder (3 / 1.5 / 0) is 2-pass and operational; the binary "played out" reading cannot coexist with a 1.5-point tier for a once-tested zone. |
| target = 2R or the opposing zone | **both, as a gate** | Target is the nearest opposing zone; if that does not clear 2:1 from entry, the setup is not taken. |
| entry at the proximal or just inside it | **immaterial here** | Sub-tick on a daily bar, and this engine fills at the next close regardless. Recorded so it is not mistaken for an unmodelled rule. |

**Parked, not resolved:** whether to take only 7/7 setups or accept 6/7. Ep8 states
the 7/7 rule explicitly and also says a 6/7 can be the better trade when its single
leg-out is explosive. v2 uses **7/7** as the pre-registered configuration and tests
6/7 as a falsification prediction, not as a candidate.

---

## A. Geometry — DOCTRINE_PINNED

| # | rule | passes |
|---|---|---|
| A1 | A zone is exactly three parts left to right: leg-in candle(s), base candle(s), leg-out candle(s). | 4 |
| A2 | Four patterns only: DBR and RBR are demand; RBD and DBD are supply. DBR/RBD are reversal, RBR/DBD are continuation. | 4 |
| A3 | The base-vs-exciting split is body ÷ (high − low) at **0.50**. Exciting is above it, base at or below. | 4 |
| A4 | Both leg-in and leg-out must be exciting. | 2 |
| A5 | The leg-out's colour sets the zone type: green → demand, red → supply. The leg-in may be either colour. | 2 |
| A6 | **Demand:** proximal = highest body edge `max(open, close)` across **all** base candles; distal = lowest wick across them. **Supply:** mirrored. | 5 |
| A7 | The proximal line is always a body level, never a wick. | 2 |
| A8 | **Master distal rule.** Inspect leg-in, base and leg-out; place the distal at whichever holds the most extreme wick. The proximal never moves. | 2 |
| A9 | For **continuation** patterns (RBR, DBD) the exception applies to the leg-out only — the leg-in belongs to the prior move. For **reversal** patterns (DBR, RBD) all three are examined. | 2 |
| A10 | **Imbalance gate:** the leg-out must break clean out of the base candles' range. | 2 |
| A11 | **Closing concept:** the leg-out must *close* beyond the leg-in's extreme — above the leg-in high for demand, below the leg-in low for supply. A poke that closes back inside grades the zone weaker, not invalid. | 2 |
| A12 | The leg-out must be a fully closed bar; the zone does not exist until it closes. | 4 |
| A13 | A base may hold one candle or several. In a multi-base zone the origin is the first base candle; touching or overlapping bases are one zone, not two. | 2 |

## B. Selection — DOCTRINE_PINNED, and entirely absent from v1

| # | rule | passes |
|---|---|---|
| B1 | From current price, look left and take the **nearest fresh demand zone** and the **nearest fresh supply zone — one per side.** Not the whole population. | 2 |
| B2 | Freshness is judged against the **proximal line** alone, from the moment the leg-out closes. | 2 |
| B3 | A zone tested once is not dead — it scores 1.5 of 3 freshness points. Zero freshness begins at the second test. | 2 |
| B4 | **Trade score, out of 7**, computed on the execution timeframe only: freshness 3 / 1.5 / 0 · strength 2 (≥2 exciting leg-outs, or 1 with a gap) or 1 (1 without a gap), capped at 2 · time-at-base 2 (1–3 candles), 1 (4–5), 0 (6+). | 2 |
| B5 | Take 7/7 setups. *(Contested — see Parked above.)* | 2 |
| B6 | Tie-break toward the zone coinciding with the higher-timeframe location level; higher-timeframe zones outrank lower ones. | 2 |

## C. Direction and location — DOCTRINE_PINNED, absent from v1

| # | rule | passes |
|---|---|---|
| C1 | Trend uses a **50-period SMA** and nothing else. | 2 |
| C2 | Read it by counting **7 candles back**, taking the SMA value there, and judging the direction into the current point. | 2 |
| C3 | Trend is read on the **Intermediate** timeframe — one step below the location timeframe, never on the location timeframe itself. | 2 |
| C4 | A demand zone is tradeable long **only if the ITF trend is up**. Trend overrides curve: a zone low on the curve is still skipped when the trend opposes. | 2 |
| C5 | **Curve.** Anchor between the nearest fresh demand proximal and the nearest fresh supply proximal; split into thirds — LOC / EQB / HOC — plus VLOC below and VHOC above. | 2 |
| C6 | Buy only at LOC or VLOC; sell only at HOC or VHOC; at EQB take direction from trend instead. | 2 |
| C7 | **Cascade MIT** (monthly income trade): Monthly location, **Weekly** trend, **Daily** execution. The only cascade whose tiers are all constructible from a daily panel. | 4 |

## D. Entry, stop, target — DOCTRINE_PINNED

| # | rule | passes |
|---|---|---|
| D1 | Long entry sits on the current-price side of the proximal line; the stop sits beyond the distal. Supply mirrors it. | 2 |
| D2 | Exceptional marking widens risk and lowers the reward-to-risk — it is the stop that moves, never the entry. | 2 |
| D3 | Default target = entry + 2 × (entry − stop). | 2 |
| D4 | Target is also bounded by the nearest opposing zone on the **intermediate** timeframe — weekly, under MIT. | 2 |
| D5 | **Minimum 2:1 gate:** a setup that cannot deliver 2:1 is not taken. | 2 |
| D6 | Entry, stop and target are fixed in advance as resting orders, and the trade is held for the full target. | 2 |

## E. Thresholds that are OURS

GTF never state these. Each is set **once**, by the stated principle, and never
searched. 91 such gaps were catalogued across the six topics; these are the ones a
daily backtest cannot avoid choosing.

| parameter | value | principle |
|---|---|---|
| `min_leg_body_mult` | 1.0 | The minimal non-trivial test that a leg is impulsive relative to the rest it interrupts. Scale-free, needs no warmup. |
| `stop_buffer_atr` | 0.0 | D1 says "beyond the distal" without a distance. Zero is the only value that adds nothing; any buffer is an unstated choice. Note this makes the stop tighter than GTF's. |
| `max_zone_age_bars` | 250 | ~1 trading year. Bounds the search; not stated. |
| `max_hold_bars` | 60 | Not GTF's — D6 says hold for the target. Present only so losers close and G8 stays meaningful. |
| `entry_fill` | next close after the proximal is touched | The engine has no limit orders. Pessimistic by construction. |

## F. Scope limits — state these before reading any result

- **Daily bars only.** Under MIT the location tier is Monthly, and only ~13 monthly
  bars of warmup exist before the arena window. v2 therefore implements **Weekly
  trend + Daily execution** and approximates location on weekly. That is two thirds
  of one real cascade, and the result must be read as such.
- **Equal notional, ₹50,000 fixed.** This tests GTF's zone-**selection** claim, not
  their risk-management claim. Ep10's sizing doctrine is untestable here by
  construction.
- Long only. Supply zones are detected and used as targets and as curve anchors,
  never shorted.
- Universe 463 names, 2021-02-01 → 2025-12-31.
- The 25% partial-test tolerance is **not implemented**: its meaning is unstable
  across recoveries (tolerance vs downgrade) and the two readings point opposite
  ways. Recorded as a known omission.

## G. What Jenil must decide

1. **7/7 or 6/7.** The one genuinely unresolved selection rule.
2. **Whether a two-thirds cascade is worth carrying at all**, given F.
3. **Sign or reject.** Nothing here is promotable while this is `UNSIGNED`.

Sources: `gtf_course/gtf_doctrine_cards.csv`, `gtf_doctrine_pinned.csv`,
`gtf_topic_readings.json`, `raw/*_pass{1,2}.json`.
Related: `GTF_ZONE_SPEC_v1.md`, `GTF_V2_AUDIT.md`, `GTF_V2_PLAN.md`.
