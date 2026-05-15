# research/defensive_cash_allocation_experiment.py
"""Defensive Cash Allocation – Phase 1 (State Classification)

This script is **research‑only**. It classifies each trading day into one of four
market states that later can be used as an exposure‑governor for other alpha
models.

Features
--------
* Loads NIFTY (^NSEI) price data – uses a local CSV cache if present, otherwise
  downloads via yfinance.
* Computes SMA‑50, SMA‑200, 20‑day and 60‑day returns, and realized volatility.
* Optionally enriches the dataset with sector‑leadership metrics when the
  `reports/sector_rotation/` CSV files are available. Missing files are handled
  gracefully.
* Applies the draft state‑rules described in the design document and assigns an
  exposure cap (0‑100 %).
* Writes two artefacts:
  - `reports/defensive_cash/defensive_cash_state_history.csv`
  - `reports/defensive_cash/defensive_cash_state_report.md`

Command‑line usage
------------------
```bash
python research/defensive_cash_allocation_experiment.py \
    --mode state-history \
    --start-year 2021 \
    --end-year 2026 \
    --price-source auto
```
The script validates arguments, runs the classification, and produces the
outputs. No live‑trading, broker calls, or production JSON modifications are
performed.
"""

import argparse
import os
import sys
from pathlib import Path
from datetime import datetime
import pandas as pd
import numpy as np

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


def load_nifty_data(source: str = "auto") -> pd.DataFrame:
    """Load NIFTY price data from local cache or yfinance."""
    cache_path = Path("data/nifty_daily.csv")
    if source == "local" or (source == "auto" and cache_path.exists()):
        return pd.read_csv(cache_path, parse_dates=["Date"])
    import yfinance as yf
    df = yf.download("^NSEI", period="max")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.reset_index(inplace=True)
    return df


def normalize_ohlcv_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure standard naming for OHLCV columns."""
    df = df.copy()
    df.columns = [c.split('_')[0].capitalize() for c in df.columns]
    return df


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add SMA, returns and volatility columns to the NIFTY dataframe.
    The dataframe must contain a 'Close' column and a DateTime index called 'Date'."""
    df = normalize_ohlcv_columns(df)
    if "Close" not in df.columns:
        raise ValueError("Dataframe must contain 'Close' column")
    
    df = df.copy()
    df["Close"] = pd.to_numeric(df["Close"])
    df.set_index("Date", inplace=True)
    # Simple moving averages
    df["sma50"] = df["Close"].rolling(window=50, min_periods=1).mean()
    df["sma200"] = df["Close"].rolling(window=200, min_periods=1).mean()
    # Returns (percentage)
    df["return_20d"] = df["Close"].pct_change(periods=20) * 100
    df["return_60d"] = df["Close"].pct_change(periods=60) * 100
    # Realized volatility - standard deviation of log returns
    log_ret = np.log(df["Close"] / df["Close"].shift(1))
    df["vol20"] = log_ret.rolling(window=20, min_periods=1).std() * np.sqrt(252) * 100
    df["vol60"] = log_ret.rolling(window=60, min_periods=1).std() * np.sqrt(252) * 100
    df["vol_ratio"] = df["vol20"] / df["vol60"]
    # Boolean flags for SMA relationship
    df["above_sma50"] = df["Close"] > df["sma50"]
    df["above_sma200"] = df["Close"] > df["sma200"]
    return df.reset_index()


def load_sector_metrics() -> pd.DataFrame:
    """Attempt to load optional sector rotation metrics.
    Returns a DataFrame indexed by Date with the optional columns. If the files are
    missing, an empty DataFrame is returned and the script continues.
    """
    base = Path(__file__).parents[1] / "reports" / "sector_rotation"
    # Expected filenames – we only need a minimal set for the state rules
    files = {
        "leadership_rotation": "sector_rotation_backtest.csv",
        "pct_positive_60d": "sector_rotation_scores.csv",
        "pct_above_sma": "sector_rotation_failure_diagnostics.csv",
    }
    dfs = []
    for col, fname in files.items():
        p = base / fname
        if p.is_file():
            try:
                tmp = pd.read_csv(p, parse_dates=["Date"])
                # Standardise column name – expect a column matching the key
                # If not present, skip.
                if col in tmp.columns:
                    tmp = tmp[["Date", col]].rename(columns={col: col})
                    dfs.append(tmp)
                elif "value" in tmp.columns:
                    tmp = tmp[["Date", "value"]].rename(columns={"value": col})
                    dfs.append(tmp)
            except Exception:
                # Silently ignore corrupted files – they are optional.
                continue
    if not dfs:
        return pd.DataFrame()
    # Merge on Date
    merged = dfs[0]
    for other in dfs[1:]:
        merged = pd.merge(merged, other, on="Date", how="outer")
    merged.sort_values("Date", inplace=True)
    return merged


def classify_state(row: pd.Series) -> str:
    """Apply draft state rules to a single row of the combined dataframe.
    Returns one of the four state identifiers.
    """
    # Helper flags
    above_sma50 = row.get("above_sma50", False)
    above_sma200 = row.get("above_sma200", False)
    vol_ratio = row.get("vol_ratio", np.nan)
    # Trend regimes (derived but kept simple for classification)
    if above_sma200 and above_sma50:
        trend = "BULL_TREND"
    elif above_sma200 and not above_sma50:
        trend = "WEAK_BULL"
    else:
        trend = "BEAR_OR_CORRECTION"

    # Volatility regime based on ratio (rough heuristic)
    if pd.isna(vol_ratio):
        vol_regime = "UNKNOWN"
    elif vol_ratio < 0.9:
        vol_regime = "LOW_VOL_COOLDOWN"
    elif vol_ratio <= 1.15:
        vol_regime = "NORMAL_VOL"
    else:
        vol_regime = "HIGH_VOL"

    # Optional sector metrics – default to safe values if missing
    rotation_count = row.get("leadership_rotation", 0)
    pct_positive = row.get("pct_positive_60d", 100)  # assume healthy if missing

    # Apply draft state rules (ordered by priority)
    # NO_NEW_ENTRIES – most restrictive
    if (not above_sma200) and vol_regime == "HIGH_VOL":
        return "NO_NEW_ENTRIES"
    # DEFENSIVE_CASH
    if above_sma200 and not above_sma50 and vol_regime in ("NORMAL_VOL", "HIGH_VOL"):
        if rotation_count > 2 or pct_positive < 50:
            return "DEFENSIVE_CASH"
    # REDUCED_EXPOSURE
    if above_sma200 and not above_sma50:
        return "REDUCED_EXPOSURE"
    # NORMAL_RISK_ON – default when bullish and volatility modest
    if above_sma50 and above_sma200 and vol_regime in ("LOW_VOL_COOLDOWN", "NORMAL_VOL"):
        return "NORMAL_RISK_ON"
    # Fallback – treat as reduced exposure
    return "REDUCED_EXPOSURE"


def exposure_cap(state: str) -> int:
    """Return exposure cap (percentage of baseline) for a given state."""
    caps = {
        "NORMAL_RISK_ON": 100,
        "REDUCED_EXPOSURE": 50,
        "DEFENSIVE_CASH": 20,
        "NO_NEW_ENTRIES": 0,
    }
    return caps.get(state, 0)


def run_state_history(start_year: int, end_year: int, price_source: str = "auto"):
    # Load data
    nifty = load_nifty_data(source=price_source)
    nifty = compute_indicators(nifty)
    # Filter by date range
    nifty = nifty[(nifty["Date"].dt.year >= start_year) & (nifty["Date"].dt.year <= end_year)].copy()
    # Load optional sector metrics and merge
    sector = load_sector_metrics()
    if not sector.empty:
        sector = sector.rename(columns={c: c for c in sector.columns if c != "Date"})
        nifty = pd.merge(nifty, sector, on="Date", how="left")
    # Classify each row
    nifty["state"] = nifty.apply(classify_state, axis=1)
    nifty["exposure_cap"] = nifty["state"].map(exposure_cap)
    # Output directory
    out_dir = Path(__file__).parents[1] / "reports" / "defensive_cash"
    out_dir.mkdir(parents=True, exist_ok=True)
    # Save CSV
    csv_path = out_dir / "defensive_cash_state_history.csv"
    nifty[["Date", "state", "exposure_cap"]].to_csv(csv_path, index=False)
    # Build markdown report
    report_path = out_dir / "defensive_cash_state_report.md"
    generate_report(nifty, start_year, end_year, report_path)
    print(f"State history CSV written to {csv_path}")
    print(f"Report written to {report_path}")


def generate_report(df: pd.DataFrame, start_year: int, end_year: int, out_path: Path):
    total_days = len(df)
    state_counts = df["state"].value_counts().to_dict()
    # Year‑by‑year breakdown
    yearly = df.groupby(df["Date"].dt.year)["state"].value_counts().unstack(fill_value=0)
    # 2022 specific
    df_2022 = df[df["Date"].dt.year == 2022]
    dist_2022 = df_2022["state"].value_counts().to_dict()
    # Example dates (first occurrence per state)
    examples = {}
    for st in ["NORMAL_RISK_ON", "REDUCED_EXPOSURE", "DEFENSIVE_CASH", "NO_NEW_ENTRIES"]:
        tmp = df[df["state"] == st]
        if not tmp.empty:
            examples[st] = tmp.iloc[0]["Date"].strftime("%Y-%m-%d")
        else:
            examples[st] = "-"
    # Markdown composition
    md = [
        "# Defensive Cash Allocation – State Classification Report",
        "\n**Purpose**: Produce a research‑only classification of market regimes to\n" +
        "support a defensive exposure overlay. No production code or live trading is affected.\n",
        "## Methodology",
        "* Load NIFTY (^NSEI) OHLCV data (local cache or yfinance).",
        "* Compute SMA‑50, SMA‑200, 20‑day/60‑day returns, realized vol20/vol60 and their ratio.",
        "* Optional sector‑leadership metrics are merged when available.",
        "* Apply draft rules (see source) to assign one of four states and an exposure cap.",
        "\n## Summary Statistics",
        f"- Total classified days: **{total_days}**",
        "- State counts (overall):",
    ]
    for st, cnt in state_counts.items():
        md.append(f"  - {st}: {cnt}")
    md.append("\n## Year‑by‑Year Distribution")
    md.append(yearly.to_markdown())
    md.append("\n## 2022 Distribution")
    for st, cnt in dist_2022.items():
        md.append(f"- {st}: {cnt}")
    md.append("\n## Example Dates (first occurrence per state)")
    for st, date in examples.items():
        md.append(f"- {st}: {date}")

    md.extend([
        "\n## Limitations",
        "- The classifier uses simple SMA and volatility heuristics; more sophisticated regime",
        "  detection may be added later.",
        "- Sector metrics are optional and, when missing, default to neutral values.",
        "- No look-ahead bias is introduced - all indicators are based on data available up to the current date.",
        "\n## Research-Only Disclaimer",
        "> This document and the accompanying script are **research-only**. They do not",
        "  modify any production JSON, affect Pool A or Pool B execution, or trigger live",
        "  orders. Use the outputs solely for back-testing and analysis.",
        "\n## Next Step",
        "Overlay the generated state series on Config 466 and Low-Vol Sector Rotation back-tests to evaluate",
        "the defensive cash exposure impact."
    ])
    out_path.write_text("\n".join(md), encoding="utf-8")


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Defensive cash allocation experiment – Phase 1 (state classification)")
    parser.add_argument("--mode", choices=["state-history"], required=True, help="Operation mode – currently only state-history is implemented.")
    parser.add_argument("--start-year", type=int, required=True, help="Start year for the analysis (inclusive).")
    parser.add_argument("--end-year", type=int, required=True, help="End year for the analysis (inclusive).")
    parser.add_argument("--price-source", choices=["auto", "local", "yahoo"], default="auto", help="Where to obtain NIFTY price data.")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args(sys.argv[1:])
    if args.mode == "state-history":
        run_state_history(start_year=args.start_year, end_year=args.end_year, price_source=args.price_source)
    else:
        raise ValueError("Unsupported mode")
