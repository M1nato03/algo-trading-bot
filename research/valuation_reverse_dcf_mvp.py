import os
import sys
import argparse
import datetime
import json
import pandas as pd
import yfinance as yf
import time

sys.stdout.reconfigure(encoding="utf-8")

# Constants
SCORECARD_V2_FILE = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_v2.csv")
UNIVERSE_FILE = "approved_universe.json"
OUT_DIR = os.path.join("reports", "valuation_model")
CANDIDATES_FILE = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_v2_breakout_candidates.csv")
AUDIT_FILE = os.path.join(OUT_DIR, "valuation_data_availability.csv")

def safe_float(val):
    try:
        if val is None or pd.isna(val) or str(val).lower() == "nan":
            return None
        return float(val)
    except:
        return None

def load_universe(max_symbols=None):
    universe = []
    if os.path.exists(SCORECARD_V2_FILE):
        try:
            df = pd.read_csv(SCORECARD_V2_FILE)
            if 'ticker' in df.columns:
                tickers = df['ticker'].dropna().unique().tolist()
                for t in tickers:
                    t_str = str(t)
                    if not t_str.endswith(".NS") and not t_str.endswith(".BO"):
                        universe.append(f"{t_str}.NS")
                    else:
                        universe.append(t_str)
        except:
            pass

    if not universe and os.path.exists(UNIVERSE_FILE):
        try:
            with open(UNIVERSE_FILE, "r") as f:
                data = json.load(f)
                symbols = data.get("symbols", data) if isinstance(data, dict) else data
                if symbols:
                    for t in symbols:
                        t_str = str(t)
                        if not t_str.endswith(".NS") and not t_str.endswith(".BO"):
                            universe.append(f"{t_str}.NS")
                        else:
                            universe.append(t_str)
        except:
            pass

    if not universe:
        universe = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS"]

    universe = sorted(list(set(universe)))
    if max_symbols:
        universe = universe[:max_symbols]
    return universe

def is_financial(sector, industry):
    sec = str(sector).lower()
    ind = str(industry).lower()
    if "financial" in sec or "bank" in sec:
        return True
    if "insurance" in ind or "credit" in ind or "lending" in ind:
        return True
    return False

def calculate_pv(cf_base, g, r, tg, years=10):
    pv = 0
    cf = cf_base
    for t in range(1, years + 1):
        cf = cf * (1 + g)
        pv += cf / ((1 + r) ** t)
    
    if r <= tg:
        return float('inf')
        
    tv = (cf * (1 + tg)) / (r - tg)
    pv_tv = tv / ((1 + r) ** years)
    
    return pv + pv_tv

def solve_implied_growth(cf_base, market_cap, r, tg, years=10):
    if cf_base <= 0 or market_cap <= 0:
        return None
    
    low = -0.20
    high = 0.50
    tolerance = 0.005
    max_iters = 50
    
    pv_high = calculate_pv(cf_base, high, r, tg, years)
    if market_cap > pv_high:
        return high
        
    pv_low = calculate_pv(cf_base, low, r, tg, years)
    if market_cap < pv_low:
        return low
        
    for _ in range(max_iters):
        mid = (low + high) / 2
        pv_mid = calculate_pv(cf_base, mid, r, tg, years)
        
        diff = pv_mid - market_cap
        
        if abs(diff) / market_cap < tolerance:
            return mid
            
        if diff > 0:
            high = mid
        else:
            low = mid
            
    return (low + high) / 2

def classify_valuation(implied_growth_base):
    if implied_growth_base is None:
        return "DATA_INSUFFICIENT", 0
        
    g = implied_growth_base * 100
    if g <= 8.0:
        return "UNDERVALUED_OR_REASONABLE", 85
    elif g <= 15.0:
        return "FAIRLY_PRICED", 70
    elif g <= 25.0:
        return "GROWTH_EXPECTATION_HIGH", 50
    else:
        return "GROWTH_EXPECTATION_EXTREME", 25

def main():
    parser = argparse.ArgumentParser(description="Reverse DCF MVP")
    parser.add_argument("--max-symbols", type=int, default=None, help="Limit number of symbols to scan")
    args = parser.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    
    universe = load_universe(args.max_symbols)
    print(f"Scanning {len(universe)} symbols for Reverse DCF MVP...")
    
    results = []
    skipped = []

    for i, sym in enumerate(universe):
        if i % 10 == 0:
            print(f"  Processed {i}/{len(universe)}...")
            
        try:
            info = yf.Ticker(sym).info
            market_cap = safe_float(info.get("marketCap"))
            sector = info.get("sector", "Unknown")
            industry = info.get("industry", "Unknown")
            company_name = info.get("shortName", sym)
            
            fcf = safe_float(info.get("freeCashflow"))
            ocf = safe_float(info.get("operatingCashflow"))
            net_income = safe_float(info.get("netIncomeToCommon"))
            
            # Baseline identification
            if is_financial(sector, industry):
                results.append({
                    "ticker": sym,
                    "company_name": company_name,
                    "sector": sector,
                    "industry": industry,
                    "marketCap": market_cap,
                    "cashflow_base": None,
                    "cashflow_source": "N/A",
                    "cashflow_yield_pct": None,
                    "implied_growth_conservative": None,
                    "implied_growth_base": None,
                    "implied_growth_optimistic": None,
                    "valuation_classification": "NOT_APPLICABLE_FINANCIALS",
                    "valuation_risk_score": 0,
                    "data_quality": "N/A",
                    "notes": "Classic DCF unreliable for financials"
                })
                continue
                
            cf_base = None
            cf_source = None
            data_quality = "DATA_POOR"
            
            if fcf is not None and fcf > 0:
                cf_base = fcf
                cf_source = "freeCashflow"
                data_quality = "DCF_READY"
            elif ocf is not None and ocf > 0:
                cf_base = ocf
                cf_source = "operatingCashflow"
                data_quality = "DCF_READY (OCF)"
            elif net_income is not None and net_income > 0:
                cf_base = net_income
                cf_source = "netIncomeToCommon"
                data_quality = "EARNINGS_PROXY_ONLY"
                
            if cf_base is None or market_cap is None or market_cap <= 0:
                results.append({
                    "ticker": sym,
                    "company_name": company_name,
                    "sector": sector,
                    "industry": industry,
                    "marketCap": market_cap,
                    "cashflow_base": cf_base,
                    "cashflow_source": "N/A",
                    "cashflow_yield_pct": None,
                    "implied_growth_conservative": None,
                    "implied_growth_base": None,
                    "implied_growth_optimistic": None,
                    "valuation_classification": "DATA_INSUFFICIENT",
                    "valuation_risk_score": 0,
                    "data_quality": "DATA_INSUFFICIENT",
                    "notes": "Missing positive CF or Net Income"
                })
                continue
                
            cf_yield = (cf_base / market_cap) * 100
            
            g_cons = solve_implied_growth(cf_base, market_cap, r=0.14, tg=0.03, years=10)
            g_base = solve_implied_growth(cf_base, market_cap, r=0.12, tg=0.04, years=10)
            g_opt = solve_implied_growth(cf_base, market_cap, r=0.10, tg=0.05, years=10)
            
            classification, score = classify_valuation(g_base)
            
            results.append({
                "ticker": sym,
                "company_name": company_name,
                "sector": sector,
                "industry": industry,
                "marketCap": market_cap,
                "cashflow_base": cf_base,
                "cashflow_source": cf_source,
                "cashflow_yield_pct": round(cf_yield, 2),
                "implied_growth_conservative": round(g_cons * 100, 2) if g_cons is not None else None,
                "implied_growth_base": round(g_base * 100, 2) if g_base is not None else None,
                "implied_growth_optimistic": round(g_opt * 100, 2) if g_opt is not None else None,
                "valuation_classification": classification,
                "valuation_risk_score": score,
                "data_quality": data_quality,
                "notes": ""
            })
            
        except Exception as e:
            skipped.append(sym)
            time.sleep(0.5)

    df = pd.DataFrame(results)
    if df.empty:
        print("No data processed.")
        return

    # Generate Snapshot CSV
    snapshot_path = os.path.join(OUT_DIR, "valuation_reverse_dcf_snapshot.csv")
    df.to_csv(snapshot_path, index=False)
    
    skipped_path = os.path.join(OUT_DIR, "skipped_symbols.csv")
    pd.DataFrame({"ticker": skipped}).to_csv(skipped_path, index=False)

    # Breakout Candidate Integration
    if os.path.exists(CANDIDATES_FILE):
        try:
            cand_df = pd.read_csv(CANDIDATES_FILE)
            if not cand_df.empty and 'ticker' in cand_df.columns:
                merged = pd.merge(cand_df, df, on="ticker", how="inner")
                if not merged.empty:
                    # Select specified columns + anything useful
                    out_cols = [
                        "ticker", "breakout_status", "breakout_action", "fundamental_grade", 
                        "fundamental_recommendation", "valuation_classification", 
                        "valuation_risk_score", "implied_growth_base", "cashflow_source", "notes"
                    ]
                    # Keep only existing columns
                    out_cols = [c for c in out_cols if c in merged.columns]
                    merged[out_cols].to_csv(os.path.join(OUT_DIR, "valuation_reverse_dcf_breakout_candidates.csv"), index=False)
        except Exception as e:
            print(f"Error integrating candidates: {e}")

    # Generate Report
    report_path = os.path.join(OUT_DIR, "valuation_reverse_dcf_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Reverse DCF Valuation MVP Report\n\n")
        f.write(f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("## 1. Snapshot-Data Warning\n")
        f.write("> [!WARNING]\n")
        f.write("> This model uses `yfinance` snapshot data. It is NOT point-in-time and must NOT be used for historical backtesting. Valuations provide current context only.\n\n")
        
        f.write("## 2. Methodology\n")
        f.write("- **Reverse DCF**: Calculates the implied 10-year growth rate required to justify the current Market Cap.\n")
        f.write("- **Base Case Assumptions**: 12% Discount Rate, 4% Terminal Growth Rate.\n")
        f.write("- **Fallback Tree**: Free Cash Flow -> Operating Cash Flow -> Net Income.\n")
        f.write("- **Financials**: Excluded due to unreliability of standard DCF for banks/NBFCs.\n\n")
        
        f.write("## 3. Universe Scanned\n")
        f.write(f"- Attempted: {len(universe)}\n")
        f.write(f"- Processed: {len(df)}\n")
        f.write(f"- Skipped: {len(skipped)}\n\n")

        f.write("## 4. Counts by Valuation Classification\n")
        for k, v in df["valuation_classification"].value_counts().items():
            f.write(f"- **{k}**: {v}\n")
        f.write("\n")

        f.write("## 5. Counts by Cashflow Source\n")
        for k, v in df["cashflow_source"].value_counts().items():
            f.write(f"- **{k}**: {v}\n")
        f.write("\n")

        # Top 20 Reasonable
        valid_df = df[df["implied_growth_base"].notna()]
        f.write("## 6. Top 20 Most Reasonable Valuations\n")
        if not valid_df.empty:
            reasonable = valid_df.sort_values(by="implied_growth_base", ascending=True).head(20)
            f.write("| Ticker | Classification | Score | Implied Growth Base | Cashflow Source |\n")
            f.write("|---|---|---|---|---|\n")
            for _, r in reasonable.iterrows():
                f.write(f"| {r['ticker']} | {r['valuation_classification']} | {r['valuation_risk_score']} | {r['implied_growth_base']}% | {r['cashflow_source']} |\n")
        else:
            f.write("No valid non-financial data found.\n")
        f.write("\n")

        # Top 20 Aggressive
        f.write("## 7. Top 20 Most Aggressive Implied Growth Expectations\n")
        if not valid_df.empty:
            aggressive = valid_df.sort_values(by="implied_growth_base", ascending=False).head(20)
            f.write("| Ticker | Classification | Score | Implied Growth Base | Cashflow Source |\n")
            f.write("|---|---|---|---|---|\n")
            for _, r in aggressive.iterrows():
                f.write(f"| {r['ticker']} | {r['valuation_classification']} | {r['valuation_risk_score']} | {r['implied_growth_base']}% | {r['cashflow_source']} |\n")
        else:
            f.write("No valid non-financial data found.\n")
        f.write("\n")

        f.write("## 8. Candidate Review\n")
        if os.path.exists(os.path.join(OUT_DIR, "valuation_reverse_dcf_breakout_candidates.csv")):
            cand_out = pd.read_csv(os.path.join(OUT_DIR, "valuation_reverse_dcf_breakout_candidates.csv"))
            if not cand_out.empty:
                f.write("Found breakout candidates with valuation metrics. See `valuation_reverse_dcf_breakout_candidates.csv` for details.\n")
                f.write("| Ticker | Status | Grade | Valuation | Implied Growth | Score |\n")
                f.write("|---|---|---|---|---|---|\n")
                for _, r in cand_out.iterrows():
                    f.write(f"| {r['ticker']} | {r.get('breakout_status', 'N/A')} | {r.get('fundamental_grade', 'N/A')} | {r.get('valuation_classification', 'N/A')} | {r.get('implied_growth_base', 'N/A')}% | {r.get('valuation_risk_score', 'N/A')} |\n")
            else:
                f.write("No matching candidates found.\n")
        else:
            f.write("Candidate file not generated/available.\n")
        f.write("\n")

        f.write("## 9. Limitations\n")
        f.write("- Does not account for changing capital structures.\n")
        f.write("- Base cashflows might be unusually high/low for cyclic companies.\n")
        f.write("- Assumes steady margins. Does not capture future margin expansion which often drives high-growth stock pricing.\n\n")

        f.write("## 10. Recommendation\n")
        f.write("Reverse DCF MVP is **ready for current-candidate review**. Use the `valuation_risk_score` as a context layer. A low score (high risk) indicates that the breakout is reliant on massive future growth, which requires higher technical confidence and tighter risk management.\n")

    print(f"Reverse DCF MVP complete. Reports saved to {OUT_DIR}")

if __name__ == "__main__":
    main()
