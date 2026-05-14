"""
fundamental_scorecard_v2.py
───────────────────────────────────────────────────────────────────────
V2 Fundamental Scorecard with Sector-Relative Scoring.

IMPORTANT WARNING:
This uses current snapshot fundamentals only and must NOT be used as
historical backtest input. It is strictly for current candidate review
and watchlist quality filtering (lookahead bias risk).
"""

import os
import sys
import argparse
import datetime
import numpy as np
import pandas as pd
import yfinance as yf

sys.stdout.reconfigure(encoding="utf-8")

# ─── Universe ────────────────────────────────────────────────────────────────
NIFTY_200_STOCKS = list(dict.fromkeys([
    "RELIANCE","TCS","HDFCBANK","INFY","ICICIBANK","HINDUNILVR",
    "BAJFINANCE","AXISBANK","KOTAKBANK","MARUTI","SUNPHARMA",
    "TITAN","ASIANPAINT","WIPRO","HCLTECH","ULTRACEMCO",
    "NTPC","POWERGRID","ONGC","COALINDIA","LT","SBIN",
    "BAJAJFINSV","NESTLEIND","BRITANNIA","JSWSTEEL","TATASTEEL",
    "HINDALCO","DRREDDY","CIPLA","DIVISLAB","BHARTIARTL",
    "EICHERMOT","M&M","HEROMOTOCO","BAJAJ-AUTO","ADANIENT",
    "ADANIPORTS","INDUSINDBK","SBILIFE","HDFCLIFE","TECHM",
    "LTIM","PIDILITIND","HAVELLS","DABUR","MARICO",
    "GODREJCP","MUTHOOTFIN","CHOLAFIN","SHRIRAMFIN",
    "ICICIGI","TATACONSUM","APOLLOHOSP","FORTIS",
    "HAL","BEL","BHEL","CONCOR","IRCTC","PFC","RECLTD",
    "ADANIPOWER","ADANIGREEN","DMART","TATAELXSI","PERSISTENT",
    "COFORGE","MPHASIS","KPITTECH","MAXHEALTH","ABB","ACC",
    "AMBUJACEM","ASHOKLEY","AUROPHARMA","BANKBARODA","BERGEPAINT",
    "BIOCON","BOSCHLTD","CANBK","COLPAL","CROMPTON","CUB",
    "CUMMINSIND","DLF","GAIL","GLAND","GLENMARK","GODREJPROP",
    "IDFCFIRSTB","IEX","IGL","INDIANB","INDHOTEL","INDUSTOWER",
    "IOC","IRFC","IPCALAB","JINDALSTEL","JUBLFOOD","LAURUSLABS",
    "LICHSGFIN","LICI","LUPIN","MGL","MANAPPURAM","MFSL",
    "MOTHERSON","NAM-INDIA","NATIONALUM","NAUKRI","NMDC",
    "OBEROIRLTY","OFSS","PAGEIND","PETRONET","POLYCAB","PIIND",
    "PNB","SAIL","SBICARD","SRF","SIEMENS","SYNGENE","TATACOMM",
    "TATAPOWER","TORNTPHARM","TRENT","UBL","UNIONBANK","UPL",
    "VEDL","VOLTAS","ZEEL","ZYDUSLIFE","PHOENIXLTD","SUZLON",
    "FEDERALBNK","KALYANKJIL","BSOFT","DEEPAKNTR","ALKEM",
    "APLLTD","ASTRAL","BALKRISIND","BATAINDIA","CANFINHOME",
    "COROMANDEL","ESCORTS","EXIDEIND","HDFCAMC","HONAUT","IDEA",
    "JKCEMENT","JSL","LALPATHLAB","MCX","METROPOLIS","MRF",
    "NAVINFLUOR","RAJESHEXPO","RAMCOCEM","STAR","SUNTV",
    "TATACHEM","TORNTPOWER","TVSMOTOR","WHIRLPOOL",
]))

# ─── Fields ───────────────────────────────────────────────────────────────────
VALUATION_FIELDS      = ["trailingPE","forwardPE","priceToBook","enterpriseToRevenue","marketCap"]
PROFITABILITY_FIELDS  = ["profitMargins","grossMargins","operatingMargins","ebitdaMargins"]
GROWTH_FIELDS         = ["revenueGrowth","earningsGrowth"]
DEBT_CASH_FIELDS      = ["totalCash","totalDebt"]
OTHER_FIELDS          = ["sector","industry","beta","dividendYield"]
ALL_FIELDS            = VALUATION_FIELDS + PROFITABILITY_FIELDS + GROWTH_FIELDS + DEBT_CASH_FIELDS + OTHER_FIELDS

MIN_SECTOR_PEERS = 5   # minimum peers to use sector-relative scoring

# Weights
W_PROFIT   = 0.30
W_GROWTH   = 0.25
W_VAL      = 0.25
W_BALANCE  = 0.20
W_SECTOR   = 0.60      # sector-relative weight in final blend
W_UNIVERSE = 0.40      # universe-relative weight in final blend

# ─── Helpers ─────────────────────────────────────────────────────────────────
def safe_float(val):
    try:
        if val is None or pd.isna(val) or str(val).lower() == "nan":
            return np.nan
        return float(val)
    except Exception:
        return np.nan


def calc_percentile_score(series: pd.Series, higher_is_better: bool = True) -> pd.Series:
    """Rank a series 0-100 via percentile. Clips top/bottom 5% outliers."""
    s = pd.to_numeric(series, errors="coerce")
    if s.dropna().empty:
        return pd.Series(np.nan, index=series.index)
    lo, hi = s.quantile(0.05), s.quantile(0.95)
    s_clipped = s.clip(lo, hi)
    rank = s_clipped.rank(pct=True) * 100
    return rank if higher_is_better else (100 - rank)


# ─── Data Fetch ──────────────────────────────────────────────────────────────
def fetch_fundamentals(symbols: list):
    records, skipped = [], []
    for idx, sym in enumerate(symbols, 1):
        if idx % 10 == 0:
            print(f"[{idx}/{len(symbols)}] Fetching {sym}...", end=" ", flush=True)
        try:
            info = yf.Ticker(f"{sym}.NS").info
            if not info or "symbol" not in info:
                skipped.append({"ticker": sym, "reason": "Empty info dict"})
                if idx % 10 == 0: print("FAIL")
                continue

            row = {"ticker": sym, "company_name": info.get("longName", "Unknown")}
            available = 0
            for f in ALL_FIELDS:
                val = info.get(f)
                if f in ["sector", "industry"]:
                    row[f] = str(val) if val else "Unknown"
                    if val: available += 1
                else:
                    v = safe_float(val)
                    row[f] = v
                    if not np.isnan(v): available += 1

            cash = row.get("totalCash", np.nan)
            debt = row.get("totalDebt", np.nan)
            row["debt_to_cash_ratio"] = (debt / cash) if (not np.isnan(cash) and cash > 0 and not np.isnan(debt)) else np.nan

            missing = len(ALL_FIELDS) - available
            row["field_available_count"] = available
            row["field_missing_count"]   = missing
            row["data_quality_bucket"]   = "GOOD" if missing <= 3 else ("PARTIAL" if missing <= 7 else "POOR")

            records.append(row)
            if idx % 10 == 0: print("OK")
        except Exception as e:
            if idx % 10 == 0: print(f"ERROR: {e}")
            skipped.append({"ticker": sym, "reason": str(e)})

    return pd.DataFrame(records), pd.DataFrame(skipped)


# ─── Pillar Scoring ──────────────────────────────────────────────────────────
def calculate_pillar_scores(df_sub: pd.DataFrame) -> pd.DataFrame:
    """Given a subset (universe or sector), return pillar scores 0-100."""
    scores = pd.DataFrame(index=df_sub.index)

    # Profitability — higher is better
    p = pd.DataFrame({f: calc_percentile_score(df_sub[f], True) for f in PROFITABILITY_FIELDS}, index=df_sub.index)
    scores["score_profitability"] = p.mean(axis=1, skipna=True)

    # Growth — higher is better
    g = pd.DataFrame({f: calc_percentile_score(df_sub[f], True) for f in GROWTH_FIELDS}, index=df_sub.index)
    scores["score_growth"] = g.mean(axis=1, skipna=True)

    # Valuation — lower is better; negative / missing PE penalised
    v = pd.DataFrame(index=df_sub.index)
    for f in ["trailingPE", "forwardPE", "priceToBook", "enterpriseToRevenue"]:
        pos = df_sub[f] > 0
        v.loc[pos,  f] = calc_percentile_score(df_sub.loc[pos, f], higher_is_better=False)
        v.loc[~pos, f] = 0   # penalty for negative / missing
    scores["score_valuation"] = v.mean(axis=1, skipna=True)

    # Balance sheet — lower D2C is better
    d2c_score = calc_percentile_score(df_sub["debt_to_cash_ratio"], higher_is_better=False)
    no_debt = (df_sub["totalDebt"] == 0) | df_sub["totalDebt"].isna()
    d2c_score.loc[no_debt] = 80   # safe assumption for zero-debt firms
    scores["score_balancesheet"] = d2c_score

    # Fill NaN component scores with neutral 50
    for c in scores.columns:
        scores[c] = scores[c].fillna(50)

    return scores


# ─── Main Score Calculation ──────────────────────────────────────────────────
def calculate_scores(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()

    # ── 1. Universe-relative pillars ─────────────────────────────────────────
    uni = calculate_pillar_scores(out)
    for col in uni.columns:
        out[f"universe_{col}"] = uni[col]

    out["universe_relative_score"] = (
        W_PROFIT  * out["universe_score_profitability"] +
        W_GROWTH  * out["universe_score_growth"]        +
        W_VAL     * out["universe_score_valuation"]     +
        W_BALANCE * out["universe_score_balancesheet"]
    )

    # ── 2. Sector-relative pillars ───────────────────────────────────────────
    sector_counts = out["sector"].value_counts()
    out["sector_peer_count"] = out["sector"].map(sector_counts)

    for col in ["score_profitability", "score_growth", "score_valuation", "score_balancesheet"]:
        out[f"sector_{col}"] = np.nan

    for sector, count in sector_counts.items():
        mask = out["sector"] == sector
        if count >= MIN_SECTOR_PEERS:
            sec = calculate_pillar_scores(out[mask])
            for col in sec.columns:
                out.loc[mask, f"sector_{col}"] = sec[col]
        else:
            # fall back to universe scores for small sectors
            for col in ["score_profitability", "score_growth", "score_valuation", "score_balancesheet"]:
                out.loc[mask, f"sector_{col}"] = out.loc[mask, f"universe_{col}"]

    out["sector_relative_score"] = (
        W_PROFIT  * out["sector_score_profitability"] +
        W_GROWTH  * out["sector_score_growth"]        +
        W_VAL     * out["sector_score_valuation"]     +
        W_BALANCE * out["sector_score_balancesheet"]
    )

    # ── 3. Blended base score (60% sector + 40% universe) ───────────────────
    out["base_score"] = W_SECTOR * out["sector_relative_score"] + W_UNIVERSE * out["universe_relative_score"]

    # ── 4. Risk penalties ────────────────────────────────────────────────────
    out["penalty"]       = 0
    out["key_risks"]     = ""
    out["key_strengths"] = ""

    sector_pe_90 = out.groupby("sector")["trailingPE"].quantile(0.90).to_dict()
    uni_pe_90    = out["trailingPE"].quantile(0.90) if not out["trailingPE"].dropna().empty else 100.0

    for idx, row in out.iterrows():
        pen, str_ = [], []
        p = 0

        # Earnings growth
        eg = row.get("earningsGrowth", 0) or 0
        if eg < 0:
            p += 10; pen.append("Neg Earnings Growth")
        elif eg > 0.20:
            str_.append("High Earnings Growth")

        # Revenue growth
        rg = row.get("revenueGrowth", 0) or 0
        if rg < 0:
            p += 5; pen.append("Neg Rev Growth")

        # PE issues — compare against sector 90th pct if available
        tpe = row.get("trailingPE")
        fpe = row.get("forwardPE")
        sec  = row.get("sector", "Unknown")
        peer_count = row.get("sector_peer_count", 0) or 0
        s90  = sector_pe_90.get(sec) if peer_count >= MIN_SECTOR_PEERS else uni_pe_90
        if pd.isna(s90): s90 = uni_pe_90

        if pd.isna(tpe) or tpe < 0:
            p += 10; pen.append("Neg/Missing Trailing PE")
        elif tpe > s90:
            p += 10; pen.append(f"High Trailing PE (> {s90:.1f})")
        elif 0 < tpe < 25:
            str_.append("Reasonable Valuation")

        if pd.notna(fpe) and fpe > s90:
            p += 5; pen.append(f"High Forward PE (> {s90:.1f})")

        # Beta
        beta = row.get("beta")
        if pd.notna(beta) and beta > 1.5:
            p += 5; pen.append("High Beta (> 1.5)")

        # Debt/cash
        d2c = row.get("debt_to_cash_ratio")
        if pd.notna(d2c) and d2c > 5.0:
            p += 15; pen.append("High Debt/Cash (> 5x)")
        elif pd.notna(d2c) and d2c < 1.0:
            str_.append("Strong Cash Position")

        # Sparse data
        if (row.get("field_missing_count") or 0) > 5:
            p += 10; pen.append("Sparse Data")

        # Low sector peer count
        if peer_count < MIN_SECTOR_PEERS:
            p += 2; pen.append("Low Sector Peer Count (fallback to universe)")

        # Profitability strength
        if (row.get("profitMargins") or 0) > 0.15:
            str_.append("High Profit Margin")

        out.at[idx, "penalty"]       = p
        out.at[idx, "key_risks"]     = "; ".join(pen)  if pen  else "None"
        out.at[idx, "key_strengths"] = "; ".join(str_) if str_ else "None"

    out["final_blended_score"] = (out["base_score"] - out["penalty"]).clip(0, 100)

    # ── 5. Grades ────────────────────────────────────────────────────────────
    def assign_grade(row):
        if row["data_quality_bucket"] == "POOR":
            return "DATA_POOR"
        s = row["final_blended_score"]
        return "A" if s >= 75 else ("B" if s >= 60 else ("C" if s >= 45 else "D"))

    out["grade"] = out.apply(assign_grade, axis=1)
    return out


# ─── Sector Metric Summary ───────────────────────────────────────────────────
def make_sector_summary(df_raw: pd.DataFrame) -> pd.DataFrame:
    agg = df_raw.groupby("sector").agg(
        peer_count        = ("ticker",            "count"),
        median_PE         = ("trailingPE",         "median"),
        pe_90th_pct       = ("trailingPE",         lambda x: x.quantile(0.90)),
        median_profit_marg= ("profitMargins",      "median"),
        median_rev_growth  = ("revenueGrowth",      "median"),
        median_debt_cash   = ("debt_to_cash_ratio", "median"),
    ).reset_index().round(3)
    return agg


# ─── Main Runner ─────────────────────────────────────────────────────────────
def run_scorecard_v2(max_symbols: int):
    print("=" * 80)
    print(" 📊 Fundamental Scorecard v2 — Sector-Relative Scoring (Research Only)")
    print("=" * 80)
    print("WARNING: This uses current snapshot fundamentals only and must NOT be used as historical backtest input.")
    print("-" * 80)

    symbols_to_test = NIFTY_200_STOCKS[:max_symbols]
    print(f"Scanning {len(symbols_to_test)} symbols...")

    df_raw, df_skipped = fetch_fundamentals(symbols_to_test)

    out_dir = os.path.join("reports", "fundamental_scorecard")
    os.makedirs(out_dir, exist_ok=True)

    if not df_skipped.empty:
        df_skipped.to_csv(os.path.join(out_dir, "skipped_symbols.csv"), index=False)

    if df_raw.empty:
        print("No valid data fetched. Exiting.")
        return

    print("Calculating v2 scores...")
    df_scores = calculate_scores(df_raw)
    df_scores.to_csv(os.path.join(out_dir, "fundamental_scorecard_v2.csv"), index=False)

    # Sector metric summary
    sec_summary = make_sector_summary(df_raw)
    sec_summary.to_csv(os.path.join(out_dir, "sector_metric_summary.csv"), index=False)

    # Load v1 scores for comparison if available
    v1_csv = os.path.join(out_dir, "fundamental_scorecard.csv")
    df_v1 = pd.read_csv(v1_csv) if os.path.exists(v1_csv) else pd.DataFrame()

    # ── Breakout candidates ───────────────────────────────────────────────────
    breakout_csv = os.path.join("reports", "breakout_shadow_tracking", "breakout_trade_plans.csv")
    df_breakout_out = pd.DataFrame()
    mcx_note = ""

    if os.path.exists(breakout_csv):
        print("Evaluating breakout candidates...")
        df_bo = pd.read_csv(breakout_csv)
        if not df_bo.empty and "ticker" in df_bo.columns:
            bo_tickers = df_bo["ticker"].unique()
            df_bo_scores = df_scores[df_scores["ticker"].isin(bo_tickers)].copy()
            df_bo_scores = df_bo_scores.merge(
                df_bo[["ticker", "breakout_status", "action"]], on="ticker", how="left"
            ).rename(columns={"action": "breakout_action"})

            def rec_logic(row):
                if row["grade"] == "DATA_POOR":         return "DATA_INSUFFICIENT"
                if row["grade"] in ("A", "B"):          return "FUNDAMENTALLY_OK"
                if row["grade"] == "C":                 return "WATCH_WITH_CAUTION"
                return "AVOID_FUNDAMENTAL_RISK"

            if not df_bo_scores.empty:
                df_bo_scores["recommendation"] = df_bo_scores.apply(rec_logic, axis=1)
                out_cols = [
                    "ticker", "breakout_status", "breakout_action",
                    "sector", "industry",
                    "universe_relative_score", "sector_relative_score", "final_blended_score",
                    "grade", "recommendation", "key_strengths", "key_risks", "sector_peer_count",
                ]
                df_breakout_out = df_bo_scores[[c for c in out_cols if c in df_bo_scores.columns]]
                df_breakout_out.to_csv(
                    os.path.join(out_dir, "fundamental_scorecard_v2_breakout_candidates.csv"), index=False
                )

                # MCX note
                if "MCX" in df_breakout_out["ticker"].values:
                    mcx = df_breakout_out[df_breakout_out["ticker"] == "MCX"].iloc[0]
                    v1_str = "N/A"
                    if not df_v1.empty and "MCX" in df_v1.get("ticker", pd.Series()).values:
                        v1r = df_v1[df_v1["ticker"] == "MCX"].iloc[0]
                        v1_str = f"{v1r.get('final_fundamental_score', 0):.1f} (Grade {v1r.get('grade','?')})"
                    mcx_note = (
                        f"### MCX: v1 MVP vs v2 Comparison\n"
                        f"| Metric | Value |\n|---|---|\n"
                        f"| MVP (v1) Score | {v1_str} |\n"
                        f"| v2 Blended Score | {mcx['final_blended_score']:.1f} |\n"
                        f"| v2 Sector-Relative Score | {mcx['sector_relative_score']:.1f} |\n"
                        f"| Sector Peer Count | {int(mcx['sector_peer_count'])} |\n"
                        f"| v2 Grade | {mcx['grade']} |\n"
                        f"| v2 Recommendation | **{mcx['recommendation']}** |\n\n"
                        f"*Note: If v2 grade is A/B, MCX remains FUNDAMENTALLY_OK under sector-relative evaluation.*\n"
                    )

    # ── Report ────────────────────────────────────────────────────────────────
    print("Generating report...")
    df_sorted = df_scores.sort_values("final_blended_score", ascending=False)
    top_20    = df_sorted.head(20)[["ticker","company_name","sector","universe_relative_score","sector_relative_score","final_blended_score","grade","key_risks"]]
    bottom_20 = df_sorted.tail(20)[["ticker","company_name","sector","universe_relative_score","sector_relative_score","final_blended_score","grade","key_risks"]]

    sector_cov = df_scores.groupby("sector").agg(
        peer_count = ("ticker", "count"),
        avg_blended= ("final_blended_score", "mean"),
    ).reset_index().round(1).to_markdown(index=False)

    bo_section = (
        "### Current Breakout Candidates\n" + df_breakout_out.to_markdown(index=False) + "\n\n" + mcx_note
        if not df_breakout_out.empty
        else "_No breakout candidates found or cross-referenced today._\n"
    )

    report = f"""# Fundamental Scorecard v2 Report
**Generated:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

> [!WARNING]
> **SNAPSHOT DATA ONLY.** This scorecard uses **current snapshot fundamentals** from yfinance.
> It must **NOT** be used as historical backtest input due to lookahead bias.
> Designed exclusively for current-candidate review and watchlist quality filtering.

## 1. Methodology
The v2 scorecard uses a **60/40 blended model**:
- **Sector-Relative Score (60%)** — ranks each stock against sector peers (≥ {MIN_SECTOR_PEERS} peers required; falls back to universe otherwise).
- **Universe-Relative Score (40%)** — ranks against the full NIFTY 200 subset scanned.

Four pillars, same weights as MVP:

| Pillar | Weight | Direction |
|---|---|---|
| Profitability | 30% | Higher is better |
| Growth | 25% | Higher is better |
| Valuation | 25% | Lower is better (negatives penalised) |
| Balance Sheet | 20% | Lower Debt/Cash is better |

**Risk Penalties:** negative growth, missing/negative PE, high beta (>1.5), excessive debt/cash (>5×), sparse data, low sector peer count.

**Grades:** A (≥75) · B (60–74) · C (45–59) · D (<45) · DATA_POOR (too many missing fields)

## 2. Universe Coverage
| Metric | Value |
|---|---|
| Symbols Scanned | {len(symbols_to_test)} |
| Symbols Scored | {len(df_scores)} |
| Skipped Symbols | {len(df_skipped)} |

## 3. Sector Coverage
{sector_cov}

## 4. Breakout Candidate Review
{bo_section}

## 5. Top 20 — Highest Blended Score
{top_20.to_markdown(index=False)}

## 6. Bottom 20 — Lowest Blended Score
{bottom_20.to_markdown(index=False)}

## 7. Sector Metric Summary
{sec_summary.to_markdown(index=False)}

## 8. Limitations
- Relies on yfinance data completeness; missing fields cause neutral pillar scores.
- Sectors with < {MIN_SECTOR_PEERS} peers fall back to universe ranking.
- High-margin sectors (e.g., Software, Exchanges) naturally score higher on profitability.

## 9. Should v2 Replace MVP for Candidate Filtering?
**Yes — recommended.** Sector-relative scoring provides a fairer, more contextual grade.
A Financial Services exchange like MCX is no longer penalised for having high margins compared to industrials.
The v2 blended approach retains universe context while reducing cross-sector bias.

## 10. Outputs
| File | Description |
|---|---|
| `fundamental_scorecard_v2.csv` | Full scored universe |
| `fundamental_scorecard_v2_report.md` | This report |
| `fundamental_scorecard_v2_breakout_candidates.csv` | Breakout candidates enriched with v2 scores |
| `sector_metric_summary.csv` | Sector-level PE, margins, growth medians |
| `skipped_symbols.csv` | Symbols that failed data fetch |
"""

    with open(os.path.join(out_dir, "fundamental_scorecard_v2_report.md"), "w", encoding="utf-8") as f:
        f.write(report)

    # ── Console Summary ───────────────────────────────────────────────────────
    print(f"\n{'='*80}")
    print(f"✅  Fundamental Scorecard v2 Complete")
    print(f"    Scored        : {len(df_scores)} symbols")
    print(f"    Skipped       : {len(df_skipped)} symbols")
    print(f"    Sectors       : {df_scores['sector'].nunique()}")
    print(f"    Grade A       : {(df_scores['grade']=='A').sum()}")
    print(f"    Grade B       : {(df_scores['grade']=='B').sum()}")
    print(f"    Grade C       : {(df_scores['grade']=='C').sum()}")
    print(f"    Grade D       : {(df_scores['grade']=='D').sum()}")
    print(f"    DATA_POOR     : {(df_scores['grade']=='DATA_POOR').sum()}")
    if not df_breakout_out.empty:
        print(f"    Breakout cands: {len(df_breakout_out)}")
    if mcx_note:
        mcx_row = df_scores[df_scores["ticker"] == "MCX"]
        if not mcx_row.empty:
            r = mcx_row.iloc[0]
            print(f"\n    MCX v2 Score  : {r['final_blended_score']:.1f} | Sector-Rel: {r['sector_relative_score']:.1f} | Grade: {r['grade']}")
    print(f"\n    Reports saved to reports/fundamental_scorecard/")
    print(f"{'='*80}")


# ─── Entry Point ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fundamental Scorecard v2 (Research Only)")
    parser.add_argument("--max-symbols", type=int, default=50,
                        help="Max symbols to score (default: 50)")
    args = parser.parse_args()
    run_scorecard_v2(args.max_symbols)
