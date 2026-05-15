# Config 466 Breakout Strategy Dossier

Status: research / shadow / paper-only candidate  
Last updated: 2026-05-15

> Research documentation only. This dossier does not change production trading logic, Pool A, Pool B, broker routing, or any JSON state.

## 1. Strategy Identity

| Field | Value |
|---|---|
| Config ID | 466 |
| Strategy type | 252D / 52-week high breakout |
| Volume expansion | 1.5x |
| Trend alignment | SMA50 / SMA200 |
| Exit logic | ATR stop / trailing stop |
| Current status | Research / shadow only |

Config 466 is the current breakout research champion. It attempts to capture stocks breaking to new 252-trading-day highs with volume confirmation and trend alignment.

## 2. Raw Robustness Result

Config 466 emerged as the breakout champion in the raw robustness experiments. The raw trade metrics looked strong and suggested a real breakout/momentum edge.

Important caveat: raw trade statistics did not include realistic portfolio constraints such as capital, max open positions, cash drag, slot pressure, friction, benchmark comparison, or exposure limits. That meant the first-level result was promising but incomplete.

## 3. Standardized Metrics Result

Standardized backtest metrics kept Config 466 in the research lead:

- Cost-adjusted profit factor remained strong.
- Turnover was high, so friction matters.
- Winners were held longer than losers, which is healthy for breakout behavior.
- Whipsaw behavior was acceptable for a breakout strategy.
- Cost sensitivity confirmed the edge survived friction assumptions.

Interpretation: the raw signal survived the first robustness layer, but turnover and portfolio translation needed deeper testing.

## 4. Portfolio Baseline Simulation

Baseline constrained portfolio simulation:

| Metric | Result |
|---|---:|
| Initial capital | INR 500,000 |
| Position sizing | 5% |
| Max positions | 8 |
| Strategy return | 30.86% |
| Max drawdown | -13.06% |
| NIFTY benchmark | 58.78% |

Conclusion: baseline portfolio translation underperformed NIFTY. The likely issue was underexposure and slot constraints, not an obvious collapse of signal quality.

## 5. Taken vs Skipped Diagnostics

| Group | Trades | Avg Return | Profit Factor |
|---|---:|---:|---:|
| Taken | 236 | 2.63% | 1.676 |
| Skipped | 1,022 | 2.45% | 1.598 |

Conclusion: skipped trades were not obviously better than taken trades. The problem was not poor candidate selection inside the portfolio simulator. The problem was mainly exposure and portfolio design: too many valid signals were competing for too few slots.

## 6. Parameter Sweep

Best exposure / slot sweep result:

| Metric | Result |
|---|---:|
| Best position size | 7.5% |
| Best max positions | 15 |
| Strategy return | 86.75% |
| Max drawdown | -22.44% |
| Avg exposure | 81.40% |
| Excess vs NIFTY | +27.97% |
| Configurations beating NIFTY | 8 |

Conclusion: Config 466 is exposure-sensitive. The signal performed much better when the simulator was allowed to hold more positions and deploy more capital.

## 7. Walk-Forward Yearly Analysis

Walk-forward analysis tested 6 calendar entry years using the 7.5% / 15-slot portfolio setup.

| Year | Strategy | NIFTY | Excess |
|---:|---:|---:|---:|
| 2021 | 6.54% | 17.52% | -10.98% |
| 2022 | -8.96% | 1.06% | -10.02% |
| 2023 | 52.06% | 37.70% | +14.36% |
| 2024 | 17.54% | 6.73% | +10.81% |
| 2025 | 6.57% | -3.26% | +9.83% |
| 2026 | -9.88% | -10.58% | +0.70% |

Summary:

- Years tested: 6
- Years beating NIFTY: 4 / 6
- Strongest year: 2023
- Interpretation: partially fragile / period-dependent

Conclusion: the strategy is promising, but 2023 dominates the positive return pool. It should remain in shadow/paper research until tested across more windows and adjacent configurations.

## 8. Regime Diagnostics

Regime-conditioned diagnostics showed a clear environmental preference:

| Regime Type | Best | Worst |
|---|---|---|
| Trend | BULL_TREND | WEAK_BULL |
| Volatility | LOW_VOL_COOLDOWN | HIGH_VOL |

Key values:

- BULL_TREND average return: 6.08%
- WEAK_BULL average return: -0.38%
- LOW_VOL_COOLDOWN average return: 9.79%
- HIGH_VOL average return: -3.10%
- BULL_TREND PnL contribution: +INR 463,301
- HIGH_VOL PnL contribution: -INR 60,546

Interpretation: Config 466 wants constructive trend and low/cooling volatility. It struggles when volatility is accelerating and when the index is below, or weakening around, core trend levels.

## 9. Regime Filter Sweep

Best regime-filtered variant:

| Metric | Result |
|---|---:|
| Variant | BULL_TREND_AND_AVOID_HIGH_VOL |
| Return | 146.05% |
| Max drawdown | -12.89% |
| Return/DD score | 11.33 |
| Excess vs NIFTY | +87.27% |
| Years beating benchmark | 5 |

Conclusion: regime activation filters materially improve Config 466 quality in research replay. The strongest candidate is allowing entries only in BULL_TREND while avoiding HIGH_VOL.

This is not implemented in production.

## 10. Final Verdict

| Dimension | Verdict |
|---|---|
| Signal quality | Strong |
| Portfolio readiness | Promising with regime filter |
| Production readiness | No |
| Shadow readiness | Yes |
| Paper candidate | Yes, after further validation |
| Recommended mode | Research / shadow / paper-only |

Config 466 has graduated from raw signal idea to serious paper-research candidate. It has not graduated to production.

## 11. Candidate Future Activation Rule

Draft only. Do not implement yet.

- Allow breakout portfolio entries when NIFTY > SMA50 and NIFTY > SMA200.
- Block or reduce entries during HIGH_VOL.
- Prefer LOW_VOL_COOLDOWN inside constructive trend.
- Keep the strategy inactive in weak or unstable market structure until forward-tested.

## 12. Remaining Risks

- Possible overfit to the historical period.
- 2023 dominance in the walk-forward analysis.
- Transaction cost assumptions may still be optimistic or incomplete.
- Daily mark-to-market limitations in the current simulator.
- Trade log quality and replay assumptions.
- Survivorship and universe-construction assumptions.
- Regime feature lookahead risk must be checked carefully.

## 13. Next Research Tasks

1. Validate no lookahead in regime tagging.
2. Run out-of-sample / rolling-window tests.
3. Add monthly performance heatmap.
4. Add benchmark-relative drawdown analysis.
5. Test adjacent configs, not only Config 466.
6. Run the same portfolio simulation framework on other strategies.
7. Build the complementary choppy-market model design: `docs/strategy_dossiers/CHOPPY_MARKET_COMPLEMENTARY_MODEL_DESIGN.md`.

## 14. Complementary Model Direction

The 2022 losing-year forensics indicate that Config 466 should not be forced to solve every market environment. The preferred complement is a Sector Rotation / Relative Strength model for `CHOPPY_WEAK_BULL` conditions where NIFTY is often above SMA200 but leadership rotates and individual breakouts fail.

See: `docs/strategy_dossiers/CHOPPY_MARKET_COMPLEMENTARY_MODEL_DESIGN.md` and `docs/strategy_dossiers/2022_CHOPPY_MARKET_FAILURE_PLAYBOOK.md`.
