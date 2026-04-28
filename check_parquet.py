import pandas as pd
import os

cache = r"e:\Python\python_youtube\project\extended_data_cache"
matches = ["COALINDIA", "DRREDDY", "EICHERMOT", "HEROMOTOCO", "ICICIGI", "MARUTI"]

for name in matches:
    path = os.path.join(cache, f"{name}.parquet")
    df = pd.read_parquet(path)
    total = len(df)
    non_null = df["delivery_pct"].notna().sum()
    print(f"{name:15s}: {total} rows, delivery_pct non-null = {non_null} ({non_null/total*100:.1f}%)")
    if non_null > 0:
        sample = df[df["delivery_pct"].notna()][["date","delivery_pct"]].head(3)
        print(sample.to_string(index=False))

# Also check a non-matching parquet to see if IT has data
others = [f for f in os.listdir(cache) if f.endswith(".parquet") and f.replace(".parquet","") not in matches]
if others:
    path2 = os.path.join(cache, others[0])
    df2 = pd.read_parquet(path2)
    nn2 = df2["delivery_pct"].notna().sum()
    print(f"\nOther file {others[0]}: {len(df2)} rows, delivery_pct non-null = {nn2}")
    if nn2 > 0:
        print(df2[df2["delivery_pct"].notna()][["date","delivery_pct"]].head(3).to_string(index=False))
