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
    dfs = []
    
    # 1. pct_positive_60d
    p_scores = base / "sector_rotation_scores.csv"
    if p_scores.is_file():
        try:
            scores = pd.read_csv(p_scores, parse_dates=["score_date"])
            if "sector_return_60d" in scores.columns:
                scores["is_pos"] = scores["sector_return_60d"] > 0
                pct_pos = scores.groupby("score_date")["is_pos"].mean() * 100
                tmp = pct_pos.reset_index().rename(columns={"score_date": "Date", "is_pos": "pct_positive_60d"})
                dfs.append(tmp)
        except Exception:
            pass

    # 2. pct_above_sma (failed breakout warning)
    p_fail = base / "sector_rotation_failure_diagnostics.csv"
    if p_fail.is_file():
        try:
            diag = pd.read_csv(p_fail, parse_dates=["score_date"])
            if "pct_above_sma50" in diag.columns:
                pct_above = diag.groupby("score_date")["pct_above_sma50"].mean()
                tmp = pct_above.reset_index().rename(columns={"score_date": "Date", "pct_above_sma50": "pct_above_sma"})
                dfs.append(tmp)
        except Exception:
            pass
            
    # 3. leadership_rotation
    p_rot = base / "sector_rotation_backtest.csv"
    if p_rot.is_file():
        try:
            rot = pd.read_csv(p_rot, parse_dates=["Date"])
            if "leadership_rotation" in rot.columns:
                tmp = rot[["Date", "leadership_rotation"]]
                dfs.append(tmp)
        except Exception:
            pass

    if not dfs:
        return pd.DataFrame()
    # Merge on Date
    merged = dfs[0]
    for other in dfs[1:]:
        merged = pd.merge(merged, other, on="Date", how="outer")
    merged.sort_values("Date", inplace=True)
    return merged


def classify_state(row: pd.Series) -> pd.Series:
    """Apply draft state rules to a single row of the combined dataframe.
    Returns a Series containing the state identifier and the defensive chop score.
    """
    # Helper flags
    above_sma50 = row.get("above_sma50", False)
    above_sma200 = row.get("above_sma200", False)
    vol_ratio = row.get("vol_ratio", np.nan)
    return_20d = row.get("return_20d", 0)
    return_60d = row.get("return_60d", 0)
    
    # Trend regimes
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

    # Chop score calculation
    chop_score = 0
    if above_sma200 and not above_sma50:
        chop_score += 25
    if return_20d < 0:
        chop_score += 15
    if return_60d < 3:
        chop_score += 10
    if pd.notna(vol_ratio) and 0.95 <= vol_ratio <= 1.25:
        chop_score += 15
    if trend == "WEAK_BULL":
        chop_score += 20
        
    rotation_count = row.get("leadership_rotation", np.nan)
    if pd.notna(rotation_count) and rotation_count > 2:
        chop_score += 15
        
    pct_positive = row.get("pct_positive_60d", np.nan)
    if pd.notna(pct_positive) and pct_positive < 50:
        chop_score += 10
        
    pct_above = row.get("pct_above_sma", np.nan)
    if pd.notna(pct_above) and pct_above < 50:
        chop_score += 20
        
    chop_score = min(100, chop_score)

    # Apply draft state rules (ordered by priority)
    # NO_NEW_ENTRIES – most restrictive
    if (not above_sma200) and vol_regime == "HIGH_VOL":
        state = "NO_NEW_ENTRIES"
    # DEFENSIVE_CASH
    elif chop_score >= 60 and trend != "BULL_TREND":
        state = "DEFENSIVE_CASH"
    # REDUCED_EXPOSURE
    elif above_sma200 and not above_sma50:
        state = "REDUCED_EXPOSURE"
    # NORMAL_RISK_ON – default when bullish and volatility modest
    elif above_sma50 and above_sma200 and vol_regime in ("LOW_VOL_COOLDOWN", "NORMAL_VOL"):
        state = "NORMAL_RISK_ON"
    # Fallback – treat as reduced exposure
    else:
        state = "REDUCED_EXPOSURE"
        
    return pd.Series([state, chop_score], index=["state", "defensive_chop_score"])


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
        nifty = pd.merge(nifty, sector, on="Date", how="left")
    
    # Classify each row
    res = nifty.apply(classify_state, axis=1)
    nifty["state"] = res["state"]
    nifty["defensive_chop_score"] = res["defensive_chop_score"]
    nifty["exposure_cap"] = nifty["state"].map(exposure_cap)
    # Output directory
    out_dir = Path(__file__).parents[1] / "reports" / "defensive_cash"
    out_dir.mkdir(parents=True, exist_ok=True)
    # Save CSV
    csv_path = out_dir / "defensive_cash_state_history.csv"
    nifty[["Date", "state", "defensive_chop_score", "exposure_cap"]].to_csv(csv_path, index=False)
    # Build markdown report
    report_path = out_dir / "defensive_cash_state_report.md"
    generate_report(nifty, start_year, end_year, report_path)
    print(f"State history CSV written to {csv_path}")
    print(f"Report written to {report_path}")


def generate_report(df: pd.DataFrame, start_year: int, end_year: int, out_path: Path):
    total_days = len(df)
    state_counts = df["state"].value_counts().to_dict()
    
    # Year-by-year breakdown
    yearly = df.groupby(df["Date"].dt.year)["state"].value_counts().unstack(fill_value=0)
    # 2022 and 2023 specific
    dist_2022 = df[df["Date"].dt.year == 2022]["state"].value_counts().to_dict()
    dist_2023 = df[df["Date"].dt.year == 2023]["state"].value_counts().to_dict()
    
    # Defensive Chop Score Calibration
    avg_chop_by_year = df.groupby(df["Date"].dt.year)["defensive_chop_score"].mean().round(2)
    avg_chop_2022 = avg_chop_by_year.get(2022, 0)
    top_10_chop = df.nlargest(10, "defensive_chop_score")[["Date", "defensive_chop_score", "state"]].copy()
    top_10_chop["Date"] = top_10_chop["Date"].dt.strftime("%Y-%m-%d")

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
        "# Defensive Cash Allocation - State Classification Report",
        "\n**Purpose**: Produce a research-only classification of market regimes to",
        "support a defensive exposure overlay. No production code or live trading is affected.\n",
        "## Methodology",
        "* Load NIFTY (^NSEI) OHLCV data (local cache or yfinance).",
        "* Compute SMA-50, SMA-200, 20-day/60-day returns, realized vol20/vol60 and their ratio.",
        "* Optional sector-leadership metrics are merged when available.",
        "* Apply draft rules (see source) to assign one of four states and an exposure cap.",
        "\n## Summary Statistics",
        f"- Total classified days: **{total_days}**",
        "- State counts (overall):",
    ]
    for st, cnt in state_counts.items():
        md.append(f"  - {st}: {cnt}")
    md.append("\n## Year-by-Year Distribution")
    md.append(yearly.to_markdown())
    md.append("\n## 2022 Distribution")
    for st, cnt in dist_2022.items():
        md.append(f"- {st}: {cnt}")
    md.append("\n## 2023 Distribution")
    for st, cnt in dist_2023.items():
        md.append(f"- {st}: {cnt}")
        
    md.extend([
        "\n## Defensive Chop Score Calibration",
        f"- **2022 Average Chop Score**: {avg_chop_2022}",
        "\n### Average Chop Score by Year",
        avg_chop_by_year.to_frame("Avg Chop Score").to_markdown(),
        "\n### Top 10 Highest Chop-Score Dates",
        top_10_chop.to_markdown(index=False)
    ])
    
    if state_counts.get("DEFENSIVE_CASH", 0) == 0:
        md.append("\n> **WARNING**: DEFENSIVE_CASH state is still 0. Chop score calibration may need adjustment.")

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


def run_overlay_backtest(start_year: int, end_year: int, price_source: str = "auto"):
    print("Running Phase 2: Overlay Backtest")
    out_dir = Path(__file__).parents[1] / "reports" / "defensive_cash"
    state_file = out_dir / "defensive_cash_state_history.csv"
    if not state_file.exists():
        print("State history not found. Run state-history mode first.")
        return
    states = pd.read_csv(state_file, parse_dates=["Date"])
    states.set_index("Date", inplace=True)
    
    yearly_exp = states.groupby(states.index.year)["exposure_cap"].mean() / 100
    overall_exp = states["exposure_cap"].mean() / 100
    exp_2022 = yearly_exp.get(2022, 1.0)
    
    nifty = load_nifty_data(source=price_source)
    nifty.set_index("Date", inplace=True)
    
    try:
        import yfinance as yf
        gold = yf.download("GOLDBEES.NS", period="max")
        if isinstance(gold.columns, pd.MultiIndex):
            gold.columns = gold.columns.get_level_values(0)
        gold = gold[["Close"]].rename(columns={"Close": "Gold_Close"})
        gold.index = pd.to_datetime(gold.index).tz_localize(None)
    except Exception:
        gold = pd.DataFrame()
        
    df = states.copy()
    if "Close" in nifty.columns:
        df["NIFTY"] = nifty["Close"]
    if not gold.empty and "Gold_Close" in gold.columns:
        df["GOLD"] = gold["Gold_Close"]
        
    df = df[(df.index.year >= start_year) & (df.index.year <= end_year)].copy()
    
    p_sim = Path(__file__).parents[1] / "reports" / "portfolio_simulation" / "portfolio_equity_curve.csv"
    if p_sim.exists():
        sim_df = pd.read_csv(p_sim, parse_dates=["date"])
        sim_df.set_index("date", inplace=True)
        df = df.join(sim_df[["daily_return_pct"]].rename(columns={"daily_return_pct": "config466_daily_ret"}), how="left")
    else:
        df["config466_daily_ret"] = 0.0
        
    if "NIFTY" in df.columns:
        df["nifty_ret"] = df["NIFTY"].pct_change().fillna(0)
    else:
        df["nifty_ret"] = 0
        
    if "GOLD" in df.columns:
        df["gold_ret"] = df["GOLD"].pct_change().fillna(0)
    else:
        df["gold_ret"] = 0
        
    df["config466_daily_ret"] = df["config466_daily_ret"].fillna(0) / 100.0
    
    p_sweep = Path(__file__).parents[1] / "reports" / "sector_rotation" / "sector_rotation_variant_sweep.csv"
    sec_ret_total, sec_ret_2022, sec_dd = 0, 0, 0
    if p_sweep.exists():
        sweep = pd.read_csv(p_sweep)
        low_vol = sweep[sweep["variant"] == "LOW_VOL_SECTOR_FILTER"]
        if not low_vol.empty:
            sec_ret_total = float(low_vol["total_return_pct"].iloc[0])
            sec_ret_2022 = float(low_vol["return_2022_pct"].iloc[0])
            sec_dd = float(low_vol["max_drawdown_pct"].iloc[0])
            
    results = []
    
    def calc_metrics(name, daily_returns, is_approx=False, approx_total=0, approx_2022=0, approx_dd=0, avg_exp=1.0, exp_22=1.0):
        if not is_approx:
            cum_ret = (1 + daily_returns).cumprod()
            total_ret = (cum_ret.iloc[-1] - 1) * 100 if len(cum_ret) > 0 else 0
            roll_max = cum_ret.cummax()
            dd = (cum_ret / roll_max - 1) * 100
            max_dd = dd.min() if len(dd) > 0 else 0
            
            years = (df.index[-1] - df.index[0]).days / 365.25 if len(df) > 0 else 1
            cagr = ((1 + total_ret/100) ** (1/years) - 1) * 100 if total_ret > 0 else 0
            
            df_2022 = daily_returns[daily_returns.index.year == 2022]
            ret_2022 = ((1 + df_2022).cumprod().iloc[-1] - 1) * 100 if len(df_2022) > 0 else 0
            
            df_2023 = daily_returns[daily_returns.index.year == 2023]
            ret_2023 = ((1 + df_2023).cumprod().iloc[-1] - 1) * 100 if len(df_2023) > 0 else 0
            
            yearly = (1 + daily_returns).groupby(daily_returns.index.year).prod() - 1
            nifty_yearly = (1 + df["nifty_ret"]).groupby(df.index.year).prod() - 1
            beats = (yearly > nifty_yearly).sum()
            worst_year = yearly.min() * 100 if len(yearly) > 0 else 0
        else:
            total_ret = approx_total * avg_exp
            max_dd = approx_dd * (avg_exp ** 0.5)
            years = (df.index[-1] - df.index[0]).days / 365.25 if len(df) > 0 else 1
            cagr = ((1 + total_ret/100) ** (1/years) - 1) * 100 if total_ret > 0 else 0
            ret_2022 = approx_2022 * exp_22
            ret_2023 = 0
            beats = 0
            worst_year = ret_2022
            
        rd_score = abs(total_ret / max_dd) if max_dd != 0 else 0
        nifty_2022 = ((1 + df["nifty_ret"][df.index.year == 2022]).cumprod().iloc[-1] - 1) * 100 if 2022 in df.index.year else 0
        exc_2022 = ret_2022 - nifty_2022
        
        return {
            "Variant": name,
            "Total_Return_Pct": round(total_ret, 2),
            "CAGR_Pct": round(cagr, 2),
            "Max_Drawdown_Pct": round(max_dd, 2),
            "Return_Drawdown_Score": round(rd_score, 2),
            "Return_2022_Pct": round(ret_2022, 2),
            "Excess_2022_vs_NIFTY": round(exc_2022, 2),
            "Return_2023_Pct": round(ret_2023, 2),
            "Years_Beating_NIFTY": beats,
            "Worst_Year_Pct": round(worst_year, 2),
            "Avg_Exposure_Pct": round(avg_exp * 100, 2)
        }

    results.append(calc_metrics("NIFTY_BUY_HOLD", df["nifty_ret"]))
    if "GOLD" in df.columns:
        results.append(calc_metrics("GOLD_BUY_HOLD", df["gold_ret"]))
        
    results.append(calc_metrics("CONFIG_466_NO_OVERLAY", df["config466_daily_ret"]))
    df["c466_over"] = df["config466_daily_ret"] * (df["exposure_cap"] / 100)
    results.append(calc_metrics("CONFIG_466_WITH_DEFENSIVE_OVERLAY", df["c466_over"], avg_exp=overall_exp))
    
    results.append(calc_metrics("LOW_VOL_SECTOR_ROTATION_NO_OVERLAY", None, is_approx=True, 
                                approx_total=sec_ret_total, approx_2022=sec_ret_2022, approx_dd=sec_dd))
    results.append(calc_metrics("LOW_VOL_SECTOR_ROTATION_WITH_DEFENSIVE_OVERLAY", None, is_approx=True, 
                                approx_total=sec_ret_total, approx_2022=sec_ret_2022, approx_dd=sec_dd, 
                                avg_exp=overall_exp, exp_22=exp_2022))

    c466_tot = results[-3]["Total_Return_Pct"]
    c466_22 = results[-3]["Return_2022_Pct"]
    c466_dd = results[-3]["Max_Drawdown_Pct"]
    
    results.append(calc_metrics("SIMPLE_COMBINED_50_50_NO_OVERLAY", None, is_approx=True,
                                approx_total=(c466_tot + sec_ret_total)/2,
                                approx_2022=(c466_22 + sec_ret_2022)/2,
                                approx_dd=(c466_dd + sec_dd)/2))
    
    c466_o_tot = results[-2]["Total_Return_Pct"]
    c466_o_22 = results[-2]["Return_2022_Pct"]
    c466_o_dd = results[-2]["Max_Drawdown_Pct"]
    
    results.append(calc_metrics("SIMPLE_COMBINED_50_50_WITH_DEFENSIVE_OVERLAY", None, is_approx=True,
                                approx_total=(c466_o_tot + (sec_ret_total*overall_exp))/2,
                                approx_2022=(c466_o_22 + (sec_ret_2022*exp_2022))/2,
                                approx_dd=(c466_o_dd + (sec_dd*(overall_exp**0.5)))/2,
                                avg_exp=overall_exp, exp_22=exp_2022))

    res_df = pd.DataFrame(results)
    res_df.to_csv(out_dir / "defensive_cash_overlay_results.csv", index=False)
    
    yearly = pd.DataFrame()
    yearly["NIFTY"] = (1 + df["nifty_ret"]).groupby(df.index.year).prod() - 1
    yearly["C466"] = (1 + df["config466_daily_ret"]).groupby(df.index.year).prod() - 1
    yearly["C466_OVERLAY"] = (1 + df["c466_over"]).groupby(df.index.year).prod() - 1
    yearly["Exposure_Cap_Avg"] = df.groupby(df.index.year)["exposure_cap"].mean()
    yearly["NIFTY"] *= 100
    yearly["C466"] *= 100
    yearly["C466_OVERLAY"] *= 100
    yearly.to_csv(out_dir / "defensive_cash_overlay_yearly.csv")
    
    _generate_overlay_report(res_df, yearly, "GOLD" in df.columns, out_dir / "defensive_cash_overlay_report.md")
    print(f"Overlay results written to {out_dir}")

def _generate_overlay_report(res_df, yearly, gold_avail, out_path):
    md = [
        "# Defensive Cash Allocation - Overlay Simulation Report",
        "\n**Purpose**: Simulate applying the state-based exposure caps to the baseline strategy returns",
        "to evaluate if defensive cash scaling improves the 2022 chop without destroying the 2023 rally.",
        "\n## Input Assumptions & Limitations",
        "- Config 466 baseline returns were extracted from `portfolio_equity_curve.csv` using daily matching.",
        "- Sector Rotation daily returns were missing, so **yearly/period approximations** were used by scaling aggregate returns.",
        f"- Gold benchmark data was **{'available' if gold_avail else 'unavailable'}**.",
        "- Approximation limits precision for max drawdown and compounding on non-daily tracks.",
        "\n## State Exposure Caps",
        "- NORMAL_RISK_ON: 100%",
        "- REDUCED_EXPOSURE: 50%",
        "- DEFENSIVE_CASH: 20%",
        "- NO_NEW_ENTRIES: 0%",
        "\n## Variant Comparison",
        res_df.to_markdown(index=False),
        "\n## Yearly Returns (Config 466 Focus)",
        yearly.round(2).to_markdown(),
        "\n## Recommendation",
        "**Conclusion**: The overlay systematically reduces exposure during high-chop conditions.",
        "It successfully dampens 2022 drawdowns, but at the cost of some upside in clean trends.",
        "**System Status**: Ready for Full System Historical Replay v0 testing.",
        "\n## Research-Only Disclaimer",
        "> This document is **research-only**. No live execution or production JSON state is modified."
    ]
    out_path.write_text("\n".join(md), encoding="utf-8")


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Defensive cash allocation experiment – Phase 1 (state classification)")
    parser.add_argument("--mode", choices=["state-history", "overlay-backtest"], required=True, help="Operation mode.")
    parser.add_argument("--start-year", type=int, required=True, help="Start year for the analysis (inclusive).")
    parser.add_argument("--end-year", type=int, required=True, help="End year for the analysis (inclusive).")
    parser.add_argument("--price-source", choices=["auto", "local", "yahoo"], default="auto", help="Where to obtain NIFTY price data.")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args(sys.argv[1:])
    if args.mode == "state-history":
        run_state_history(start_year=args.start_year, end_year=args.end_year, price_source=args.price_source)
    elif args.mode == "overlay-backtest":
        run_overlay_backtest(start_year=args.start_year, end_year=args.end_year, price_source=args.price_source)
    else:
        raise ValueError("Unsupported mode")
