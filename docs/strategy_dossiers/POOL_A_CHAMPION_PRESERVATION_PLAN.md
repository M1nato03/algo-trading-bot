# Pool A Champion Preservation Plan

## Purpose

This document defines how the old Quant Sniper v8 walk-forward engine should be preserved or migrated into the new multi-model architecture without destroying its edge.

## 2026-06-03 Governance Update

The old walk-forward engine is no longer described as a clean production-ready champion. After the survivorship/PIT stress audit, its label is:

`PROVISIONAL_BENCHMARK_WITH_SURVIVORSHIP_WARNINGS`

Raw Old Pool A remains useful as a historical reference and challenger benchmark, but central data-integrity status remains `FAIL / RESEARCH_ONLY_NOT_PROMOTABLE` because PIT evidence is partial, survivorship is a WATCH blocker, and symbol-change/delisted evidence is still blocking.

Future reports must compare new strategies against NIFTY, raw Old Pool A, Old Pool A with a 20-25% survivorship haircut, and Old Pool A top-winner-removal stress interpretation.

The key rule is simple:

**POOL_A_CHAMPION is the best proven bull/momentum engine. It is not automatically C466.**

As of this update, the old walk-forward engine remains the provisional Pool A benchmark because it is the strongest available historical reference over the 2017-2026 daily walk-forward battlefield, not because it is production-clean:

| Metric | Old Walk-Forward Engine |
|---|---:|
| Strategy CAGR | 14.43% |
| NIFTY CAGR | 12.24% |
| Strategy Max DD | -25.62% |
| NIFTY Max DD | -38.44% |
| Trades | 965 |
| Win Rate | 50.67% |
| Avg Trade Return | 0.90% |

## 1. Old Edge Summary

The old engine's edge was not one isolated trick. The audit found a stack of mutually reinforcing controls:

- Ranked probability entries from walk-forward OOS XGBoost predictions.
- SMA200-aware dynamic thresholds:
  - Bull / above SMA200: 0.50
  - Bear / below SMA200: 0.65
- ATR risk sizing with a 2% account-risk target.
- Max 10 open positions.
- 20% max capital cap per position.
- Volume veto at 500,000 shares.
- Hard +3 ATR take-profit.
- Hard -2 ATR stop-loss.
- 20-day time exit.
- Conservative stop-first tie breaker.
- Multi-year walk-forward validation from 2017 to 2026.

The important threshold lesson is that `0.60` was mostly from the later realistic threshold sweep. The old walk-forward engine's actual preservation principle is:

**REGIME-AWARE PROBABILITY SELECTIVITY**

## 2. Relationship Between Old Engine And C466

C466 is not yet a replacement for the old Pool A champion. It is a strong candidate engine.

C466 has strong breakout research evidence and attractive regime-filtered portfolio results, but the old walk-forward engine has already survived the full 2017-2026 daily walk-forward battlefield with realistic position accounting.

### What C466 Currently Lacks Relative To Old Champion

- It is not yet proven against the old engine over the exact same period, benchmark, costs, and reporting conventions.
- Its trade selection may not preserve the old SMA200-aware probability thresholding.
- Its portfolio tests are partly mixed-frequency or research-grade when combined into full-system replay.
- Its edge is more breakout-specific, while the old engine is broader ML-ranked momentum.
- It has not yet shown that it can preserve the old engine's drawdown control without relying on the defensive sleeve to hide weak entries.

### What C466 Must Prove Before Replacement

C466 can replace the old champion only if it beats the old engine on the same battlefield:

- Same 2017-2026 period where possible.
- Same benchmark: NIFTY.
- Same or stricter transaction-cost assumptions.
- Same daily equity-curve discipline.
- Same max drawdown reporting.
- Same trade-level audit outputs.
- Clear proof that return, drawdown, or robustness improves.

Until then:

**C466 remains a challenger, not the champion.**

## 3. Pool A Champion Definition

`POOL_A_CHAMPION` means:

> The best evidence-backed bull/momentum engine eligible to manage Pool A risk capital.

Current status:

| Engine | Status | Reason |
|---|---|---|
| Old walk-forward engine | Provisional benchmark with survivorship/PIT warnings | Strongest 2017-2026 historical reference, but not production-promotable until PIT/symbol-lineage/integrity blockers clear. |
| C466 breakout engine | Challenger | Strong research, not yet proven better on same battlefield. |
| C466 + regime filters | Challenger | Promising, but still needs apples-to-apples comparison. |
| Sector rotation | Complement | Choppy-market support model, not Pool A replacement. |
| Pool B | Complement | Bear/correction dip engine, not Pool A replacement. |
| Defensive Sleeve | Protection layer | Allocation/risk sleeve, not entry alpha. |

## 4. Old Components Mapped To New Architecture

| Old Engine Behavior | New Architecture Mapping | Preservation Rule |
|---|---|---|
| Ranked XGBoost probability entries | Pool A candidate selector | Preserve ranked candidate selection. |
| SMA200 dynamic thresholds | Regime-aware entry gate | Preserve bull/bear threshold separation. |
| ATR risk sizing | Risk sizing module | Preserve account-risk logic and capital caps. |
| Volume veto | Liquidity / participation guard | Preserve before adding more universe breadth. |
| Hard TP/SL/time exits | Exit manager | Preserve as baseline before testing trailing exits. |
| Walk-forward validation | Validation standard | All challengers must pass same battlefield. |

## 5. Gaps In The New System

- C466 may not preserve the old probability-thresholding behavior.
- The full-system router allocates capital, but may not enforce per-trade selectivity.
- Defensive Sleeve is an allocation layer, not entry alpha.
- Pool B is complementary, not a replacement for Pool A's bull/momentum engine.
- Sector rotation is secondary choppy-market research, not a replacement for Pool A champion.
- New modules can improve the portfolio, but they should not obscure whether the entry engine itself has edge.

## 6. Do Not Break Rules

1. Do not replace the old champion with C466 until C466 beats the old system on the same 2017-2026 walk-forward period.
2. Do not make the router always-risk-on if the old engine's restraint was part of the edge.
3. Do not let the defensive sleeve hide weak entries.
4. Do not add modules unless they improve return, drawdown, or robustness.
5. Keep probability thresholding regime-aware.
6. Keep ranked entries, not first-come-first-filled entries.
7. Keep ATR risk sizing and capital caps until a replacement sizing method beats them.
8. Keep volume/liquidity guards.
9. Keep walk-forward OOS discipline as the promotion standard.

## 7. Upgrade Path

### Phase 1: Freeze Old Champion

Freeze the old walk-forward engine as the baseline Pool A Champion.

Required artifact:

- `docs/strategy_dossiers/OLD_WALK_FORWARD_EDGE_AUDIT.md`

### Phase 2: Build C466 vs Old Comparison

Build a direct comparison over the same period, with identical costs and benchmark treatment.

Required future script:

- `research/pool_a_champion_comparison.py`

### Phase 3: Add Old-Style Gate To C466 If Missing

Test C466 with:

- Above SMA200 threshold: 0.50 or optimized nearby value.
- Below SMA200 threshold: 0.65 or stricter value.
- Ranked probability selection.
- Volume veto.
- ATR risk sizing.
- Max position count and max position capital caps.

### Phase 4: Compare Champion/Challenger Variants

Compare:

- Old champion.
- C466.
- C466 + old-style regime-aware probability gate.
- Old champion + defensive sleeve.
- Old champion + Pool B.
- C466 + defensive sleeve.
- C466 + Pool B.

### Phase 5: Update Full-System Router Only After Evidence

Only update router capital allocation after the champion/challenger comparison proves which Pool A engine should receive risk capital.

## 8. Future Script Specification

Create:

`research/pool_a_champion_comparison.py`

Purpose:

Compare the old walk-forward engine against C466 and other Pool A candidates on identical assumptions.

Required outputs:

- `reports/pool_a_champion_comparison/pool_a_champion_summary.csv`
- `reports/pool_a_champion_comparison/pool_a_champion_yearly_returns.csv`
- `reports/pool_a_champion_comparison/pool_a_champion_drawdowns.csv`
- `reports/pool_a_champion_comparison/pool_a_champion_trade_summary.csv`
- `reports/pool_a_champion_comparison/pool_a_champion_comparison_report.md`

Required metrics:

- CAGR.
- Total return.
- Max drawdown.
- Return/drawdown score.
- Win rate.
- Average trade return.
- Median trade return.
- Average holding period.
- Friction cost.
- Trades per year.
- Years beating NIFTY.
- 2018, 2020, 2022, 2023, 2025 behavior.
- Common-period fairness check.

## 9. Final Verdict

The old walk-forward engine remains the provisional Pool A benchmark, not a clean production-ready champion.

C466 is a serious challenger, but it must earn promotion. The new multi-model architecture should preserve the old engine's selectivity, sizing, exits, and validation discipline while testing whether C466, Pool B, Sector Rotation, and the Defensive Sleeve improve the full portfolio under the benchmark governance policy.

The next implementation task is:

**Build `research/old_pool_a_champion_adapter.py`.**

## 10. Integration Design

The follow-up integration contract is defined in:

`docs/strategy_dossiers/OLD_POOL_A_CHAMPION_INTEGRATION_DESIGN.md`

Key integration principle:

- The router decides capital sleeve allocation.
- The Pool A Champion decides individual equity entries.
- The router must not force Pool A trades when the champion's probability, liquidity, or risk gates reject candidates.
- Unused risky allocation should flow to the defensive sleeve or other approved protection layer.

The required future adapter is:

`research/old_pool_a_champion_adapter.py`

> Research/documentation only. This plan does not place orders, call broker routing, mutate production JSON state, modify Pool A/Pool B execution, or change `approved_universe.json`.
