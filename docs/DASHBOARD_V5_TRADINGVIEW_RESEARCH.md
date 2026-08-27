# Dashboard v5 — TradingView research + transparency requirement

**Captured 2026-08-12. Research and design capture only — nothing being built.**
Sequencing agreed: this comes *after* the urgent priorities, not before.

---

## 1. New notes captured

**4) Journal type — so the algo does not fail**

- (i) *why* it bought / sold
- (ii) *when* it bought / sold
- (iii) if SL hit — what was the mistake
- (iv) learn from its mistakes → self-learning AI algo

**5) Find 6–7 more ideas yourself** to add to the web-page/site.

**Dashboard — web-page/site**

1. A bit cleaner
2. Should have transparency
3. Whatever is running / being built in the background, where it has reached,
   how it is going

**Stated purpose, in his words:** *"that way I can correct the algo if it is
wrong, decide if it's trustable."* That is the requirement. Not decoration —
the dashboard's job is to make the system **auditable by eye**.

Note that (4) is the same decision journal I arrived at independently from the
Pool A notes, with one addition I had not proposed: **(iv) self-learning.**
That is a much bigger claim than logging — it means the journal is training
data, not just a record. Worth separating: (i)–(iii) are a ledger and are
buildable now; (iv) is a model and should not be attempted until the ledger has
enough entries to learn from.

---

## 2. TradingView research

### 2.1 Layout — four surfaces around one workspace

| Surface | Contains |
|---|---|
| **Top toolbar** | symbol, interval, chart type (20+), indicators/strategies, alerts, bar replay, undo/redo, **layouts**, quick search, snapshots, publish |
| **Left toolbar** | drawing tools grouped by kind — cursors, trend lines, Gann/Fib, Elliott, forecasting, shapes, annotation, measurement, magnet/lock/sync |
| **Right sidebar** | watchlist w/ financials, alerts, **object tree**, screeners, Pine editor, economic calendar, news flow, portfolio, fundamentals, community |
| **Bottom panel** | intervals + presets, timezone, price-scale config — **and the Pine editor / backtest output / Strategy Tester** |

**The single most transferable idea: the Strategy Tester lives in the bottom
panel, under the chart, not on its own page.** You see the strategy's equity
curve, trade list and stats in the same field of view as the price it traded.
Our arena is a separate view you have to navigate to, so a strategy's claim and
its evidence are never on screen together. Putting QS-VALIDATE results *under*
the chart is the structural fix.

**Layouts are saved workspaces.** "Each layout is a separately saved workspace,
and the charts within them retain their own settings and can be customized
independently, but you can also choose to sync them." Named, saved, renamed,
shared, exported.

### 2.2 Design decisions with measured outcomes

- **Dark theme built from grays, not black.** A ramp "from darker to lighter
  grays" creates depth for cards and controls — depth comes from layering, not
  borders. (Our terminal already does this; it is the right instinct.)
- **Desaturated semantics.** Pure `#00ff00` / `#ff0000` cause eye strain;
  saturation cut **18%** produced **23% longer viewing time**, with red/green
  meaning intact.
- **Two typefaces, by job.** **IBM Plex Mono** for all numbers — chosen for
  digit differentiation so `$1,234.56` cannot be misread as `$12,34.56`.
  **Inter Variable** (300–700) for UI text; the variable font saved 180KB.
- **Performance is a UX feature.** Load 4.2s → 1.8s via lazy-loaded indicators
  and progressive rendering. Usability scores ≥85 correlated with faster
  interaction — and with *decision-making confidence*. Speed is not vanity here;
  it changes whether the user trusts what they are looking at.
- **84% struggled to manage multiple charts**; the layout fix cut chart setup
  time **26%**.

### 2.3 What TradingView does NOT give us

Transparency of the *system itself*. TradingView shows the market; it never
shows you its own pipeline health, data freshness, or why it believes anything.
Requirement (2) and (3) have no TradingView analogue — that is an
**observability** problem, and the patterns come from ops dashboards, not
charting platforms. So v5 is a hybrid: TradingView's information architecture,
an ops console's honesty.

---

## 3. The 6–7 ideas (requested in note 5)

Each one is grounded in something that actually went wrong in this project, not
invented.

**1. "Why is this number here?" — provenance on click.**
Click any figure → the ledger entry behind it: data file + SHA-256, window,
universe, accounting, configs tried, gates passed. `+1004%` sat on the front
page for months because nothing could be clicked to ask this.

**2. Pipeline heartbeat strip.**
What ran, when, and did it pass — bhavcopy ingest, scanner, regime, news,
CI. Each with age and status. The Aug-3 CI run failed and nobody noticed; the
downloader failed 849 of 1,566 days while the progress line showed only file
count. *This is literally "background ma jetlu chalu hoi e badhu khabar padvu."*

**3. Staleness that degrades visibly.**
Every number carries its age, and past its refresh interval it dims → ambers →
strikes through. FinBERT sentiment is **13 days old right now** and the UI shows
it with the same confidence as a live price.

**4. Decision journal + point-in-time replay.**
Note (4) i–iii, plus: replay any past day *exactly as it looked then*. Answers
"would I have made the same call with only what was visible?" — the only honest
way to grade a past decision.

**5. Disagreement scoreboard — Human vs Auto vs Tips.**
Three opinion sources, hit rate accumulated over time, per source. Makes his
Pool A "Human / Auto" fork a measurement instead of a fork, and gives tips a
score instead of authority.

**6. Kill-switch audit trail.**
Every halt/resume: who, when, why, and what it actually blocked. FORCE STOP
works but currently leaves no visible history — a safety control with no record
is hard to trust.

**7. Counterfactual bar on every closed trade.**
What a different SL / TP / size would have returned on the same data. This is
what eventually makes the deferred veto-vs-adjust question answerable.

**8. Data-quality panel (bonus).**
The 9 audit checks, live on the page. A corrupt panel sat under a "CERTIFIED"
strategy for months. If D6 (returns vs independent source) or D7 (survivorship)
ever regress, it should be visible without anyone going looking.

---

## 4. Sequencing — agreed

Do this **after** the urgent priorities, for a reason beyond bandwidth: the
journal's shape is not yet known. Building the UI first would mean designing
panels around a data model that does not exist, then rebuilding them. The ledger
is already the backbone of the arena; the journal extends it. Let that settle,
then draw the surfaces over it.

Urgent items that come first:
1. `.env` committed to git — the oldest open P0
2. Pool B never checked for the corporate-action defect that voided Pool A's
   numbers
3. 10 of 13 arena strategies still `UNCERTIFIED`
4. HMM must clear QS-VALIDATE — Pool A's unfreeze is gated on its call, and its
   own number did not survive the audit

---

## Sources

- [How TradingView UI Increased Trader Efficiency 26% — Ron Design Lab](https://rondesignlab.com/cases/tradingview-platform-for-traders)
- [Getting started with Supercharts — TradingView](https://www.tradingview.com/support/solutions/43000746464-getting-started-with-supercharts/)
- [TradingView layouts: a quick guide](https://www.tradingview.com/support/solutions/43000746975-tradingview-layouts-a-quick-guide/)
- [Toolbars — Advanced Charts Documentation](https://www.tradingview.com/charting-library-docs/latest/ui_elements/Toolbars/)
- [Trading App Design: UI, UX & System Architecture (2026) — Lollypop](https://lollypop.design/blog/2026/june/trading-app-design/)
