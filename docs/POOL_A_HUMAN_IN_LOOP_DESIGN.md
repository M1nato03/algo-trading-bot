# Pool A — human-in-the-loop redesign

**Source:** handwritten notes, captured 2026-08-12. Status: **design capture only,
nothing built.** Recorded before implementation so the intent does not get lost
or quietly reinterpreted.

---

## 1. What the notes say (verbatim structure)

**Page 1 — Pool A**

```
Sentiment ─┐
           ├─ Indicators ─ Current strategy / confidence scores
Graphs ────┘
(to read / self analysis)      → Dashboard-type
                                      ↓
                            Human  /  Auto (AI)

Self-analysis ──┬→ Reading graphs
                ├→ Identifying traps
                ├→ Common sense
                ├→ Actual sentiment as per my POV
                ├→ Tips
                └→ TradingView analytics
```

**Page 2 — Additions**

- Extra news sources
- Live charts like TradingView for each stock to analyse
- *"Kaik evu add kri sakiye ke eni pase badho data jai, mari pase ave evi rite
  pachi hu ene kav ke aa maru opinion chhe, eni pr thi ek analysis run kre pote
  ane SL, TP etc. badhu kyl"*

  → All the data goes to the system, reaches me in a readable form, then I tell
  it *"this is my opinion"*, and it runs its own analysis on top of that and
  returns SL, TP and the rest.

---

## 2. My reading of it

Pool A stops being a black box that emits orders and becomes a **cockpit**:
one screen that assembles everything needed to form a view, then accepts the
human view as an *input* and computes the trade around it.

The decisive line is the third addition. Today the flow is one-way —
scanner → SL/TP → sheet, with no place for a human read. The note asks for a
**round trip**:

```
data  →  presented for human reading  →  human states a POV  →
         analysis RE-RUN conditioned on that POV  →  SL / TP / size / hold
```

The `Human / Auto (AI)` fork reads as two modes over the same panel, not two
products: the same assembled evidence either gets analysed by you, or by the
model — so the two can be compared over time. That comparison is the useful
part: it turns "my gut vs the machine" into a scoreboard.

The six self-analysis items are what *you* do that the system currently does
not support. Four are display problems (reading graphs, TradingView analytics,
tips, live charts); two are not — **identifying traps** and **common sense**
are judgement, and the note places them on the human side deliberately.

---

## 3. What already exists

| Piece | Where | State |
|---|---|---|
| **SL / TP / sizing** | `archive/pool_a_daily_trade_sheet.json` | **already computed** — `stop_loss_price` 524.14, `take_profit_price` 585.05, `atr_14` 12.18, `risk_pct`, `holding_period_days` 20 |
| Confidence scores | same sheet | XGBoost `probability` per name (0.983, 0.979…) |
| Sentiment | `intel` / FinBERT-India-v1 | 78 stocks, 114 headlines, last 2026-07-30 |
| Market mood | `fear_greed.json` | 49.5 Fear · vix, sma distance, adv/dec, gold vs nifty, highs vs lows |
| Regime | `master_regime.json` | BEAR 56d, 200-SMA |
| Indicators | scanner features | ATR14, SMA50/200, RSI, Δ200-SMA |
| Dashboard shell | 8-view terminal | Pool A view already renders sheet + holdings + history |

**The SL/TP engine is not missing.** It runs daily and is ignored —
`trade_allowed=False`, `SCANNER_CANDIDATES_ONLY`, and Pool A has been frozen in
GOLDBEES/EBBETF0430 since 2026-04-23 with ₹543 cash. The gap is not computation,
it is that nothing consumes it and there is no way to put a human view in.

## 4. What is missing

1. **An opinion input.** No structure exists for "this is my POV". Needs to be
   typed, not free text, or the analysis cannot condition on it — e.g. direction,
   conviction, horizon, and *why* (from a fixed list: breakout / news / reversal /
   sector / trap-suspected).
2. **Conditioning.** SL/TP must actually change with the POV, otherwise the round
   trip is theatre. A bearish POV on a 0.98-probability name should widen the
   stop, cut the size, or veto the trade — and say which.
3. **Live per-stock charts.** The terminal draws equity curves, not candlesticks
   with indicators. This is the largest build item on the page.
4. **Extra news sources.** Currently FinBERT over one headline set, last updated
   2026-07-30 — 13 days stale as of writing.
5. **Disagreement ledger.** If Human and Auto are two modes, every divergence
   should be logged with the outcome. Without it there is no way to learn whose
   read is better, and the fork is decoration.

## 5. Answers (2026-08-12) and what they imply

Nothing is being built yet — this section records the decisions and, more
importantly, what each one obliges the design to do *before* it can be decided.

### 5.1 Veto or adjust — "not decided, we'll decide from the algo's performance"

This is the right call, but it is only *possible* if the data to decide it is
being collected from the first day. Performance can only settle the question if,
for every POV, all three branches are recorded:

- what the model said on its own,
- what you said,
- what was actually done — and what each of the other two **would** have returned.

Without those counterfactuals the question stays undecidable forever, because
you will only ever observe the branch you took. This is the same failure as the
arena: 13 headline returns and no way to choose between them, because nothing
recorded where any of them came from.

So the deferral has a build consequence: **the journal is not a later feature,
it is the first one.** A cockpit that ships without it produces six months of
opinions and still cannot answer "did my POV help?".

Two properties it must have:
- **The POV is written before the outcome and is immutable.** A view edited after
  the move is hindsight, and hindsight scores 100%.
- **Abstentions count.** Days you look and choose not to act are data. Dropping
  them inflates the hit rate of the days you did act.

### 5.2 Only in BULL, or per HMM

Consequences worth seeing before committing:

- **The regime has been BEAR for 56 trading days (~2.7 months).** A BULL-gated
  cockpit would have had zero activity in that entire period. It cannot be
  validated in the regime we are actually in.
- **Therefore run it in shadow during BEAR anyway** — record POVs, record what
  the system would have done, deploy no capital. That is exactly how you arrive
  at the BULL flip with enough journal to answer 5.1 instead of starting to
  collect data on day one of the regime you care about.
- **HMM is currently `UNCERTIFIED · NO PROVENANCE`** in the re-certified arena.
  Gating capital on its call means the cockpit inherits a dependency whose own
  number did not survive the audit. It needs to clear QS-VALIDATE before it gets
  to decide when Pool A wakes up — otherwise the freeze/unfreeze decision rests
  on the same kind of unverified figure this whole exercise removed.
- **Worth questioning later, not now:** the dashboard's own Pool A note says the
  late-entering full freeze *underperforms*. Gating human judgement to BULL only
  removes it from precisely the regime where a defensive sleeve is doing badly
  and judgement might be worth most. Not a decision to take today — but the
  shadow journal in BEAR is what would let you take it with evidence.

### 5.3 Charts — build, or TradingView if it is accurate and undelayed

The real constraint is not the chart widget, it is the **data entitlement**.

- NSE real-time is licensed. TradingView's free tier for NSE is delayed; live
  NSE data sits behind a paid plan, so "delay vagar" is very unlikely to be free.
  This needs to be verified against their current NSE terms before either path
  is chosen — I have not verified it, and it decides the whole question.
- Building our own has the same problem from the other side: the panel is EOD
  bhavcopy, and yfinance intraday is itself delayed and unreliable. Own charts
  would be *more* controllable but no less delayed.
- The only genuine real-time path already half-exists: the broker. Kite-format
  payloads are already being logged; Kite Connect provides real-time quotes and
  historical bars with a subscription. That is the actual decision — pay for a
  feed, or accept delay.
- **And ask whether no-delay is worth paying for at all:** the sheet's holding
  period is 20 days and the stop is ATR-based. For a positional system, a 15-min
  delay changes very little. The value of real-time here is probably low — which
  makes "build our own on EOD/delayed data" the cheap and honest option.

### 5.4 Tips — externally received "this stock is good to buy/sell"

This is an **input channel, not system output** — that changes the design
materially, and it is the highest-risk item on the page.

- The plumbing likely already exists: `search_telegram_groups.py` and
  `telegram_alert.py` are tracked, and the Telegram session is being kept alive
  precisely because it feeds news. Tips would arrive through the same pipe.
- **A tip must be stored as evidence with a source, never as signal.** The
  correct treatment is a per-source hit rate accumulated over time. A source
  running at 20% should *reduce* conviction when it fires, not raise it.
- **Timestamp before the move, or it is worthless.** A tip logged after the price
  has already run cannot be distinguished from noticing the move. The capture
  time, not the reading time, is the record.
- Retail tip channels are the most adversarial data source in the whole system —
  pump-and-dump and paid promotion are the norm, not the exception. Treating them
  as scored, sceptical evidence is the only safe framing, and it happens to be
  the same journal machinery as 5.1.

### 5.5 The single thread through all four

Three of the four answers (5.1, 5.2, 5.4) resolve to the same missing component:
**a decision journal that records who said what, when, and what happened next.**
Only 5.3 is a pure engineering/licensing question.

That is the thing to build first when we do build. Not the panel, not the charts
— the record underneath them. The arena had to be torn down and rebuilt because
its numbers had no provenance; shipping a cockpit whose *opinions* have no
provenance would repeat that at a higher cost, because opinions cannot be
back-filled the way a backtest can be re-run.

---

## 6. Original open questions (now answered above)

1. **Does the POV veto, or only adjust?** If you say bearish on a name the model
   likes at 0.98, does it drop out entirely or come back smaller with a wider
   stop?
2. **Does Pool A unfreeze for this?** It is in gold/debt with ₹543 cash. A
   cockpit with no capital is a simulator. Unfreeze, run it shadow-only against
   the frozen sleeve, or paper-trade a separate slice?
3. **Charts: build or embed?** A real candlestick+indicator chart is a large
   build. TradingView's widget is free to embed but needs network, which the
   current read-only terminal deliberately avoids.
4. **What is "tips"?** Trade ideas from the system to you, or a place for you to
   store your own rules-of-thumb so they can be checked later?

## 6. Explicitly not doing

- **Telegram session is not being touched.** Revoking it breaks news ingestion;
  decision taken and reaffirmed. `.env` remains the open security item, tracked
  separately.
