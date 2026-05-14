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

CORE_VALUATION_FIELDS = [
    "marketCap", "enterpriseValue", "trailingPE", "forwardPE", 
    "priceToBook", "enterpriseToRevenue", "enterpriseToEbitda", "sharesOutstanding"
]

CASHFLOW_FIELDS = [
    "freeCashflow", "operatingCashflow", "leveredFreeCashflow", 
    "ebitda", "totalRevenue", "grossProfits", "netIncomeToCommon", 
    "earningsQuarterlyGrowth", "revenueGrowth"
]

BALANCE_SHEET_FIELDS = ["totalCash", "totalDebt", "debtToEquity"]
PROFITABILITY_FIELDS = ["profitMargins", "operatingMargins", "ebitdaMargins"]

ALL_AUDIT_FIELDS = CORE_VALUATION_FIELDS + CASHFLOW_FIELDS + BALANCE_SHEET_FIELDS + PROFITABILITY_FIELDS

# Helpers
def safe_float(val):
    try:
        if val is None or pd.isna(val) or str(val).lower() == "nan":
            return None
        return float(val)
    except:
        return None

def load_universe(max_symbols=None):
    universe = []
    # 1. Try Scorecard V2 (Typically ~168 symbols)
    if os.path.exists(SCORECARD_V2_FILE):
        try:
            df = pd.read_csv(SCORECARD_V2_FILE)
            if 'ticker' in df.columns:
                tickers = df['ticker'].dropna().unique().tolist()
                for t in tickers:
                    if not str(t).endswith(".NS") and not str(t).endswith(".BO"):
                        universe.append(f"{t}.NS")
                    else:
                        universe.append(str(t))
        except:
            pass

    # 2. Fallback to approved_universe.json
    if not universe and os.path.exists(UNIVERSE_FILE):
        try:
            with open(UNIVERSE_FILE, "r") as f:
                data = json.load(f)
                symbols = data.get("symbols", data) if isinstance(data, dict) else data
                if symbols:
                    for t in symbols:
                        if not str(t).endswith(".NS") and not str(t).endswith(".BO"):
                            universe.append(f"{t}.NS")
                        else:
                            universe.append(str(t))
        except:
            pass

    if not universe:
        universe = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS"]

    universe = sorted(list(set(universe)))
    if max_symbols:
        universe = universe[:max_symbols]
    return universe

def get_sector_treatment(sector):
    if not sector or pd.isna(sector) or str(sector).lower() == "unknown":
        return "DATA_INSUFFICIENT"
    sec_lower = str(sector).lower()
    if "financial" in sec_lower or "bank" in sec_lower:
        return "FINANCIALS_SPECIAL_CASE"
    if "basic materials" in sec_lower or "energy" in sec_lower or "industrials" in sec_lower:
        return "CYCLICAL_CAUTION"
    return "STANDARD_DCF_CANDIDATE"

def get_valuation_quality(row):
    mc = safe_float(row.get("marketCap"))
    fcf = safe_float(row.get("freeCashflow"))
    ocf = safe_float(row.get("operatingCashflow"))
    pe = safe_float(row.get("trailingPE")) or safe_float(row.get("forwardPE"))
    pb = safe_float(row.get("priceToBook"))
    sector = str(row.get("sector", ""))

    if "financial" in sector.lower() or "bank" in sector.lower():
        return "NOT_APPLICABLE_FINANCIALS"

    if mc is not None and ((fcf is not None and fcf > 0) or (ocf is not None and ocf > 0)):
        return "DCF_READY"
    elif mc is not None and pe is not None and pe > 0:
        return "EARNINGS_PROXY_ONLY"
    elif mc is not None and (pb is not None or pe is not None):
        return "MULTIPLES_ONLY"
    
    return "DATA_POOR"

def main():
    parser = argparse.ArgumentParser(description="Valuation Data Availability Audit")
    parser.add_argument("--max-symbols", type=int, default=None, help="Limit number of symbols to scan")
    args = parser.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    
    universe = load_universe(args.max_symbols)
    print(f"Scanning {len(universe)} symbols for valuation data availability...")
    
    results = []
    skipped = []

    for i, sym in enumerate(universe):
        if i % 10 == 0:
            print(f"  Processed {i}/{len(universe)}...")
        
        try:
            info = yf.Ticker(sym).info
            
            # Use 'sector' and 'industry' from yfinance info
            sector = info.get("sector", "Unknown")
            industry = info.get("industry", "Unknown")
            company_name = info.get("shortName", sym)

            row = {
                "ticker": sym,
                "company_name": company_name,
                "sector": sector,
                "industry": industry
            }

            field_avail_count = 0
            for field in ALL_AUDIT_FIELDS:
                val = info.get(field, None)
                row[field] = val
                if val is not None and str(val).lower() != "nan":
                    field_avail_count += 1
            
            row["field_available_count"] = field_avail_count
            row["field_missing_count"] = len(ALL_AUDIT_FIELDS) - field_avail_count
            row["sector_treatment"] = get_sector_treatment(sector)
            row["valuation_data_quality"] = get_valuation_quality(row)
            row["notes"] = ""

            results.append(row)
        except Exception as e:
            # print(f"Error fetching {sym}: {e}")
            skipped.append(sym)
            time.sleep(0.5)

    df = pd.DataFrame(results)
    if df.empty:
        print("No data fetched.")
        return

    # Save details
    snapshot_path = os.path.join(OUT_DIR, "valuation_data_availability.csv")
    df.to_csv(snapshot_path, index=False)
    
    skipped_path = os.path.join(OUT_DIR, "skipped_symbols.csv")
    pd.DataFrame({"ticker": skipped}).to_csv(skipped_path, index=False)

    # Summarize
    quality_counts = df["valuation_data_quality"].value_counts().to_dict()
    sector_treatments = df["sector_treatment"].value_counts().to_dict()
    
    fcf_avail = df["freeCashflow"].notna().sum()
    ocf_avail = df["operatingCashflow"].notna().sum()
    
    # Calculate positive FCF/OCF correctly using safely parsed floats
    fcf_vals = df["freeCashflow"].apply(safe_float)
    ocf_vals = df["operatingCashflow"].apply(safe_float)
    
    fcf_pos = (fcf_vals > 0).sum()
    ocf_pos = (ocf_vals > 0).sum()

    total_scanned = len(df)
    
    # Generate Markdown Report
    report_path = os.path.join(OUT_DIR, "valuation_data_audit_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Valuation Data Audit Report\n\n")
        f.write(f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("## 1. Purpose\n")
        f.write("Audit whether `yfinance` provides enough valuation and cashflow fields for a Reverse DCF MVP, as outlined in `VALUATION_MODEL_DESIGN.md`.\n\n")
        
        f.write("## 2. Universe Scanned\n")
        f.write(f"- Total attempted: {len(universe)}\n")
        f.write(f"- Total fetched: {total_scanned}\n")
        f.write(f"- Skipped: {len(skipped)}\n\n")

        f.write("## 3. Field Coverage\n")
        total_possible_fields = total_scanned * len(ALL_AUDIT_FIELDS)
        total_available = df["field_available_count"].sum()
        pct_cov = (total_available / total_possible_fields * 100) if total_possible_fields > 0 else 0
        f.write(f"- Overall field coverage: {pct_cov:.2f}%\n\n")

        f.write("## 4. Cashflow Availability\n")
        f.write(f"- `freeCashflow` available: {fcf_avail} / {total_scanned} ({fcf_avail/total_scanned*100:.1f}%)\n")
        f.write(f"- `freeCashflow` positive: {fcf_pos} / {total_scanned} ({fcf_pos/total_scanned*100:.1f}%)\n")
        f.write(f"- `operatingCashflow` available: {ocf_avail} / {total_scanned} ({ocf_avail/total_scanned*100:.1f}%)\n")
        f.write(f"- `operatingCashflow` positive: {ocf_pos} / {total_scanned} ({ocf_pos/total_scanned*100:.1f}%)\n\n")

        f.write("## 5. Count by Valuation Data Quality\n")
        for k, v in quality_counts.items():
            f.write(f"- **{k}**: {v}\n")
        f.write("\n")

        f.write("## 6. Count by Sector Treatment\n")
        for k, v in sector_treatments.items():
            f.write(f"- **{k}**: {v}\n")
        f.write("\n")

        f.write("## 7. Reliable Sectors for Reverse DCF\n")
        f.write("- IT, Healthcare, Consumer Defensive, and Consumer Cyclical usually have stable FCF metrics and map well to Reverse DCF MVP.\n\n")

        f.write("## 8. Sectors Needing Special Handling\n")
        f.write("- **Financial Services:** Use Price/Book and ROE. Standard DCF is unreliable.\n")
        f.write("- **Commodity Cyclicals (Energy, Basic Materials):** Cashflows may reflect peak-cycle conditions.\n\n")

        f.write("## 9. Recommended Fallback Logic for Reverse DCF MVP\n")
        f.write("- If `freeCashflow` is missing or negative, fallback to `operatingCashflow`.\n")
        f.write("- If both missing or negative, fallback to an earnings proxy (e.g., `netIncomeToCommon`).\n")
        f.write("- Flag any proxies with `EARNINGS_PROXY_ONLY` status.\n\n")

        f.write("## 10. Warnings\n")
        f.write("> [!WARNING]\n")
        f.write("> - `yfinance` provides snapshot data only; it is not point-in-time.\n")
        f.write("> - Do not use this data in historical backtests due to severe lookahead bias.\n")
        f.write("> - Banks/NBFCs require special valuation logic.\n\n")

        # Candidate integration
        f.write("## 11. Current Breakout Candidates Readiness\n")
        if os.path.exists(CANDIDATES_FILE):
            try:
                cand_df = pd.read_csv(CANDIDATES_FILE)
                if not cand_df.empty and 'ticker' in cand_df.columns:
                    cands = cand_df['ticker'].tolist()
                    match_df = df[df['ticker'].isin(cands)]
                    if not match_df.empty:
                        f.write("| Ticker | Valuation Quality | Sector Treatment | Positive FCF |\n")
                        f.write("|---|---|---|---|\n")
                        for _, row in match_df.iterrows():
                            pos_fcf = "Yes" if safe_float(row.get('freeCashflow')) and safe_float(row.get('freeCashflow')) > 0 else "No"
                            f.write(f"| {row['ticker']} | {row['valuation_data_quality']} | {row['sector_treatment']} | {pos_fcf} |\n")
                    else:
                        f.write("No matching candidates found in scanned universe.\n")
                else:
                    f.write("Candidate file empty or missing ticker column.\n")
            except Exception as e:
                f.write(f"Error reading candidates: {e}\n")
        else:
            f.write(f"Candidate file `{CANDIDATES_FILE}` not found.\n")

    # Generate Summary CSV
    summary_data = {
        "metric": [
            "Total Scanned", "Coverage %", 
            "FCF Available", "FCF Positive",
            "OCF Available", "OCF Positive"
        ],
        "value": [
            total_scanned, round(pct_cov, 2),
            fcf_avail, fcf_pos,
            ocf_avail, ocf_pos
        ]
    }
    pd.DataFrame(summary_data).to_csv(os.path.join(OUT_DIR, "valuation_data_audit_summary.csv"), index=False)

    print(f"Audit complete. Data saved to {OUT_DIR}")

if __name__ == "__main__":
    main()
