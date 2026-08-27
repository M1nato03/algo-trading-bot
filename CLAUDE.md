# Quant Sniper — standing instructions

NSE dual-pool paper/shadow trading system. **Nothing here trades live.**

Talk in Gujarati-English (whatsapp style) — that is how this project is run.

---

## Skills

`/panel-rebuild` · `/certify` · `/dashboard-check` — use them instead of
reconstructing the pipelines from scratch each session.

## Tasks — one board, generated

`TASKS.md` is **output, not input**. Edit `E:/Python/quant_panel/tasks.jsonl`
then run `python E:/Python/quant_panel/build_tasks_md.py`.

```
consolidate_tasks.py  ->  raw_task_rows.jsonl   (327 rows, 13 sources)
dedupe_tasks.py       ->  task_clusters.json    (concept clustering)
verify_tasks.py       ->  tasks.jsonl           (state checked against CODE)
build_tasks_md.py     ->  TASKS.md              (next-15 + full inventory)
```

Work was tracked in ten unreconciled places that **contradicted each other**.
The max-drawdown killswitch was `missing` in `feature_registry.json`,
implemented in `ROADMAP.md`, and `ABSENT` in `PROJECT_STATE.md` — all three
wrong. `P0-04` was `NOT_STARTED` in the master ledger while the script and its
August output both existed. So **never copy a claimed status**: probe the code,
record a file:line, and let `verify_tasks.py` fail on a `DONE` with no evidence.

`FEATURE_ROADMAP.md`, `P0_P1_REMAINING_ROADMAP_AUDIT.md` and
`quant_sniper_master_backlog.md` are superseded and bannered — read them for
history, never for state.

---

## Where things live

| | |
|---|---|
| Repo | `E:/Python/python_youtube/project` |
| **Panel + pipeline** | `E:/Python/quant_panel` — outside the repo, outside temp |
| Result ledger | `reports/run_ledger.jsonl` |
| Dashboard | `dashboard_ui/` · backend `dashboard_server.py` · port 8600 |

**Never write derived data to a temp or scratchpad directory.** A 400MB audited
panel and every validation script were lost that way; rebuilding cost hours.

---

## Rules that came from real failures

**No number reaches the dashboard without a ledger entry.** `run_ledger.py`
stores the SHA-256 of the data file behind every result, so a rebuilt panel marks
old entries `STALE` instead of letting them drift. `+1004%` sat on the front page
for months because nothing recorded where it came from.

**Absence of evidence is not evidence of absence.** This failed four separate
times in one day:

- NSE's `PREV_CLOSE` is **not** split-adjusted, so the factor computed to 1.0 and
  231 splits entered the panel as real −50/−90% days
- a throttled Yahoo API returned empty and the code read it as "no corporate
  actions"
- 849 of 1,566 downloads failed behind a progress line that showed only file count
- `dtype == object` is **False** for pandas' `str` dtype, so a strip never ran,
  every date became `NaT`, and the build wrote an empty panel and **exited 0**

Guards must fail loudly. A pipeline that "succeeds" with nothing in it is worse
than one that crashes.

**Read strategy rules from the adapter SOURCE, never its docstring.** Four PA52
rules are wrong in the prose and right in the code; the docstring produced a
491-trade replica against the real 144.

**Corporate actions: `r(t) = nse_close / yf_close`, never a threshold.** Flat
between actions, steps at each one. Bulk `yf.download` — `Ticker().splits`
returned 0/1047 over three hours of throttling.

**Report failure rates, not progress counts.** "44%, on track" was reported while
more than half of all requests were failing.

**Verify in a browser, don't reason about the UI.** Every dashboard bug was found
by looking at a screenshot.

**Never rebase after `git rm --cached`.** The rebase checks out a base commit
where the file is still tracked, re-materialising it, then replays your deletion
commit — which now removes it from the *working tree* too. `git rm --cached .env`
correctly left the local file in place; the `git pull --rebase` that followed
deleted it. Use `git pull --no-rebase`, or copy the file aside first.

---

## Current state

- **Nothing is certified.** PA52 4/9 gates, MACD E1/X2 7/9, Supertrend 6/9.
  Benchmark: equal-weight PIT **229.9%** (27.5% CAGR), 2021-02→2025-12.
- 10 of 13 arena strategies remain `UNCERTIFIED · NO PROVENANCE`.
- Pool A frozen in GOLDBEES/EBBETF0430 since 2026-04-23, ₹543 cash,
  `trade_allowed=False`. Regime BEAR ~56 trading days.
- Pool B active, 8/8 slots.
- Panel audit 9/9 PASS · 3.24M rows · 3,820 symbols · 79/81 delisted names present.

## Decided — do not re-litigate

- **The Telegram session is not being revoked.** It feeds news ingestion.
- **`.env` is untracked (2026-08-14) and that is where it stops.** Key rotation
  and history purge were considered and **declined** — the repo is private with
  0 forks, and rotating the Telegram bot token would mean re-doing the Actions
  secrets for no gain. The 8 keys do remain in git history, so this decision is
  worth revisiting **only if the repo is ever made public or shared**.
- Dashboard v5 (TradingView-style rebuild) comes **after** the urgent priorities.

## Working agreement

- Plan mode before multi-hour work — say where output will be written.
- One session per workstream. Five in one thread is what caused the mess.
- Keep `TASKS.md` current so the user never has to ask what is pending.
