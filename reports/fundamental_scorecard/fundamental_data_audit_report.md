# Fundamental Data Availability Audit
**Generated on:** 2026-05-12 22:18:55

> [!WARNING]
> **SNAPSHOT DATA ONLY:** The fundamentals fetched from yfinance represent the **current snapshot** only. They are NOT point-in-time historical data. They must NEVER be used in historical backtesting engines as this will introduce severe lookahead bias.
> 
> Use these fields **only** for current candidate review or live watchlist quality filtering.

## 1. Scan Overview
- **Symbols Attempted:** 169
- **Symbols Successfully Scanned:** 168
- **Symbols Skipped:** 1

## 2. Field Coverage Summary
The following table shows the percentage of symbols that have a non-null value for each fundamental field:

| field               |   available_count |   missing_count |   coverage_pct |
|:--------------------|------------------:|----------------:|---------------:|
| forwardPE           |               168 |               0 |         100    |
| profitMargins       |               168 |               0 |         100    |
| priceToBook         |               168 |               0 |         100    |
| marketCap           |               168 |               0 |         100    |
| sector              |               168 |               0 |         100    |
| payoutRatio         |               168 |               0 |         100    |
| ebitdaMargins       |               168 |               0 |         100    |
| grossMargins        |               168 |               0 |         100    |
| operatingMargins    |               168 |               0 |         100    |
| industry            |               168 |               0 |         100    |
| revenueGrowth       |               167 |               1 |          99.4  |
| trailingPE          |               166 |               2 |          98.81 |
| totalCash           |               165 |               3 |          98.21 |
| totalDebt           |               165 |               3 |          98.21 |
| enterpriseToRevenue |               164 |               4 |          97.62 |
| dividendYield       |               160 |               8 |          95.24 |
| beta                |               158 |              10 |          94.05 |
| earningsGrowth      |               157 |              11 |          93.45 |
| debtToEquity        |               148 |              20 |          88.1  |
| enterpriseToEbitda  |               141 |              27 |          83.93 |
| returnOnEquity      |                95 |              73 |          56.55 |
| returnOnAssets      |                95 |              73 |          56.55 |
| quickRatio          |                82 |              86 |          48.81 |
| currentRatio        |                82 |              86 |          48.81 |
| fullTimeEmployees   |                79 |              89 |          47.02 |

## 3. Data Quality Insights

### Best Available Fields (>= 90% Coverage)
forwardPE, profitMargins, priceToBook, marketCap, sector, payoutRatio, ebitdaMargins, grossMargins, operatingMargins, industry, revenueGrowth, trailingPE, totalCash, totalDebt, enterpriseToRevenue, dividendYield, beta, earningsGrowth

### Too Sparse to Use Reliably (< 50% Coverage)
quickRatio, currentRatio, fullTimeEmployees

## 4. Recommendations
1. **MVP Scorecard Inclusion:** Fields listed in the "Best Available" category can be safely used to construct a basic quality or valuation scorecard.
2. **Delayed Features:** Avoid using the highly sparse fields, as they will cause too many missing-data drops or require excessive imputation.
3. **yfinance Suitability:** For an MVP, `yfinance` provides sufficient coverage for basic valuation (`marketCap`, `trailingPE`, `priceToBook`) and categorical tagging (`sector`, `industry`), but deeper operational metrics may be inconsistent depending on the specific Indian stock.
