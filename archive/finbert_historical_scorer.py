import pandas as pd
import time
from pathlib import Path
from transformers import pipeline

# Define paths
script_dir = Path(__file__).parent.resolve()
input_file = script_dir / "filtered_nifty_news.csv"
output_file = script_dir / "scored_historical_news.csv"

def main():
    print("Starting FinBERT Historical Scorer...")
    
    if not input_file.exists():
        print(f"ERROR: Could not find input file: {input_file}")
        return

    print(f"Loading data from {input_file.name}...")
    try:
        df = pd.read_csv(input_file)
    except Exception as e:
        print(f"ERROR: Failed to read CSV: {e}")
        return

    if df.empty:
        print("ERROR: DataFrame is empty. No articles to score.")
        return

    # Auto-detect Headline column (fallback for safety)
    headline_col = None
    for col in ['Headline', 'headline', 'title', 'Title', 'text']:
        if col in df.columns:
            headline_col = col
            break

    # CRITICAL: Preserve publication date for downstream T-1 sentiment lag.
    # Without this column the XGBoost fusion matrix cannot prevent look-ahead bias.
    date_col = None
    for col in ['Date', 'date', 'published_at', 'Published', 'published', 'pubDate', 'timestamp', 'created_at']:
        if col in df.columns:
            date_col = col
            break

    ticker_col = None
    for col in ['Ticker', 'ticker', 'Symbol', 'symbol']:
        if col in df.columns:
            ticker_col = col
            break
            
    if not headline_col:
        print(f"ERROR: Could not find a suitable headline column. Available columns: {list(df.columns)}")
        return

    if not ticker_col:
        print(f"ERROR: Could not find a ticker column. Available columns: {list(df.columns)}")
        return

    if date_col:
        df[date_col] = pd.to_datetime(df[date_col], errors='coerce')
        invalid_dates = df[date_col].isna().sum()
        if invalid_dates:
            print(f"WARN: Dropping {invalid_dates} rows with invalid/missing publication dates.")
            df = df.dropna(subset=[date_col]).copy()

        if df.empty:
            print("ERROR: No rows remain after date validation.")
            return

        df['Date'] = df[date_col].dt.strftime('%Y-%m-%d')
    else:
        fallback_date = pd.to_datetime(input_file.stat().st_mtime, unit='s').strftime('%Y-%m-%d')
        print(
            "WARN: Input has no publication date column. "
            f"Using input file snapshot date {fallback_date} for all rows. "
            "Re-run filter_news.py to preserve source dates when available."
        )
        df['Date'] = fallback_date

    df['Ticker'] = df[ticker_col].astype(str).str.strip().str.upper()

    print("Initializing FinBERT Pipeline... (this may take a moment to load model weights)")
    start_time = time.time()
    try:
        model_path = str(script_dir / "finbert_model")
        nlp = pipeline("text-classification", model=model_path, top_k=None)
    except Exception as e:
        print(f"ERROR: Failed to initialize pipeline: {e}")
        return
    print(f"Pipeline initialized in {round(time.time() - start_time, 2)} seconds.")

    # Prepare lists to hold new column data
    finbert_pos = []
    finbert_neg = []
    finbert_neu = []
    net_sentiment = []

    total_articles = len(df)
    print(f"Starting scoring loop for {total_articles} articles...")

    for index, row in df.iterrows():
        headline = row[headline_col]
        
        # Print progress periodically
        if (index + 1) % 25 == 0 or index == 0 or index == total_articles - 1:
            print(f"Scoring article {index + 1}/{total_articles}...")
            
        pos_prob, neg_prob, neu_prob = 0.0, 0.0, 0.0
        
        # Safely handle missing or non-string headlines
        if pd.isna(headline) or not isinstance(headline, str) or not headline.strip():
            print(f"WARN: Skipping empty/invalid headline at row {index}")
            finbert_pos.append(pos_prob)
            finbert_neg.append(neg_prob)
            finbert_neu.append(neu_prob)
            net_sentiment.append(0.0)
            continue

        try:
            # Perform inference. Truncating to 512 roughly to avoid model max length errors.
            # Using text string slice as rough character limit. 
            # (Note: real token limit is 512 tokens, ~1500-2000 chars is a safe fallback).
            safe_headline = headline[:1500] 
            results = nlp(safe_headline)
            
            # top_k=None returns a list of dictionaries inside a list: [[{'label': 'positive', 'score': 0.8}, ...]]
            scores = results[0]
            for score_dict in scores:
                label = score_dict['label']
                score = score_dict['score']
                if label == 'positive':
                    pos_prob = score
                elif label == 'negative':
                    neg_prob = score
                elif label == 'neutral':
                    neu_prob = score
                    
        except Exception as e:
            print(f"WARN: Error scoring row {index}: {e}")
            
        # Calculate Net Sentiment
        net_score = pos_prob - neg_prob
        
        finbert_pos.append(pos_prob)
        finbert_neg.append(neg_prob)
        finbert_neu.append(neu_prob)
        net_sentiment.append(net_score)

    # Add new columns to DataFrame
    df['FinBERT_Pos'] = finbert_pos
    df['FinBERT_Neg'] = finbert_neg
    df['FinBERT_Neu'] = finbert_neu
    df['Net_Sentiment'] = net_sentiment

    # Keep the supervised fusion contract obvious and stable.
    front_cols = ['Date', 'Ticker', 'Net_Sentiment']
    remaining_cols = [col for col in df.columns if col not in front_cols]
    df = df[front_cols + remaining_cols]

    print("Scoring complete. Saving augmented dataset...")
    try:
        df.to_csv(output_file, index=False)
        print(f"SUCCESS: Augmented data saved to {output_file.name}")
    except Exception as e:
        print(f"ERROR: Failed to save CSV: {e}")

if __name__ == "__main__":
    main()
