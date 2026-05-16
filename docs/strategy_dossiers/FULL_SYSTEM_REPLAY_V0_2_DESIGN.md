# Full System Historical Replay v0.2 Design

## 1. Purpose

Full System Replay v0.1 was useful, but incomplete. It combined C466 Defensive Overlay, Low-Vol Sector Rotation, NIFTY, and Gold, but it did not include Pool B. Because Pool B is the system's bear/correction dip-buying engine, v0.1 was not a true full-system replay.

Full System Replay v0.2 must represent the actual multi-engine architecture without fabricating curves.

## 2. Corrected System Architecture

The full research architecture should eventually compare:

- NIFTY buy-and-hold
- Gold / GOLDBEES buy-and-hold
- Pool A / Config 466 only
- Pool B only
- C466 Defensive Overlay
- Low-Vol Sector Rotation
- True Full System v0.2

The true full system should route regimes like this:

| Environment | Primary Engine | Secondary Engine | Notes |
| --- | --- | --- | --- |
| Clean bull / constructive trend | Pool A / Config 466 breakout momentum | Low-vol sector rotation | Momentum should be allowed to press. |
| Bear / correction / sector dip | Pool B dip buyer | Defensive cash | Mean reversion becomes the natural complement. |
| Choppy weak bull / failed breakout | Defensive cash | Low-vol sector rotation | Reduce breakout exposure and prefer smoother leadership. |
| Unstable high volatility / crash | Cash / no new entries | Human review | Avoid pretending alpha survives chaos without proof. |

## 3. Pool A / Config 466 Active Conditions

Config 466 should be active primarily when:

- NIFTY is in a constructive trend.
- Market regime is not high-volatility false-breakout.
- Sector/stock breakout leadership is broad enough to support follow-through.
- Defensive cash state is not `NO_NEW_ENTRIES`.

Current replayability: **replayable historically now** through `reports/portfolio_simulation/portfolio_equity_curve.csv` and the defensive cash overlay.

## 4. Pool B Active Conditions

Pool B should be active primarily when:

- NIFTY or sector/index proxies are below SMA200 or in correction.
- Stocks are meaningfully below SMA200.
- T1/T2/T3 dip rules trigger around SMA200 discounts.
- RSI confirms deeper tranches where production rules require it.
- Portfolio slots/cash and emergency vault rules permit new/additional tranches.

Current replayability: **replayable only with assumptions**.

Available files:

- `pool_b_history.json`: live/paper runtime state from 2026 only.
- `pool_b_analytics.json`: live/paper runtime analytics from 2026 only.
- `dip_buyer_trades.json`: current live/paper state, not multi-year replay.
- `reports/pool_b_exit_experiments/pool_b_exit_historical_trades.csv`: historical research simulation trades with A/B/C exit variants.

The historical exit experiment is enough to build a planning curve, but not enough to certify true production Pool B PnL because it does not fully model production cash routing, emergency vault behavior, exact daily mark-to-market, or all current scanner ranking rules.

## 5. Defensive Cash Conditions

Defensive cash should reduce or block exposure when:

- NIFTY trend deteriorates.
- Choppy failed-breakout behavior rises.
- Volatility diagnostics indicate unstable or high-risk conditions.
- Defensive chop score triggers reduced exposure caps.

Current replayability: **replayable historically now** through `reports/defensive_cash/defensive_cash_state_history.csv`.

## 6. Low-Vol Sector Rotation Conditions

Low-vol sector rotation should be considered when:

- Full breakout momentum is weak or too choppy.
- Sector leadership exists but individual 52-week breakouts are failing.
- Volatility is cooling or not in the top volatility bucket.

Current replayability: **replayable historically now at monthly resolution** through `reports/sector_rotation/sector_rotation_equity_curve.csv`.

## 7. Agent / Guardrail Roles

| Component | Replayability | Notes |
| --- | --- | --- |
| Market Regime Critic | Replayable only with assumptions | Current diagnostics are daily research outputs, but full point-in-time historical agent decisions are not yet stored. |
| Defensive Cash classifier | Replayable historically now | `defensive_cash_state_history.csv` has dated state/exposure history. |
| Corporate Action Guard | Not replayable point-in-time yet | Current guard data cannot be treated as if it was known historically. |
| Data Quality Agent | Replayable only as current-day validation | Historical point-in-time data quality snapshots are not available for every replay date. |
| Fundamental Scorecard v2 | Not replayable point-in-time yet | Current fundamentals are not historical fundamentals. Must not be used as known-past data unless explicitly marked approximate. |
| Reverse DCF | Not replayable point-in-time yet | Current valuation context only. Do not backfill it into history as if it was known. |
| AI review agent | Not replayable yet | Reviews are current research annotations, not a dated historical decision stream. |
| Sentiment/news agent | Not replayable yet | No deep point-in-time historical news dataset exists; shadow mode only. |

## 8. What Can Be Honestly Backtested Now

| Engine | Status | Usable Curve |
| --- | --- | --- |
| NIFTY buy-and-hold | Replayable now | Daily true benchmark |
| Gold / GOLDBEES buy-and-hold | Replayable now | Daily true benchmark |
| C466 Defensive Overlay | Replayable now | Daily/event curve |
| Low-Vol Sector Rotation | Replayable now | Monthly true curve |
| Pool B historical approximation | Replayable with assumptions | `reports/pool_b_replay/pool_b_equity_curve.csv` after running replay script |
| True Full System v0.2 | Blocked for certification | Needs Pool B production-faithful historical curve and regime router |

## 9. What Is Blocked

Full System v0.2 should remain blocked as a certified replay until:

1. Pool B has a production-faithful historical replay.
2. A regime router assigns dates to Pool A, Pool B, sector rotation, or cash without lookahead.
3. Fundamental/valuation/guardrail features are either excluded or made point-in-time.
4. The final combined curve is built only from real daily/monthly curves, not aggregate metrics.

## 10. Implementation Path

Step 1: Build a Pool B historical replay curve from existing exit-experiment trades.

- Script: `research/pool_b_historical_replay.py`
- Outputs:
  - `reports/pool_b_replay/pool_b_equity_curve.csv`
  - `reports/pool_b_replay/pool_b_yearly_returns.csv`
  - `reports/pool_b_replay/pool_b_replay_report.md`
- Trust label: replayable only with assumptions.

Step 2: Build a production-faithful Pool B simulator.

- Reuse current Pool B entry ranking and tranche logic.
- Use historical OHLCV.
- Model max positions, cash, vault, min trade value, no duplicate tickers, T1/T2/T3 rules, exits, and daily mark-to-market.
- Output a daily/event equity curve.

Step 3: Build a regime router.

- Clean bull -> C466 / Pool A.
- Bear/correction/dip -> Pool B.
- Choppy weak bull -> defensive cash / low-vol sector.
- High-vol crash -> no new entries.

Step 4: Only then produce Full System Replay v0.2 as a valid architecture-level curve.

## 11. Current Verdict

- v0.1 was incomplete: **yes**.
- Pool B live state exists: **yes, but only recent 2026 paper runtime**.
- Pool B historical research data exists: **yes**.
- Pool B can be curved now: **yes, but only assumption-based**.
- True Full System v0.2 is possible now as a design and approximate research replay, but **blocked for certification** until a production-faithful Pool B historical simulator exists.

## 12. Research-Only Disclaimer

This design is research/backtest reporting only. It does not enable live trading, place orders, call broker routing, mutate production JSON state, modify Pool A/Pool B execution, or modify `approved_universe.json`.
