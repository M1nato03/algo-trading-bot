# HMM Regime Detector Research Plan

This document is research planning only. It does not enable live trading, place orders, call broker or execution code, mutate production JSON state, modify Pool A or Pool B execution, or change `approved_universe.json`.

## 1. Purpose

The Hidden Markov Model regime detector is a candidate **regime/routing challenger**, not a direct alpha engine.

Its job is to test whether hidden market-state labels can improve:

- Pool A / Old Champion threshold scaling
- Pool B recovery activation timing
- Defensive sleeve timing
- router exposure scaling
- choppy, bull, bear, and high-volatility classification

HMM output must begin as shadow labels only. It may become an advisor only if walk-forward evidence shows improvement over the current simple regime baseline.

## 2. Current Baseline

The current regime stack is deliberately simple and explainable:

- SMA200 and SMA50 trend filters
- volatility diagnostics from realized volatility, vol20/vol60 ratio, ATR percentile, and clustering
- defensive cash/state classifier
- Strategy Health Monitor permissions for `ACTIVE`, `REDUCED`, `WATCH`, `DISABLED`, and `RESEARCH_ONLY`

The baseline is not optional. Any HMM experiment must compare against this SMA/trend/volatility/defensive-state regime system before influencing the router.

## 3. Proposed HMM Inputs

Candidate inputs for the first experiment:

- NIFTY daily return
- rolling 20D volatility
- vol20 / vol60 ratio
- distance from SMA50
- distance from SMA200
- drawdown from 252D high
- 20D, 60D, and 120D momentum
- optional sector leadership churn
- optional India VIX, if clean history is available

India VIX and sector churn are optional. The first experiment should proceed without them if the available data is incomplete.

## 4. Candidate HMM States

Initial state count should default to four states. Semantic labels are assigned after training from observed, past/realized features, not from future returns.

Candidate labels:

- `BULL_TREND`
- `WEAK_BULL_CHOP`
- `BEAR_CORRECTION`
- `HIGH_VOL_STRESS`

State naming must remain deterministic and auditable. If the HMM produces unstable or uninterpretable states, the correct result is rejection or continued shadow mode.

## 5. Usage Modes

HMM must advance in stages:

1. `SHADOW_LABELS_ONLY`
   - Produce regime labels and reports.
   - No router allocation changes.

2. `ADVISOR_SCALER`
   - Suggest exposure scaling beside the current baseline.
   - No hard gating.

3. `ROUTER_ASSISTANT`
   - Feed research-only full-system simulations.
   - Must still obey Strategy Health permissions.

4. `HARD_GATE`
   - Allowed only if walk-forward evidence proves improvement in return/drawdown, whipsaw, and crisis handling.
   - Not allowed in the initial implementation.

## 6. Guardrails

Required guardrails:

- no lookahead
- walk-forward refitting only
- train only on past data at each decision date
- compare against SMA200/SMA50 baseline
- avoid over-switching
- use minimum state-duration or smoothing
- assign state names using past/realized features, not future returns
- keep HMM behind Strategy Health Monitor governance
- do not use HMM as direct trade alpha
- do not let HMM place orders or call execution code

## 7. Success Metrics

The HMM challenger is useful only if it improves router or regime behavior versus the current baseline.

Success metrics:

- lower max drawdown
- fewer false risk-on days
- fewer missed bull days
- better 2022 chop handling
- better 2020 crash handling, if data is available
- improved return/drawdown score
- lower whipsaw count
- better full-system router behavior versus v0.4, v0.5, and v0.6

## 8. Failure Modes

Expected failure modes:

- overfitting
- unstable state labels
- too many switches
- worse bull participation
- lagging regime detection
- no improvement over simple SMA200/SMA50 rules
- state interpretation that relies on future returns

Any of these should keep HMM in shadow mode or reject it.

## 9. Future Experiment Script

Future script:

`research/hmm_regime_detector_experiment.py`

Expected outputs under `reports/hmm_regime/`:

- `hmm_regime_states.csv`
- `hmm_regime_features.csv`
- `hmm_transition_matrix.csv`
- `hmm_state_summary.csv`
- `hmm_walk_forward_metrics.csv`
- `hmm_vs_baseline_regime_comparison.csv`
- `hmm_regime_report.md`
- `hmm_regime_timeline.png`

The experiment should compare HMM labels against current regime labels on false risk-on days, missed bull days, chop handling, crash handling, drawdown, whipsaw count, and full-system router behavior.

## 10. Integration Phases

Phase 1: Shadow labels

- Generate HMM labels and compare against existing regime labels.
- No router impact.

Phase 2: Soft exposure scaler

- Research-only simulation of exposure scaling.
- HMM can suggest, not decide.

Phase 3: Router advisor

- HMM becomes one input to research router simulations.
- Strategy Health permissions still dominate engine eligibility.

Phase 4: Hard gate

- Only if proven by walk-forward evidence.
- Not eligible until it improves over simple baseline rules without causing unacceptable whipsaw.

## 11. Priority

Priority: **P1 regime/routing research**.

HMM is not production, not an alpha engine, and not a replacement for the current regime stack. It is a challenger/advisor candidate that must earn influence through walk-forward evidence.
