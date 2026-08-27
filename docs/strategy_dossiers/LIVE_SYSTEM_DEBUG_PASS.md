# Live system debug pass — 2026-08-15

Called after a day in which every look produced another defect. The research and
backtest layer had already been corrected — the arena's universe fix took
*"PA52 leads at 344%"* to **nothing beats buying the universe equally weighted**.
This pass audited the **live** path: the daily bot that has actually been running
(last automated state commit 2026-08-13, ~2 per trading day).

I expected the live path to be cleaner — it is narrower, it has blocking stages,
and it has been exercised daily for months. **It was not.** Every finding below
was verified directly before anything was changed.

---

## The pattern behind almost all of it

**When the system could not measure something, it treated that as "fine".**

| unmeasurable thing | what the code did |
|---|---|
| price fetch failed | marked the position at its own entry price |
| no `current_equity` recorded | reported capital accounting as VERIFIED |
| state file 15 days stale | replaced the portfolio with a fresh ₹5,00,000 book |
| control file absent in CI | kill switch failed **open** |
| is this bar new or one I already counted? | counted it again |
| how old is this cached CSV? | used it |

Silence read as consent, every time. That is the single defect class this pass
closes.

---

## The test suite existed and had never run

15 test files, all compiling, pytest 9.0.3 installed — and **no workflow ran any
of them** (`grep -rn "pytest" .github/workflows/` was empty). It was not even
collectable: pytest's default `--doctest-glob` is `test*.txt`, which swallowed
two stray UTF-16 output dumps and aborted the run. The repo had no pytest config
at all.

Once `pytest.ini` existed, the suite came back **115 tests, 341 assertions, all
green**. It was never rotten — it was unreachable.

**And that is the uncomfortable part.** 115 passing tests coexisted with a no-op
critical gate, a schedule that traded on partial bars, and a kill switch that
could not fire. `test_vault_logic.py` carries 38 assertions about the vault.
**The tests were not absent; they were aimed at the wrong things.**

Two files were triaged as *not tests* and excluded with reasons rather than
deleted: `test_sentiment.py` (a manual API probe that calls out at module scope)
and `test_live_pipeline.py` (0 test functions; a print script that imports the
real broker module).

---

## P0 — fixed

**1. The critical pre-trade gate could not fail.** `detect_orphaned_trades` read
`state.get("trades", [])`; neither state file has a `trades` key — both use
`trade_history`. The loop never executed, every check inside was dead, and it
also dereferenced `state["portfolio"]`, which does not exist either.
`validate_capital_accounting` read `current_equity`, which Pool A does not carry,
so `total_capital` came out 0, was overwritten with the computed total, and was
compared against itself — unconditional PASS. This is stage 3, marked
`critical=True`, and the gate `pool_b_scanner._new_entries_allowed` depends on it.

Now reads the keys that exist, checks open positions structurally, and reports a
pool with no recorded equity as **UNVERIFIED, not verified**.

**2. Every decision was made on a partial bar.** Cron was `50 9` = 09:50 UTC =
**15:20 IST**; NSE closes 15:30. `pool_b_scanner` states in three places that it
must run at **16:05 after the close**. Moved to `35 10` = 16:05 IST.

**3. Nothing checked data freshness.** `get_stock_df` validated emptiness,
columns and bar count, never recency. Now skips any ticker whose newest bar is
more than 4 calendar days old — a Friday bar read on Tuesday still passes, a dead
feed does not.

**4. T2 sizing summed all-time history.** A name sold and re-bought carried its
closed cycle's spend forward, permanently killing its T2. Now bounded to the open
cycle.

**5. A 15-day gap wiped the portfolio.** `load_portfolio` returned
`_fresh_portfolio()` for the primary file *and* the backup, before the recovery
path, and `save_portfolio` then overwrote both — 8 positions and ₹5.44L becoming
a fresh ₹5,00,000, with the run reporting success. Now raises
`StalePortfolioError` when positions are held, resets only an empty book, and
offers `POOL_B_ACCEPT_STALE_STATE=1` as a deliberate override.

**6. Both kill switches were inert.**
- FORCE STOP writes `runtime_control.json`, which `.gitignore` matches, so it is
  absent from the Actions checkout and `trading_halted()` failed **open**. The
  workflow now reads the `TRADING_HALTED` repository variable — a stop that
  reaches a scheduled run — and the dashboard now states its own scope instead
  of implying protection it does not provide.
- `MAX_DRAWDOWN_PCT` is consumed as a **fraction** but named `_PCT`. Setting it
  to `15` — the obvious reading — meant a **1500%** limit. Found by arming it and
  testing: at −19.6% drawdown against a 15 limit it returned "no halt". Values
  above 1 are now read as percentages. Armed at **15%**.

**7. A missing price disabled the Pool A stop.** `get_current_price(sym) or
entry` made `loss = (entry−entry)/entry = 0` for every position on every data
outage, and fed a fabricated equity to the drawdown check. Now the position is
carried at cost, its stop is skipped explicitly, and the drawdown check does not
run on a partial mark — in either direction.

## P1 — fixed

**8. Pool A ranked momentum on a five-month-old cache.** All 458 CSVs in
`data_cache/` are stamped 2026-03-20 and `get_stock_data` returned any file with
>50 rows without ever checking its date — a 12-month momentum score ending five
months ago, filled at live prices. It would have fired at the next quarterly
rebalance, **2026-10-05**.

**9. Two counters counted runs, not bars.** `days_above_sma` and the regime
confirmation counter both advanced without recording which bar they had counted.
A manual re-dispatch or an NSE weekday holiday — where yfinance returns the same
previous session — double-counted. Both limits are **2**, so a single duplicate
was enough to exit a position a day early or confirm a regime flip on one real
bar plus one re-read of it. That flip switches Pool A between momentum and
gold/debt and turns Pool B on or off entirely.

---

## Two claims from the audit that were wrong, and one I made

**The vault is not leaking.** The audit reported a breach — T2 drawing on the
ring-fenced emergency vault. The arithmetic says otherwise: ₹24,175.80
(AMBUJACEM, `t3=True`) + ₹22,062.54 (VEDL, `t3=True`) + ₹3,761.66 remaining =
**₹50,000.00 exactly**. The money is deployed on two genuine T3 rescues, which is
what the vault is for. `_standard_cash_available` correctly excludes the reserve
and `_validate_buy` rejects T1/T2 rather than dipping in. The vault is 92.5%
*deployed*, not *drained by a bug* — a different thing, and the fix list changed
accordingly.

**"T2 is dead for 5 of 8 positions" is 2 of 8**, and it is correct arithmetic
rather than a defect: BPCL and BLUESTARCO genuinely spent ~₹55k of the ₹56,250
slot on T1 when `T1_FRAC` was different. Their T2 is unfundable because the slot
really is spent.

**And `_slot_t2_cash`'s docstring says "It NEVER touches the Emergency Vault",
which is false.** `test_vault_logic` asserts the opposite: T2 draws vault support
deliberately once the slot is exhausted, subject to `MIN_TRADE_VALUE`. The
docstring was stale, not the code. Without running the suite I would have
"fixed" the tested behaviour.

---

## The suite caught me twice

**Once on a bug I introduced.** The T2 fix used `date >= entry_date`; a record
with no date compared `"" >= "2026-08-01"` = False, was dropped, and handed T2 a
full empty slot. Two `test_vault_logic` tests went red immediately. It is the
same infer-from-a-date-string bug the audit had flagged elsewhere — committed by
me, in the act of fixing.

**Once on an unrealistic fixture.** After the regime counter fix, two tests
failed because `_mock_yf_download` anchors every frame at `pd.Timestamp.today()`,
so their "Day 1" and "Day 2" shared one bar date. The fixture gained an `end`
parameter and those two tests now advance the date, as consecutive trading days
do. They assert exactly what they always asserted — with bars that are actually
distinct. Strengthened, not weakened, and recorded as such rather than quietly
made green.

---

## State

- **144 tests pass** (115 existing + 29 new regression tests).
- pytest runs in CI via a `tests` job, `continue-on-error` until it earns trust —
  a red suite must never stop the daily bot from trading.
- All four blocking stages of the daily bot still pass.
- The state report now surfaces what it previously hid: the vault position, the
  stale-file divergence, and Pool A's unverified capital.

## P1/P2/P3 — also fixed

**Costs now come from one place.** Pool B charged 10bps a side, `paper_trader`
charged **nothing**, and the Pool A daily sheet charged 40bps on entry notional —
so the two pools' equity curves were never comparable with each other or with any
backtest, and Pool A's had never paid to trade. `live_costs.py` now derives the
rate from `broker_fee_config_assumptions.csv`, which no live module had ever
read: **22.82 bps buy / 21.32 sell, 44.14 round trip**, matching the arena's
model exactly. All six of `paper_trader`'s cash movements are charged.

`test_pool_a_risk_pass.test_stop_loss_triggers` asserted `cash == 1000 + 75*10` —
the gross proceeds, encoding the zero-cost defect. It now asserts the exact net
figure and that P&L includes the fee, which makes it a guard that costs *are*
charged rather than a loosened tolerance.

**Dashboard.** The NIFTY change was `last / first` over a two-day one-minute
window, so a two-session move was labelled as today's and then compounded one
point per day into the benchmark curve. On a worked example that is **+12.00%
against a true +1.82%**. Now measured against the previous session's close. And
`dashboard_server.py:444` read `exit_signals`, a key nothing writes — the scanner
writes `exit_orders_for_tomorrow`. The live sheet has **2 pending exits** that
had never appeared on the terminal.

**Research layer.** G8 now keys off `exit_reason == "Force_Close"` instead of
inferring "still open" from the exit date; `pa52_engine` force-closes at each
*symbol's* last bar, so a name that stopped trading early was counted as
realized. Latent while the panel truncated everything at 2025-12-31 — live since
the universe fix restored 46 delisted names. The cost convention in `head()` and
`daily_equity` charged the full `cost_bps` per leg where `cash_constrained`
charges half, so G2/G4/G5 scored a 100bps round trip against a headline computed
at 50. And PA52 now declares **2 configs**, not 1: it carries the VOL_TOP25_SKIP
overlay that Supertrend and MACD do not, which is a selected choice and belongs
in the deflated-Sharpe penalty.

None of these moved a verdict — the board is still 116.6 / 77.1 / 64.2 at 3/9,
5/9, 5/9, with the benchmark at 226.2%. They closed latent holes and made the
numbers mean what they say.

## Round two — the remaining findings, and an end-to-end run

**Failures now look like failures.** Five more places where something going wrong
produced a normal-looking result:

- **`_has_sell_after`** inferred "this position was closed" from a date STRING,
  so a SELL with a missing or malformed date read as *never sold* and triggered a
  wholesale rollback of cash, positions and trade_history to the backup — and it
  skipped `PARTIAL_SELL` entirely. **Third instance of the same
  infer-from-a-date bug in this codebase**, after G8 in `qs_validate` and a first
  cut of `_slot_t2_cash`. An unreadable date now counts the sell: a rollback on a
  formatting problem is not a trade worth making.
- **`validate_pool_b_sync_state` hardcoded `is_valid: True`.** Blocking would
  have been wrong — it compares derived display files against the source of
  truth, and a stale dashboard file is not a trading hazard. It now gates on the
  source's own integrity (`total_shares` vs t1+t2+t3) while display drift warns,
  and the returned dict says which is which.
- **`PARTIAL_SELL` was dropped from both realised summaries.** Dormant today;
  a live accounting hole the moment `hybrid_partial` is enabled.
- **An empty Pool B universe** saved a fresh status file and returned, so the
  CRITICAL stage recorded PASS on a day nothing was scanned. Exits and marks are
  still saved; the run now raises.
- **`master_moc_pipeline` printed SUCCESSFULLY and exited 0** on zero scored
  tickers; `paper_trader` returned False on an aborted run and still exited 0.
  Both now signal failure. A degraded universe (NSE fetch fails → 79 names
  instead of 200) is now an incident block, not one `ℹ️` line.

**Dead weight.** `execution_router` imported `msvcrt` unconditionally, so it
could not load on Linux at all — `_ROUTER_OK` was False on every scheduled run
and `dummy_broker_logs.json` has been frozen since 2026-07-30. Now
Windows/POSIX portable, and it imports. `ml_accuracy_tracker.yml`'s schedule is
disabled: it ran every weekday and produced **zero commits in the entire
history**. `master_moc_pipeline` no longer overwrites an existing Pool A holding
or buys without decrementing cash. The byte-identical `dashboard_v2_BACKUP` copy
is gone.

**A correction to my own reasoning.** The pytest job carried
`continue-on-error: true`, justified as "a red suite must never stop the daily
bot". That was wrong: `tests` and `run-bot` have no `needs:` relationship and run
independently, so a failing test job could never have blocked the bot. The flag
only hid a red suite from the workflow status — the one thing it exists to show.
Removed.

**End-to-end.** The full `run_daily_paper_bot_ci.py` was run in dry-run mode:
**all four blocking stages PASS**, with the fixes visible in the output (data
warnings surfacing, the BLUESTARCO T2 correctly refused as below
`MIN_TRADE_VALUE`).

One thing to record: `POOL_B_DRY_RUN=1` does **not** suppress the price
re-sync-and-save. It correctly held back the trading state — positions 8→8,
trade_history 40→40, `last_scan` and `scan_count` untouched — but it re-marked
every position and rewrote `current_equity`. That is a write outside a scheduled
run, so the file was restored to its committed content. The flag's name promises
more than it delivers.

**154 tests pass** (115 existing + 39 written today).

## Still open

- **Whether VOL_TOP25_SKIP should apply to all three strategies or none.** It is
  now counted, but applying it changes what Supertrend and MACD *are*, so it is a
  decision rather than a fix.
- ~~CI cannot write the analytics files the dashboard reads~~ — **fixed by
  regenerating rather than storing.** CI stages only the three state files;
  everything else is gitignored and rejected at `trading_bot.yml:272`, so
  `pool_b_analytics.json` and `pool_b_history.json` held whatever the last LOCAL
  run produced — a 2026-08-01 position table beside 2026-08-13 cash. They are
  derived from `dip_buyer_trades.json`, which IS committed, and
  `pool_b_history.rebuild_from_scanner_data()` already existed to rebuild them,
  so `/api/state` now regenerates on each request instead of reading a stored
  copy. Committing derived files would have fixed the symptom and added daily
  noise commits. The drift was real: closed trades went **12 -> 14** on the first
  rebuild. Still open: `validate_pool_b_sync_state` detects this class of
  divergence and hardcodes `"is_valid": True`, so it warns and never blocks.
- **Dead weight catalogued, not removed**: `ml_accuracy_tracker.yml` produces
  nothing and burns a runner slot daily; `execution_router.py` cannot import on
  Linux (`msvcrt`); `master_moc_pipeline.py` can clobber Pool A state with no
  cash accounting; `dashboard_v2_BACKUP_2026-08-02.py` is a byte-identical copy.
- **Dead weight catalogued, not removed**: `ml_accuracy_tracker.yml` produces
  nothing and burns a runner slot daily; `execution_router.py` cannot import on
  Linux (`msvcrt`); `master_moc_pipeline.py` can clobber Pool A state with no
  cash accounting; `dashboard_v2_BACKUP_2026-08-02.py` is a byte-identical copy.
