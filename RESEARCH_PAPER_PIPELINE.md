# Research Paper Pipeline

## Purpose
To convert quantitative trading research papers into practical experiments, metrics, system upgrades, or risk filters. This ensures that the project remains evidence-based and integrates state-of-the-art quant ideas into its daily research and execution workflows.

## Core Principle
**No pure theory.** Every paper must be translated into one of the following:
- **Isolated Experiment:** A standalone script to test the paper's core claim.
- **Metric Upgrade:** A new statistical measure added to reports.
- **Risk Filter:** A new condition that gates or modifies position sizing.
- **Report Improvement:** Enhancing the clarity and depth of diagnostic output.
- **Regime/Volatility Model:** Improving the "Market Regime Critic" or similar agents.

## Pipeline Stages

1. **Capture Paper:** Identify and store the source paper.
2. **Extract Claims:** Distill the primary quantitative claims and findings.
3. **Translate into Hypotheses:** Convert claims into testable "If-Then" statements relevant to our universe.
4. **Convert to Metrics/Features:** Define the specific code logic (data columns, formulas) needed.
5. **Build Isolated Experiment:** Create a research script (in `research/`) to run the test.
6. **Compare Against Baseline:** Measure performance, stability, or predictive power against existing logic.
7. **Document Result:** Write a research note with the verdict.
8. **Decide:** 
   - **Reject:** The claim does not hold or is too noisy.
   - **Keep as Feature:** Add to `feature_registry.json`.
   - **Shadow Pipeline:** Implement in a research shadow tracker.
   - **Production Integration:** Consider for live Pool A or Pool B logic later.

---

## Priority Research Backlog

See [RESEARCH_INDEX.md](file:///e:/Python/python_youtube/project/RESEARCH_INDEX.md) for the complete, prioritized list of academic and quantitative finance papers evaluated for this project.

### P0: Performance v. Turnover: A Story by 4,000 Alphas
*Source: Jensen, Kelly, and Pedersen (2022)*

**Goal:** Standardize turnover and cost-sensitivity metrics in all backtests. Many "high-alpha" strategies collapse under realistic transaction costs.

**Metrics to Standardize:**
- **Trade Count:** Total number of round-trip trades.
- **Average/Median Holding Period:** Time spent in positions.
- **Turnover Estimate:** Portfolio percentage traded per period.
- **Trades Per Symbol:** Distribution of trade frequency across the universe.
- **Average Notional per Trade:** (Where applicable).
- **Fee Impact:** Simulated P&L reduction under 0.1%Zerodha-style commission.
- **Slippage Sensitivity:** P&L decay under various bid-ask spread assumptions.
- **Cost-Adjusted Return:** Return after subtracting all simulated frictions.
- **Cost-Adjusted Profit Factor:** Profitability after costs.
- **Whipsaw Rate:** Frequency of trades closed within N days for a loss.
- **Holding Days (Winners vs Losers):** Comparative analysis of time-in-market.

**Application Target:**
- Supertrend experiment reports
- Price action breakout reports
- Breakout robustness reports
- Multi-factor momentum reports

### P1: Volatility Is (Mostly) Path-Dependent
*Source: Zumbach (2022) / Related Volatility Clustering Research*

**Goal:** Improve regime detection by distinguishing between "Calm Pullbacks" and "Unstable Crashes" using volatility path diagnostics.

**Implementation Areas:**
- **Market Regime Critic Agent:** P1 path-dependent volatility diagnostics have been added to the research reporting path, including `volatility_state`, `realized_vol20`, `realized_vol60`, `vol20_vol60_ratio`, `vol_acceleration`, `atr_percentile_252d`, and `clustering_score`.
- **Sector Risk Filters:** Identify if a sector's volatility is "heating up" before a price breakdown.
- **Pool B Sector Activation:** Dynamically enable/disable Pool B entries for specific sectors based on their path-dependent risk profile.

---

## Near-Term Implementation Tasks

1. **[ ] Add standardized turnover/cost metrics helper:** Create a Python utility for research backtests to calculate the P0 metrics.
2. **[ ] Retrofit current strategy experiment reports:** Update existing breakout and momentum reports with these new metrics.
3. **[x] Add volatility path diagnostics to Market Regime Critic:** Added research-reporting diagnostics and data-quality checks. Production regime behavior remains unchanged.
4. **[ ] Connect sector-level volatility to Pool B sector activation:** (Longer term).

---

## Review Note
This pipeline is a living framework. It should be revisited every 2-4 weeks after the breakout pipeline has collected sufficient forward shadow data.

> [!IMPORTANT]
> **RESEARCH ONLY:** This pipeline documents theoretical-to-experimental transitions. It does not authorize modifications to production trading state.
