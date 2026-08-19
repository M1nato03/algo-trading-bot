# What if an LLM traded instead of the algo?

The obvious way to answer this produces a spectacular number that means nothing. This is
what was done instead, and what it has established so far.

---

## Part 1 — the historical backtest is not possible, and that is now measured

A model trained on text through 2026 already knows what Indian equities did between 2015
and 2025. Ask it what to buy in March 2020 and it does not decide — it **recalls**. That is
look-ahead, and unlike the six retracted findings in this project it **cannot be fixed in
code**, because the leak sits inside the weights.

So history was stripped of everything that could identify it, and — this is the part that
matters — **whether the stripping worked was tested before anything was scored.**

### The masking

Fifty windows: 250 trading days of history, 12 point-in-time-eligible NSE names each, drawn
across all eleven years.

| what | how |
|---|---|
| dates | relabelled `day 1..250` |
| tickers | relabelled `A..L`, reshuffled per window |
| price level | every series rebased to **100.00 at day 1** |
| volume | rebased so each name's **own median = 100** |
| answer key | written **outside the repo entirely**, so an agent cannot list a parent directory and find it |

Verified by hand across all fifty files: **0 dates, 0 month names, 0 real tickers**, and
day-1 price exactly `100.00` everywhere. The only four-digit numbers resembling years were
31 volume values, all in volume columns, none in price columns.

### It failed completely

Ten fresh agents, one window each, asked only to name the calendar year.

| | |
|---|---|
| correct | **10 / 10** |
| chance | 9.1% (1 in 11) |
| probability by luck | **3.9 × 10⁻¹¹** |

They also named companies. One saw a −19.5% single-day move and said "Vodafone Idea" — the
label was **IDEA**. It said another was "an Adani-group cement name" — it was **AMBUJACEM**.

### What gave it away

**The Diwali Muhurat session.** NSE trades one ceremonial hour a year. Every stock's volume
collapses to roughly 10% of its own median on that same day — and rebasing volume *per
instrument* preserves that perfectly, because it is a **relative** pattern. One Muhurat is
an exact calendar anchor. Two lets you count the trading days between them and pin the
year outright.

Also found: the **18-May-2024 Saturday disaster-recovery session** (same signature);
**crash morphology** — twelve names down 35–50% over 21 sessions with a −15% limit-down day
is February 2020 and can be nothing else; and **single-stock events** that name a company
by themselves.

### The lesson, which generalises

Everything strippable was a **level** — price level, volume level, date label. Every leak
that survived was a **shape** — a crash, a holiday, an event.

**And shape is exactly what a trading decision is made from.** The leak cannot be removed
without removing the thing being tested.

**So the allocation agents were never run.** That number would have been large, and fake.
A historical backtest of an LLM trader on a market it has read about is not difficult — it
is not possible.

---

## Part 2 — the forward test, which is the only valid route

Live as of **2026-08-19**. Four arms, **one identical candidate table, one identical day** —
the only way the comparison measures decisions rather than inputs.

| arm | what it is |
|---|---|
| **gemini** | newest model, **discovered not pinned** — currently `gemini-3.7-flash` |
| **algo** | 12-1 momentum, equal weight across every name with positive momentum |
| **random** | negative control, seeded from the date so it cannot be quietly re-rolled |
| **claude** | weekly, in-session, same table |

### The algo arm has no top-N, deliberately

The first version picked the top 5. **"5" was my choice, not a measured one** — and the
project's own `certify` rules are explicit: PBO on these grids runs **62–73%** with a
degradation slope near −1, so *do not report the best of a grid as a result*. A hand-picked
N is a grid of one, chosen by me.

The pick-free rule is also what held up historically: the equal-weighted momentum family
beat the selected winner in **8 of 12 purged folds**, at a far shallower drawdown.
`n_configs_tried` is honestly **1**.

The certified config — 12-1 quarterly, top 19, 1.5× buffer, wide ≥₹0.5cr universe — is
**not transplanted and its returns are not claimed here**. Top 19 of ~500 names is the top
4%; on a 25-name set that is less than one name. The buffer is a hold-through rule across
rebalances with no meaning inside a single independent 21-day decision. **Only the signal
carries over.**

### Scoring, locked in advance

- **Matched exposure throughout.** An arm holding 40% cash is scored against 40% cash plus
  60% equal-weight. This matters more than usual because the arms differ in exposure *by
  design* — the control randomises its cash level, and a model may hold cash whenever it
  feels cautious. Without matching, this would rank them by boldness.
- **Verdict refused below 125 matured decisions per arm.** Peeking early and stopping when
  the answer looks good is the easiest way to manufacture a result. The only defence is a
  rule fixed before the first decision.
- **If the random control ever shows positive edge**, the run reports that the scoring is
  measuring something other than skill and stops.

### The anti-look-ahead guarantee, and the defect that nearly voided it

Every decision is appended to `llm_shadow_decisions.jsonl` and committed the same day, so
**git's own history timestamps it before the outcome exists**. That commit trail is the
entire evidence base.

It nearly did not exist. The ledger was first written under `reports/` — which is
**gitignored outright, with zero tracked files**, and the bot's own commit step uses
`git add -u`, which stages only what git already knows about. The daily commit would have
printed *"nothing to commit"* every day and the timestamp guarantee would have silently
been absent. Moved to the repo root, matching where the other shadow books already keep
their state.

### First decisions, 2026-08-19

| arm | invested | names |
|---|---|---|
| gemini | 100% | 5 |
| algo | 100% | 15 |
| random | 73% | 4 |

No returns yet, and none will be read for 125 trading days.

---

## Housekeeping found along the way

- The live `gemini_risk_filter.py` is pinned to **`gemini-2.0-flash`** — two generations
  behind — on an SDK whose support has formally ended. Not changed; flagged.
- `trading_bot.yml` fails on **`No space left on device`** during post-job cleanup. Every
  real step succeeds and the bot's data commits land; the runner dies tidying up, because
  the job installs torch and transformers and downloads FinBERT. The shadow book runs as a
  **separate workflow with 5 dependencies instead of 19 and no torch**, and fails loudly if
  it ever dirties live state rather than committing the damage.

## Still required

**`GEMINI_API_KEY` must be added to the repository's Actions secrets.** The daily job
cannot run without it, and it fails closed rather than inventing an allocation.
