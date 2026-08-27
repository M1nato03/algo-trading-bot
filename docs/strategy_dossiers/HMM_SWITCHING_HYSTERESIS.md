# HMM switching: the hypothesis was wrong, and that closes the line

`certify_hmm_overlay.py` left a clear next step: the regime overlay more than
halves max drawdown but 196-202 switches at 50bps cost ~50 points of return, so
*"the defect is switching frequency, not the classifier. Hysteresis or a minimum
hold is the obvious next experiment, and it has a clear target: keep the drawdown
benefit while giving back less than ~50 points."*

That experiment has now been run. **The hypothesis is false.** Damping the
posture series does not recover return — it loses more.

## What was tested

Three causal damping families over the raw posture scaler, 15 configs total:

| rule | what it does | params |
|---|---|---|
| `minhold(n)` | after a switch, freeze the posture n days | 3, 5, 10, 15, 20, 30 |
| `confirm(k)` | adopt a new posture only after k consecutive days | 2, 3, 5, 8, 10 |
| `deadband(t)` | ignore a move smaller than t in \|Δscaler\| | 0.2, 0.35, 0.5, 0.7 |

All three are replayed prefix-by-prefix and asserted to produce identical values
without future data — a damping rule that peeked forward would manufacture
exactly the result being looked for. 15 is passed to the deflated Sharpe gate as
`n_configs_tried`; the search is charged for.

## Result, on the equal-weight PIT book (base 229.9%, DD −23.6%)

| rule | switches | total | max DD | vs base | DD saved |
|---|---:|---:|---:|---:|---:|
| HMM gross (switching free) | 202 | 297.8% | −8.9% | +67.9 | +14.7 |
| **HMM net, undamped** | **202** | **179.3%** | **−8.9%** | **−50.6** | **+14.7** |
| deadband 0.2 | 202 | 179.3% | −8.9% | −50.6 | +14.7 |
| deadband 0.35 | 76 | 161.6% | −8.9% | −68.3 | +14.7 |
| deadband 0.5 | 29 | 154.4% | −10.4% | −75.5 | +13.2 |
| deadband 0.7 | 17 | 149.0% | −9.4% | −80.9 | +14.2 |
| minhold 3 | 148 | 142.3% | −8.9% | −87.6 | +14.7 |
| confirm 3 | 68 | 124.4% | −9.1% | −105.5 | +14.5 |
| minhold 20 | 51 | 93.8% | −10.1% | −136.1 | +13.5 |

**Every one of the 15 configs keeps the drawdown benefit. Not one recovers
return.** `deadband(0.2)` is a no-op — the posture levels are 0.0 / 0.4 / 0.7 /
1.0, so the smallest real move is 0.3 and a 0.2 threshold filters nothing; it
reproduces the undamped result exactly, which is a useful control.

## Why, in arithmetic

202 switches cost 118.5 points (297.8 gross → 179.3 net) — about **0.59 points
per switch**. `deadband(0.35)` removes 126 of them, which should hand back
126 × 0.59 ≈ **74 points**. Return instead fell **17.7 points**.

So the switches that were removed were carrying roughly **92 points of timing
benefit**. They are not noise around a slower signal; they *are* the signal. The
overlay's edge is inseparable from its turnover at this cost level, and every
attempt to buy the edge more cheaply buys less of it than it saves.

## What this settles, and what it leaves

**Settled:** hysteresis, minimum-hold and dead-banding are dead ends for this
overlay. The recorded blocker should stop being read as "switches too often, needs
smoothing". It switches often *because the signal is fast*, and the cost of
acting on a fast signal by liquidating and rebuilding a cash book is simply larger
than the signal is worth.

**Still open, and now better posed:**

- **Cheaper execution, not fewer switches.** The 50bps charge assumes moving
  exposure means selling and rebuying the cash book. Expressing the posture
  through an index hedge instead would change |Δscaler| from a full portfolio
  turnover into a single instrument's turnover. That is the only lever left that
  attacks the cost side without touching the signal — and it is out of scope for
  a cash-only paper system, so it is a design question, not an experiment.
- **Drawdown-only use.** The overlay reliably buys ~14.7 points of drawdown
  reduction for 50-80 points of return, in every configuration tested. Whether
  that trade is worth taking is a risk-preference decision, not a research
  finding. It should be stated that way rather than pursued as an optimisation.

**Not open:** further parameter search on damping. 15 configs across three
families all point the same way, and continuing would be searching for a
config that survives the deflated Sharpe tax by luck.

## Provenance

`E:/Python/quant_panel/hmm_switching_experiment.py` ·
`reports/hmm_regime/hmm_switching_experiment.csv` · logged to `run_ledger.jsonl`
with `n_configs_tried = 15`. `px.parquet` untouched.
