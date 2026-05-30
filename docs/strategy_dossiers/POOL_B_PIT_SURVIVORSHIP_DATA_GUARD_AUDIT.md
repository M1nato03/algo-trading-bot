# Pool B PIT Survivorship and Data-Guard Audit

## Purpose
This dossier defines the Pool B Recovery data-integrity audit used to separate WATCH-grade research evidence from production-grade readiness.

Pool B remains a WATCH strategy. This audit does not promote Pool B, does not alter live execution, and does not modify `approved_universe.json`, `paper_trades.json`, or `master_regime.json`.

## Scope
The audit covers:

- Pool B production-faithful replay inputs and outputs.
- Pool B recovery certification and variant/cap audit outputs.
- Current universe dependency evidence.
- Local OHLCV price-chain checks for traded Pool B symbols.
- Freshness/static classification for Pool B certification artifacts.

It intentionally excludes V0.8 Simple Core promotion, Pool A live execution, broker routing, and live Pool B execution changes.

## Key Questions
1. Does Pool B replay use a point-in-time universe or the current approved universe?
2. Are traded symbols survivorship-clean, or are they all current survivors?
3. Do traded symbols show split-like jumps, near-zero prices, missing closes, duplicate dates, or suspicious trade returns?
4. Is the Pool B freshness warning a true live-like stale issue or acceptable static historical replay evidence?
5. Should Pool B remain WATCH, downgrade, or be blocked from promotion?

## Expected Interpretation
If the replay is current-universe-derived, PIT universe and survivorship risk are not cleared. Local OHLCV price checks can reduce corporate-action risk to a warning, but they do not prove dividend/corporate-action handling to production standard.

Freshness should be split:

- Historical replay reports may be static research evidence.
- Production trade/position chains should be rebuilt if Pool B is used for live-like WATCH monitoring.

## Allowed Statuses
The audit can recommend:

- `WATCH_CONTINUE`
- `WATCH_WITH_DATA_GUARD_WARNINGS`
- `RESEARCH_ONLY_DOWNGRADE`
- `BLOCKED_FOR_PROMOTION`

It must not recommend ACTIVE without a separate promotion review.

## Safety
This is research/data-integrity reporting only. It must not call broker or execution modules, place orders, run `paper_trader.py`, edit runtime JSON state, modify Pool B live execution logic, or change `approved_universe.json`.
