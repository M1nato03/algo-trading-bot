import pandas as pd
import time
import os
from pathlib import Path

# 1. The Target Universe (A small sample of Nifty stocks)
target_companies = {
    "RELIANCE": ["Reliance", "RIL", "Mukesh Ambani"],
    "TCS": ["TCS", "Tata Consultancy"],
    "HDFCBANK": ["HDFC Bank", "HDFC"],
    "INFY": ["Infosys", "Infy"],
    "TATAMOTORS": ["Tata Motors", "TaMo"]
}

print("Searching for Kaggle dataset...")
start_time = time.time()

# 2. Load the CSV with Robust Path Resolution
FILENAME = "moneycontrol_news.csv"
script_path = Path(__file__).resolve()
script_dir = script_path.parent
parent_dir = script_dir.parent

# Define possible locations to check
candidates = [
    script_dir / FILENAME,
    parent_dir / FILENAME
]

df = None
found_path = None

for path in candidates:
    if path.exists():
        try:
            # Attempt to load the file
            df = pd.read_csv(path)
            found_path = path
            print(f"OK: Found {FILENAME} at: {path.absolute()}")
            break
        except Exception as e:
            print(f"WARN: Found {FILENAME} at {path} but failed to read: {e}")

# If file not found, list available CSVs as requested
if df is None:
    print(f"ERROR: {FILENAME} not found in current or parent directory.")
    print("\nScanning for available .csv files:")
    for d in [script_dir, parent_dir]:
        print(f"DIR: {d.absolute()}")
        try:
            csv_files = list(d.glob("*.csv"))
            if csv_files:
                for f in csv_files:
                    print(f"  - {f.name}")
            else:
                print("  (No .csv files found)")
        except Exception as e:
            print(f"  (Could not list directory contents: {e})")
    
    raise FileNotFoundError(f"Missing required dataset: {FILENAME}")

print(f"OK: Loaded {len(df)} articles from {found_path.name} in {round(time.time() - start_time, 2)} seconds.")

# 3. Filter the Data
filtered_data = []
print("Filtering for target companies...")

# Detect the correct column for news content
content_col = None
for col in ['Headline', 'headline', 'title', 'Title', 'text']:
    if col in df.columns:
        content_col = col
        break

# Detect and preserve publication date where the source dataset has one.
# If the archive source has no date, fall back to the dataset snapshot date.
# This is conservative: the model treats the news as known only when the
# undated source file existed, rather than pretending we know the article date.
date_col = None
for col in ['Date', 'date', 'published_at', 'Published', 'published', 'pubDate', 'timestamp', 'created_at']:
    if col in df.columns:
        date_col = col
        break

if content_col is None:
    print(f"ERROR: Could not find news content column. Available: {list(df.columns)}")
else:
    print(f"OK: Using '{content_col}' column for filtering.")
    if date_col:
        df['Date'] = pd.to_datetime(df[date_col], errors='coerce').dt.strftime('%Y-%m-%d')
        missing_dates = df['Date'].isna().sum()
        if missing_dates:
            print(f"WARN: {missing_dates} rows have invalid dates and will be dropped.")
            df = df.dropna(subset=['Date']).copy()
    else:
        fallback_date = pd.to_datetime(found_path.stat().st_mtime, unit='s').strftime('%Y-%m-%d')
        df['Date'] = fallback_date
        print(
            "WARN: Source dataset has no publication date column. "
            f"Using dataset snapshot date {fallback_date} for all rows."
        )

    df['Headline'] = df[content_col].astype(str)

    for ticker, keywords in target_companies.items():
        # Look for the keywords in the detected content column (case-insensitive)
        pattern = '|'.join(keywords)
        matched_df = df[df[content_col].str.contains(pattern, case=False, na=False)].copy()
        
        # Add a new column so we know which ticker this news belongs to
        matched_df['Ticker'] = ticker
        filtered_data.append(matched_df)

# Combine all the matched data
if filtered_data and any(not d.empty for d in filtered_data):
    final_df = pd.concat(filtered_data, ignore_index=True)
    front_cols = ['Date', 'Ticker', 'Headline']
    remaining_cols = [col for col in final_df.columns if col not in front_cols]
    final_df = final_df[front_cols + remaining_cols]

    # 4. Save the Clean Dataset
    output_filename = "filtered_nifty_news.csv"
    output_path = script_dir / output_filename
    final_df.to_csv(output_path, index=False)
    print(f"SUCCESS: Filtered down to {len(final_df)} highly relevant articles.")
    print(f"Saved as '{output_filename}' in {script_dir}")
else:
    print("WARN: No data was filtered. Check your keywords or 'title' column content.")
