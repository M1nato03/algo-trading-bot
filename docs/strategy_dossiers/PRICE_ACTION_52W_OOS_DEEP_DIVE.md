# Price Action 52W OOS Deep Dive

## Verdict

The Arena #1 Price Action 52W candidate remains frozen and research-only. The OOS
status remains `WATCH`; the deep dive does not select a new champion or alter any
entry, exit, fill, overlay, or sizing rule.

Final label: `PRICE_ACTION_52W_OOS_WATCH_EXPLAINED`.

## Main OOS weakness

The recent OOS weakness is primarily a signal-scarcity and trade-quality problem.
Trade counts fell from 14 and 30 in 2022/2023 to 6 in 2024, 6 in 2025, and only 1
in partial 2026. That makes yearly outcomes highly dependent on a few names.

## 2025

2025 produced 6 executed trades, a
33.3333% win rate, and
-0.4535% selected net return. One winner supplied
100.0000% of positive P&L. The selected
SMA200 sizing overlay reduced the year's return by
-0.3273 percentage points versus the delayed-close
base because the largest winner was half-sized. Fill scenario spread was
0.5394 points.

## Partial 2026

Partial 2026 has only 1 executed selected trade. Its
negative result is explainable, but not statistically informative. No true
post-freeze primary or Router C sample exists yet.

## Decision

`strategy_decay_flag=WATCH`, not `BLOCK`. Retain the shadow champion with OOS
WATCH and accumulate untouched evidence.

Recommended action: `RETAIN_SHADOW_CHAMPION_WATCH_AND_ACCUMULATE_UNTOUCHED_OOS`.

Exact next task: `BUILD_PRICE_ACTION_52W_PROSPECTIVE_OOS_MONITOR`.

## Permissions

Promotion, tiny paper, production, and live-router permissions remain false.

## Hard warning

This diagnostic does not authorize live trading, broker execution, tiny paper, production routing, or any strategy-rule change.
