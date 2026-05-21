# Strategy Health Monitor and Router Governance Design

This document is design-only. It does not enable live trading, place orders, call broker or execution code, mutate production JSON state, modify Pool A or Pool B execution, or change `approved_universe.json`.

## 1. Purpose

The Strategy Health Monitor exists to stop stale, degraded, or insufficiently validated engines from staying active forever just because they worked once.

Its job is governance, not alpha generation.

The monitor answers a simple question for every engine:

- Should this engine receive normal allocation right now?
- Should its allocation be capped?
- Should it remain shadow-only?
- Should it be disabled until data, validation, or behavior improves?

Without this layer, the router can quietly over-allocate to:

- stale strategies with decaying edge
- strategies with recent drawdown behavior outside expected range
- research sleeves that are not yet production-certified
- engines with broken or stale data inputs

The monitor is therefore the control system that sits above strategy sleeves and below research dossiers.

## 2. Engines Tracked

Initial engines to track:

- `OLD_POOL_A_CHAMPION`
- `C466_CHALLENGER`
- `POOL_B_RECOVERY`
- `LOW_VOL_SECTOR_ROTATION`
- `DEFENSIVE_SLEEVE`
- `FUTURE_SHORT_TERM_ALPHA`
- `FUTURE_VALUATION_CONTEXT`

Notes:

- `OLD_POOL_A_CHAMPION` is the current proven Pool A Champion.
- `C466_CHALLENGER` remains a challenger or satellite until it beats the champion on the same battlefield.
- `POOL_B_RECOVERY` remains research-grade until production-faithful replay is certified.
- `LOW_VOL_SECTOR_ROTATION` now has a reconstructed daily MTM curve and rebalance-frequency audit, so it can be treated as `WATCH`, not `ACTIVE`.
- `DEFENSIVE_SLEEVE` is not an alpha engine in the usual sense, but it must still be health-monitored because defensive sleeves can dominate results and hide weak offensive sleeves.

## 3. Health States

The monitor should assign exactly one primary health state per engine:

- `ACTIVE`
  Normal allocation allowed.
- `REDUCED`
  Allocation allowed, but capped below normal due to weakening evidence or unstable recent behavior.
- `WATCH`
  Keep the engine visible and measured, but use only shadow mode or very small allocation if the system ever reaches controlled paper deployment.
- `DISABLED`
  No router allocation allowed until the failure cause is resolved.
- `RESEARCH_ONLY`
  Reports only. No execution allocation because validation is incomplete, data quality is insufficient, or production-certification is missing.

These states are governance states, not opinions. They should be driven by evidence and auditable rules.

## 4. Metrics Per Engine

The monitor should evaluate each engine using a standard metric surface where applicable:

- trailing `1M`, `3M`, `6M`, and `12M` return
- trailing max drawdown
- win rate for trade-based engines
- profit factor for trade-based engines
- turnover
- friction drag
- benchmark-relative excess return
- regime-specific performance
- underperformance streak
- data quality and freshness status

Interpretation notes:

- Trade-based engines such as `OLD_POOL_A_CHAMPION`, `C466_CHALLENGER`, and `POOL_B_RECOVERY` should be evaluated using both trade metrics and equity metrics.
- Allocation sleeves such as `DEFENSIVE_SLEEVE` should be evaluated mainly by drawdown containment, crisis behavior, and benchmark-relative role fit, not by trade win rate.
- Research models such as `LOW_VOL_SECTOR_ROTATION` should include data-frequency and point-in-time warnings, because reconstructed daily MTM curves are still not equal to daily production-faithful, point-in-time curves.

## 5. Promotion and Demotion Rules

Illustrative governance rules:

### `ACTIVE`

Use when:

- recent performance is positive or acceptably neutral
- drawdown remains within expected historical range
- benchmark-relative behavior is acceptable for the engine's role
- no stale-data or broken-input warning exists
- validation status is strong enough for allocation

### `REDUCED`

Use when:

- the engine underperforms its relevant benchmark recently
- drawdown is elevated but not beyond fail-safe limits
- regime-specific behavior is weaker than expected
- the edge may still be intact, but exposure should be capped until evidence improves

### `WATCH`

Use when:

- sample size is low
- a new engine has promising but unstable evidence
- recent behavior is noisy or contradictory
- the engine should remain in shadow mode or tiny paper allocation only

### `DISABLED`

Use when:

- drawdown breaches a hard threshold
- stale or broken data invalidates decisions
- the engine fails repeatedly in the environment it is supposed to handle
- replay or live-paper behavior diverges from expected design

### `RESEARCH_ONLY`

Use when:

- the engine is not production-validated
- historical replay quality is incomplete
- point-in-time safety is not established
- the engine is a context or annotation model, not a tradable sleeve

## 6. Router Relationship

The router must never treat all engines as equally eligible.

Router allocation should be filtered through health state:

- `ACTIVE`: normal allocation permitted
- `REDUCED`: capped allocation only
- `WATCH`: shadow or very small paper allocation only
- `DISABLED`: zero allocation
- `RESEARCH_ONLY`: reports only, zero allocation

This means the router becomes a two-stage system:

1. Regime and sleeve selection
2. Health-governed allocation permission

That distinction matters. A regime may say an engine is relevant, but the health monitor may still block or cap it.

Example:

- A bear or correction regime may call for `POOL_B_RECOVERY`
- But if `POOL_B_RECOVERY` is stale, uncertified, or in a repeated failure streak, the router should allocate either zero or capped exposure

Another example:

- A strong bull regime may favor `OLD_POOL_A_CHAMPION`
- But if recent drawdown or data quality is abnormal, the monitor can move it from `ACTIVE` to `REDUCED`

## 7. Initial Recommended Statuses

Recommended starting statuses for the current project state:

- `OLD_POOL_A_CHAMPION`: `ACTIVE`
  Notes: current champion, exact replay validated, proven core Pool A sleeve

- `C466_CHALLENGER`: `RESEARCH_ONLY`
  Notes: challenger evidence exists, but it has not beaten the old champion on the same standard

- `POOL_B_RECOVERY`: `RESEARCH_ONLY`
  Notes: promising and useful, but production-faithful replay still needs certification before router governance should treat it as normal live-paper eligible

- `LOW_VOL_SECTOR_ROTATION`: `WATCH`
  Notes: daily MTM is reconstructed and reconciles with the monthly baseline, monthly remains the default rebalance frequency, plain weekly overtraded badly, and the engine is not `ACTIVE` because point-in-time sector constituents, survivorship/current-universe bias, and corporate-action guard coverage remain incomplete

- `DEFENSIVE_SLEEVE`: `ACTIVE`
  Notes: active defensive allocation sleeve, benchmarked and already meaningful in replay behavior

- `FUTURE_SHORT_TERM_ALPHA`: `RESEARCH_ONLY`
  Notes: placeholder only until built and validated

- `FUTURE_VALUATION_CONTEXT`: `RESEARCH_ONLY`
  Notes: valuation should stay context-only until point-in-time safety is proven

- `STRATEGY_HEALTH_MONITOR`: `DESIGN_ONLY`
  Notes: governance framework exists conceptually but is not implemented yet

## 8. What Not To Do

Guardrails for future implementation:

- Do not use one bad month to disable a strategy.
- Do not let the defensive sleeve hide weak alpha engines.
- Do not promote challengers without same-period evidence.
- Do not use current fundamentals or DCF outputs as point-in-time alpha.
- Do not let a strong benchmark year alone justify promotion.
- Do not let a weak benchmark year alone hide absolute strategy failure.
- Do not treat reconstructed daily MTM research curves as equal to daily production-faithful sleeves.

## 9. Governance Philosophy

The monitor should behave like a risk committee, not a hype engine.

That means:

- promotion should be slow and evidence-heavy
- demotion should be reversible but not casual
- drawdown and data quality matter as much as raw return
- the monitor should preserve the champion unless a challenger clearly earns replacement

This is especially important because the current project now has multiple legitimate sleeves:

- Old Pool A Champion for proven bull-momentum edge
- Pool B for correction and bear participation
- Low-vol sector research for choppy leadership rotation
- Defensive sleeve for crisis and low-confidence environments

The more sleeves we have, the more important governance becomes.

## 10. Suggested Monitor Outputs

Future implementation should produce:

- `reports/strategy_health/strategy_health_snapshot.csv`
- `reports/strategy_health/strategy_health_history.csv`
- `reports/strategy_health/strategy_health_report.md`

Recommended fields per engine:

- `engine_name`
- `health_state`
- `validation_tier`
- `trailing_1m_return`
- `trailing_3m_return`
- `trailing_6m_return`
- `trailing_12m_return`
- `trailing_max_drawdown`
- `win_rate`
- `profit_factor`
- `turnover`
- `friction_drag`
- `benchmark_excess_return`
- `regime_performance_label`
- `underperformance_streak`
- `data_freshness_status`
- `data_quality_status`
- `recommended_allocation_cap`
- `notes`

## 11. Next Implementation Task

Create:

- `research/strategy_health_monitor.py`

This future script should read existing strategy reports and generate:

- `reports/strategy_health/strategy_health_snapshot.csv`
- `reports/strategy_health/strategy_health_history.csv`
- `reports/strategy_health/strategy_health_report.md`

The first implementation should remain research-only and should not:

- place orders
- call broker or execution code
- mutate production JSON state
- directly alter router allocations in production

## 12. Immediate Design Consequence

The current v0.4 router should still be treated as draft.

Why:

- the sweep shows multiple viable allocation shapes
- the old champion is proven, but other sleeves are still at mixed validation levels
- the project now needs governance logic, not just more strategy logic

That makes the Strategy Health Monitor the correct next design layer before any production router promotion.
