import pandas as pd
import json

def build_approved_universe(file_path: str, output_path: str):
    """
    Acts as the Iron Gate filter. Reads Screener.in fundamentals (Excel/CSV) and outputs
    a strict list of high-quality, reasonably priced equities for the momentum engine.
    """
    print(f"📥 Loading fundamental data from {file_path}...")
    
    try:
        # Changed to read_excel based on the actual file format saved
        df = pd.read_excel(file_path)
    except FileNotFoundError:
        print(f"❌ Error: {file_path} not found. Please check the file name.")
        return

    # --- HARDCORE CLEANING ---
    # Strip normal spaces AND hidden Unicode non-breaking spaces (\xa0) from Screener
    df.columns = df.columns.str.replace('\xa0', ' ').str.strip()

    # Dynamic column matching based on core fragments to bypass hidden invisible characters
    cols = df.columns
    col_symbol = 'Name' 
    col_pledge = [c for c in cols if 'Pledge' in c][0]
    col_debt = [c for c in cols if 'Debt' in c][0]
    col_roce = [c for c in cols if 'ROCE' in c][0]
    col_peg = [c for c in cols if 'PEG' in c][0]
    col_cfo = [c for c in cols if 'CF Operations' in c][0]

    # Remove the repeated header rows caused by copy-pasting multiple pages
    df = df[df[col_symbol] != 'Name']

    # Convert everything to numeric, forcing errors/blanks to NaN 
    for col in [col_pledge, col_debt, col_roce, col_peg, col_cfo]:
        df[col] = pd.to_numeric(df[col], errors='coerce')

    # --- THE IRON GATE FILTERS ---
    # 1. Quality: Promoter Pledging < 5% 
    df['Pledge_Pass'] = df[col_pledge].fillna(0) < 5.0
    
    # 2. Quality: Debt to Equity < 0.5
    df['Debt_Pass'] = df[col_debt] < 0.5
    
    # 3. Quality: ROCE > 15%
    df['ROCE_Pass'] = df[col_roce] > 15.0
    
    # 4. Value: PEG Ratio < 1.5 
    df['PEG_Pass'] = (df[col_peg] > 0) & (df[col_peg] < 1.5)
    
    # 5. Value: Positive Cash Flow from Operations
    df['CFO_Pass'] = df[col_cfo] > 0

    # Apply the master filter mask
    approved_df = df[
        df['Pledge_Pass'] & 
        df['Debt_Pass'] & 
        df['ROCE_Pass'] & 
        df['PEG_Pass'] & 
        df['CFO_Pass']
    ]

    final_count = len(approved_df)
    
    # Extract the clean list of Company Names
    approved_symbols = approved_df[col_symbol].dropna().astype(str).tolist()
    
    # --- EXPORT TO JSON ---
    with open(output_path, 'w') as f:
        json.dump(approved_symbols, f, indent=4)

    print("=====================================================")
    print("🛡️ FUNDAMENTAL FILTER COMPLETE 🛡️")
    print("=====================================================")
    print(f"Total Rows Processed:      {len(df)} (including blanks/headers)")
    print(f"Quality + Value Survivors: {final_count} stocks")
    print(f"✅ Approved universe saved to: {output_path}")

if __name__ == "__main__":
    # Updated file path to match what your coding agent found
    build_approved_universe(
        file_path="screener_nifty200.csv.xlsx", 
        output_path="approved_universe.json"
    )