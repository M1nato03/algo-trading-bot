# Fundamental Scorecard Report
**Generated on:** 2026-05-13 15:57:55

> [!WARNING]
> **SNAPSHOT DATA ONLY:** This scorecard uses **current snapshot fundamentals** from yfinance. It must **NOT** be used as historical backtest input due to lookahead bias.
> It is designed exclusively for evaluating current candidates or managing watchlists.

## 1. Methodology
The MVP scorecard evaluates stocks on a 0-100 scale using four pillars:
- **Profitability (30%)**: Profit, Operating, Gross, and EBITDA margins.
- **Growth (25%)**: Revenue and Earnings growth.
- **Valuation (25%)**: Forward/Trailing P/E, P/B, EV/Rev. Lower valid multiples score higher.
- **Balance Sheet (20%)**: Cash to Debt ratios.

**Risk Penalties** are applied for negative growth, missing/negative P/E, excessive debt, or high beta. 
Final grades are assigned: A (>=75), B (60-74), C (45-59), D (<45), or DATA_POOR.

## 2. Universe Coverage
- **Symbols Scanned:** 169
- **Symbols Scored:** 168
- **Skipped Symbols:** 1

## 3. Breakout Candidate Review
### Current Breakout Candidates
| ticker    | breakout_status          | breakout_action    |   final_fundamental_score | grade   | key_strengths                                                  | key_risks                      | recommendation         |
|:----------|:-------------------------|:-------------------|--------------------------:|:--------|:---------------------------------------------------------------|:-------------------------------|:-----------------------|
| TATASTEEL | CLEAN_BREAKOUT           | READY_IF_TRIGGERED |                   31.0587 | D       | High Earnings Growth                                           | High Debt/Cash                 | AVOID_FUNDAMENTAL_RISK |
| NMDC      | NEAR_BREAKOUT            | WATCH              |                   56.6758 | C       | Reasonable Valuation; Strong Cash Position; High Profit Margin | Neg Earnings Growth            | WATCH_WITH_CAUTION     |
| SAIL      | CLEAN_BREAKOUT           | READY_IF_TRIGGERED |                   29.3396 | D       | High Earnings Growth                                           | High Debt/Cash                 | AVOID_FUNDAMENTAL_RISK |
| IDEA      | CLEAN_BREAKOUT           | AVOID_HIGH_RISK    |                    0      | D       | None                                                           | Neg/Missing PE; High Debt/Cash | AVOID_FUNDAMENTAL_RISK |
| MCX       | FAILED_INTRADAY_BREAKOUT | WATCH              |                   75.4551 | A       | High Earnings Growth; Strong Cash Position; High Profit Margin | None                           | FUNDAMENTALLY_OK       |

### MCX Candidate Review
- **Final Fundamental Score:** 75.5
- **Grade:** A
- **Key Strengths:** High Earnings Growth; Strong Cash Position; High Profit Margin
- **Key Risks:** None
- **Recommendation:** **FUNDAMENTALLY_OK**

*Conclusion:* Based on the A grade, fundamentals support keeping it on the active watchlist.


## 4. Top 20 Fundamental Scores
| ticker     | company_name                                          | sector                 |   final_fundamental_score | grade   | key_risks   |
|:-----------|:------------------------------------------------------|:-----------------------|--------------------------:|:--------|:------------|
| MCX        | Multi Commodity Exchange of India Limited             | Financial Services     |                   75.4551 | A       | None        |
| COALINDIA  | Coal India Limited                                    | Energy                 |                   72.9325 | B       | None        |
| OBEROIRLTY | Oberoi Realty Limited                                 | Real Estate            |                   72.5017 | B       | None        |
| OFSS       | Oracle Financial Services Software Limited            | Technology             |                   72.2586 | B       | None        |
| IEX        | Indian Energy Exchange Limited                        | Financial Services     |                   71.2247 | B       | None        |
| LUPIN      | Lupin Limited                                         | Healthcare             |                   70.6115 | B       | None        |
| GLAND      | Gland Pharma Limited                                  | Healthcare             |                   67.081  | B       | None        |
| HEROMOTOCO | Hero MotoCorp Limited                                 | Consumer Cyclical      |                   65.8778 | B       | None        |
| NAM-INDIA  | Nippon Life India Asset Management Limited            | Financial Services     |                   65.4933 | B       | None        |
| CUB        | City Union Bank Limited                               | Financial Services     |                   64.5037 | B       | None        |
| IRCTC      | Indian Railway Catering & Tourism Corporation Limited | Consumer Cyclical      |                   64.0999 | B       | None        |
| HAL        | Hindustan Aeronautics Limited                         | Industrials            |                   62.9702 | B       | None        |
| BEL        | Bharat Electronics Limited                            | Industrials            |                   62.6234 | B       | None        |
| EICHERMOT  | Eicher Motors Limited                                 | Consumer Cyclical      |                   62.4134 | B       | None        |
| COFORGE    | Coforge Limited                                       | Technology             |                   62.3489 | B       | None        |
| RAJESHEXPO | Rajesh Exports Limited                                | Consumer Cyclical      |                   61.9479 | B       | None        |
| NAUKRI     | Info Edge (India) Limited                             | Communication Services |                   61.9163 | B       | None        |
| DLF        | DLF Limited                                           | Real Estate            |                   61.8178 | B       | None        |
| SUNPHARMA  | Sun Pharmaceutical Industries Limited                 | Healthcare             |                   61.5241 | B       | None        |
| TCS        | Tata Consultancy Services Limited                     | Technology             |                   61.5058 | B       | None        |

## 5. Bottom 20 Fundamental Scores
| ticker     | company_name                        | sector                 |   final_fundamental_score | grade   | key_risks                                             |
|:-----------|:------------------------------------|:-----------------------|--------------------------:|:--------|:------------------------------------------------------|
| ADANIGREEN | Adani Green Energy Limited          | Utilities              |                 21.7667   | D       | High PE (> 74.5); High Debt/Cash                      |
| TITAN      | Titan Company Limited               | Consumer Cyclical      |                 20.3935   | D       | High Debt/Cash                                        |
| BHARTIARTL | Bharti Airtel Limited               | Communication Services |                 20.3587   | D       | Neg Earnings Growth; High Debt/Cash                   |
| HDFCLIFE   | HDFC Life Insurance Company Limited | Financial Services     |                 19.9971   | D       | Neg Rev Growth                                        |
| APLLTD     | Alembic Pharmaceuticals Limited     | Healthcare             |                 17.9614   | D       | Neg Earnings Growth; High Debt/Cash                   |
| LICHSGFIN  | LIC Housing Finance Limited         | Financial Services     |                 15.64     | D       | Neg Earnings Growth; Neg Rev Growth; High Debt/Cash   |
| ASTRAL     | Astral Limited                      | Industrials            |                 15.3305   | D       | Neg Earnings Growth; High PE (> 74.5)                 |
| RECLTD     | REC Limited                         | Financial Services     |                 12.6983   | D       | Neg Earnings Growth; Neg Rev Growth; High Debt/Cash   |
| LAURUSLABS | Laurus Labs Limited                 | Healthcare             |                 10.7184   | D       | High PE (> 74.5); High Debt/Cash                      |
| SBILIFE    | SBI Life Insurance Company Limited  | Financial Services     |                  9.88419  | D       | Neg Earnings Growth; Neg Rev Growth; High PE (> 74.5) |
| TORNTPOWER | Torrent Power Limited               | Utilities              |                  6.29275  | D       | Neg Earnings Growth; High Debt/Cash                   |
| MFSL       | Max Financial Services Limited      | Financial Services     |                  6.04546  | D       | Neg Rev Growth; High PE (> 74.5)                      |
| TATAPOWER  | Tata Power Company Limited          | Utilities              |                  5.01563  | D       | Neg Earnings Growth; Neg Rev Growth; High Debt/Cash   |
| DMART      | Avenue Supermarts Limited           | Consumer Defensive     |                  3.20743  | D       | High PE (> 74.5); High Debt/Cash                      |
| TATACOMM   | Tata Communications Limited         | Communication Services |                  2.6288   | D       | Neg Earnings Growth; High Debt/Cash                   |
| GAIL       | GAIL (India) Limited                | Utilities              |                  0.868923 | D       | Neg Earnings Growth; Neg Rev Growth; High Debt/Cash   |
| TATACHEM   | Tata Chemicals Limited              | Basic Materials        |                  0.685434 | D       | Neg Rev Growth; Neg/Missing PE; High Debt/Cash        |
| FORTIS     | Fortis Healthcare Limited           | Healthcare             |                  0        | D       | Neg Earnings Growth; High PE (> 74.5); High Debt/Cash |
| VOLTAS     | Voltas Limited                      | Consumer Cyclical      |                  0        | D       | Neg Earnings Growth; Neg Rev Growth; High PE (> 74.5) |
| IDEA       | Vodafone Idea Limited               | Communication Services |                  0        | D       | Neg/Missing PE; High Debt/Cash                        |

## 6. Sector Distribution
| sector                 |   count |
|:-----------------------|--------:|
| Financial Services     |      35 |
| Basic Materials        |      23 |
| Consumer Cyclical      |      23 |
| Healthcare             |      22 |
| Industrials            |      17 |
| Technology             |      12 |
| Consumer Defensive     |      10 |
| Utilities              |       9 |
| Communication Services |       7 |
| Energy                 |       6 |
| Real Estate            |       4 |

## 7. Limitations & Recommendations
**Limitations:**
- Heavily reliant on yfinance data completeness. Missing data results in neutralized pillar scores and potential risk penalties.
- Cross-sector evaluation means inherently low-margin sectors (like Retail) may score lower than high-margin sectors (like Software) on profitability unless adjusted natively.

**Recommendation:**
**The scorecard is ready for current-candidate filtering MVP.** Breakout candidates triggering a "READY_IF_TRIGGERED" signal can now be cross-referenced here. If the recommendation is `AVOID_FUNDAMENTAL_RISK`, the shadow trade can be vetoed to improve overall system quality.
