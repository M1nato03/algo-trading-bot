# Valuation Model Design (Reverse DCF MVP)

## 1. Model Family Role
**What it does:**
The valuation model acts as a context and filter layer for the algorithmic trading system. It estimates the implied growth rate required by the market to justify a stock's current price.
**What it does not do:**
It does **NOT** serve as a short-term entry trigger. It should not be used to automatically block all high-PE stocks, nor should snapshot fundamentals be used for historical backtesting.
**Why it matters:**
For Breakout and Pool B candidates, it provides a reality check. It helps differentiate between a technically sound breakout driven by reasonable fundamentals versus one driven by euphoric, unrealistic expectations.

## 2. Candidate Use Cases
### A. Breakout Candidate
- **Context:** Stock breaks out technically; fundamentals (via Scorecard v2) are good.
- **Valuation Check:** Determines whether the current price already assumes unrealistic, unachievable growth. Prevents buying into late-stage euphoria.

### B. Pool B Candidate
- **Context:** Stock is technically oversold; fundamentals are acceptable.
- **Valuation Check:** Assesses if the dip is happening because the stock was egregiously overvalued (a necessary correction) or if it's a genuine opportunity from a reasonable valuation base.

## 3. MVP Inputs
We will start by leveraging currently available `yfinance` fields.
**Data Fields:**
- `marketCap`
- `trailingPE`, `forwardPE`
- `priceToBook`
- `enterpriseToRevenue`, `enterpriseToEbitda` (if available)
- `profitMargins`, `operatingMargins`
- `revenueGrowth`, `earningsGrowth`
- `freeCashflow`, `operatingCashflow` (if available)
- `totalDebt`, `totalCash`
- `sharesOutstanding` (if available)

**Data Limitations:**
- `yfinance` provides snapshot data, which is not point-in-time and cannot be used for rigorous historical backtesting.
- Free Cash Flow (FCF) fields are often incomplete or missing for Indian equities.
- Financial Services (Banks/NBFCs) require completely different valuation metrics (e.g., P/B, ROE) and cannot use standard DCF.

## 4. Reverse DCF MVP Logic
We prioritize Reverse DCF over standard DCF because standard DCF requires predicting many uncertain future variables. Reverse DCF asks a simpler, more robust question: *"What growth rate does the current stock price imply?"*

**Logic Steps:**
1. **Estimate Cash Flow:** Use current FCF. If missing, fallback to an earnings proxy (and label the output with lower confidence).
2. **Current Valuation:** Use current Market Cap or Enterprise Value.
3. **Assumptions:**
   - Discount Rate Range: 10%, 12%, 14%
   - Terminal Growth Range: 3%, 4%, 5%
4. **Solve:** Calculate the implied 5-year or 10-year growth rate needed to equate the discounted cash flows to the current price.

## 5. Output Classifications
Candidates will be classified into one of the following buckets based on their implied growth vs. historical/reasonable growth:
- `UNDERVALUED_OR_REASONABLE`: Implied growth is below or near historical norms.
- `FAIRLY_PRICED`: Implied growth aligns perfectly with realistic expectations.
- `GROWTH_EXPECTATION_HIGH`: Implied growth is aggressive but potentially achievable for high-flyers.
- `GROWTH_EXPECTATION_EXTREME`: Implied growth requires near-impossible execution.
- `DATA_INSUFFICIENT`: Missing critical inputs (e.g., FCF and earnings).
- `NOT_APPLICABLE_FINANCIALS`: Tag applied to Banks and NBFCs.

## 6. Score Integration
A `valuation_risk_score` (0–100) will be generated to quantify the risk of overvaluation:
- **75–100:** Valuation risk low/reasonable.
- **60–74:** Acceptable risk.
- **45–59:** Caution advised.
- **Below 45:** Valuation risk high (market implies massive growth).
- **DATA_INSUFFICIENT:** Do not use for automatic gating.

## 7. Sector-Specific Caution
- **Financial Services (Banks/NBFCs):** Standard DCF/FCF is unreliable. Do not apply the Reverse DCF MVP. Later phases will use P/B and ROE models.
- **Commodity Cyclicals:** Current earnings or cash flows may reflect peak-cycle conditions, leading to dangerously misleading "cheap" valuations.
- **High-Growth Tech/Consumer:** High multiples and extreme implied growth may be acceptable if the sector supports structural hyper-growth.

## 8. Initial Output Files
The future implementation will live in:
`research/valuation_reverse_dcf_mvp.py`

Outputs will be saved to `reports/valuation_model/`:
- `valuation_reverse_dcf_snapshot.csv`
- `valuation_breakout_candidates.csv`
- `valuation_model_report.md`
- `skipped_symbols.csv`

## 9. Candidate Integration
If technical breakout candidates exist, the workflow will:
1. Merge the valuation output with `breakout_trade_plans.csv`.
2. Merge with `fundamental_scorecard_v2_breakout_candidates.csv`.
3. Display a unified candidate view containing:
   - Ticker
   - Technical Status
   - Fundamental Grade
   - Valuation Classification
   - Implied Growth Estimate
   - Valuation Risk Score
   - Final Note

## 10. What Not To Do
- **Do NOT** treat DCF/Reverse DCF outputs as exact truth.
- **Do NOT** block all high PE stocks blindly.
- **Do NOT** apply the same logic to Banks/NBFCs without adjustment.
- **Do NOT** use snapshot fundamentals in historical backtests.
- **Do NOT** execute trades automatically based on valuation output alone.

## 11. Implementation Phases
- **Phase 1:** Design Document (Current)
- **Phase 2:** Data availability audit for FCF/cashflow fields across the universe.
- **Phase 3:** Reverse DCF MVP script implementation.
- **Phase 4:** Candidate-level valuation report integration.
- **Phase 5:** Later sector-specific valuation models (e.g., Banks).

## 12. Next Coding Task
**Recommended:** Create `research/valuation_data_audit.py` to check which valuation and cashflow fields are actually available across the NIFTY 200 universe using `yfinance`.
