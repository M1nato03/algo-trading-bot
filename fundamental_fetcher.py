"""
fundamental_fetcher.py
======================
Fetches 4 fundamental quality metrics for every stock in approved_universe.json
using yfinance (free, no login, works for NSE/BSE stocks).

Source: yfinance .info dict + .cashflow + .financials statements

Metrics fetched per stock:
  - ROE (%)              → Net Income / Shareholders Equity × 100
  - Debt/Equity ratio    → Total Debt / Total Shareholders Equity
  - OCF / Net Profit     → Operating Cash Flow / Net Income
  - 5-Year EPS CAGR (%)  → CAGR of Diluted EPS over 4 annual periods

Output: fundamentals.json

Usage:
  pip install yfinance rich
  python fundamental_fetcher.py
"""

import json
import time
import math
import numpy as np
import pandas as pd
import yfinance as yf
from rich.console import Console
from rich.table import Table
from rich.progress import track

console = Console()

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------

INPUT_FILE  = "approved_universe.json"
OUTPUT_FILE = "fundamentals.json"

# Polite delay between yfinance API calls
FETCH_DELAY = 1.0


# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def safe_float(val) -> float | None:
    """Convert a value to float, returning None if impossible."""
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def get_row(df: pd.DataFrame, *possible_names) -> pd.Series | None:
    """
    Find a row in a yfinance DataFrame (financials/cashflow/balance_sheet)
    by trying multiple possible index names. Returns the first row found.
    yfinance changed row label naming across versions, so we match flexibly.
    """
    for name in possible_names:
        if name in df.index:
            return df.loc[name]
    # Case-insensitive fallback
    lower_index = {i.lower(): i for i in df.index}
    for name in possible_names:
        if name.lower() in lower_index:
            return df.loc[lower_index[name.lower()]]
    return None


# ---------------------------------------------------------------------------
# PER-STOCK FETCHER
# ---------------------------------------------------------------------------

def fetch_fundamentals(ticker: str) -> dict:
    """
    Fetch and compute the 4 quality metrics for one stock.

    Returns a dict with keys:
      ROE, DebtEquity, OCF_NetProfit, EPS_5yr_CAGR, fetch_status, notes
    """
    result = {
        "ROE":           None,
        "DebtEquity":    None,
        "OCF_NetProfit": None,
        "EPS_5yr_CAGR":  None,
        "fetch_status":  "OK",
        "notes":         [],
    }

    try:
        t = yf.Ticker(ticker)

        # ── 1. info dict (quickest but sometimes sparse for Indian stocks) ──
        info = t.info or {}

        # Debt / Equity from info (yfinance returns as percentage × 100 sometimes)
        de_raw = safe_float(info.get("debtToEquity"))
        if de_raw is not None:
            # yfinance reports D/E × 100 for many tickers (e.g. 35.65 means 0.3565)
            result["DebtEquity"] = round(de_raw / 100.0, 4) if de_raw > 5 else round(de_raw, 4)

        # ── 2. Balance sheet for ROE ─────────────────────────────────────────
        bs = t.balance_sheet   # annual, columns = dates
        if bs is not None and not bs.empty:
            # Net Income from financials
            fin = t.financials
            ni_row = None
            if fin is not None and not fin.empty:
                ni_row = get_row(
                    fin,
                    "Net Income",
                    "Net Income Common Stockholders",
                    "Diluted NI Availto Com Stockholders",
                    "Net Income From Continuing Operation Net Minority Interest",
                )

            # Shareholders Equity
            eq_row = get_row(
                bs,
                "Stockholders Equity",
                "Total Stockholder Equity",
                "Common Stock Equity",
                "Total Equity Gross Minority Interest",
            )

            if ni_row is not None and eq_row is not None:
                # Use most recent year (first column = most recent date)
                ni  = safe_float(ni_row.iloc[0])
                eq  = safe_float(eq_row.iloc[0])
                if ni is not None and eq is not None and eq != 0:
                    result["ROE"] = round((ni / eq) * 100, 2)

        # ── 3. Cash Flow for OCF / Net Profit ───────────────────────────────
        cf = t.cashflow
        fin2 = t.financials

        if cf is not None and not cf.empty and fin2 is not None and not fin2.empty:
            ocf_row = get_row(
                cf,
                "Operating Cash Flow",
                "Cash From Operating Activities",
                "Total Cash From Operating Activities",
                "Cash Flows From Used In Operating Activities Direct Method",
            )
            ni_row2 = get_row(
                fin2,
                "Net Income",
                "Net Income Common Stockholders",
                "Net Income From Continuing Operation Net Minority Interest",
            )

            if ocf_row is not None and ni_row2 is not None:
                ocf = safe_float(ocf_row.iloc[0])
                ni2 = safe_float(ni_row2.iloc[0])
                if ocf is not None and ni2 is not None and ni2 != 0:
                    result["OCF_NetProfit"] = round(ocf / ni2, 4)

        # ── 4. EPS 5-Year CAGR ──────────────────────────────────────────────
        # Use Diluted EPS from financials if available (4 annual columns = ~4Y CAGR)
        fin3 = t.financials
        if fin3 is not None and not fin3.empty:
            eps_row = get_row(
                fin3,
                "Diluted EPS",
                "Basic EPS",
                "Diluted Eps",
                "Basic Eps",
            )
            if eps_row is None:
                # Fall back to computing EPS = Net Income / Shares Outstanding
                ni_r  = get_row(fin3, "Net Income", "Net Income Common Stockholders")
                # Shares Outstanding from info
                shares = safe_float(info.get("sharesOutstanding"))
                if ni_r is not None and shares and shares > 0:
                    eps_series = ni_r / shares
                    eps_row    = eps_series

            if eps_row is not None:
                # yfinance returns annual columns newest→oldest
                vals = [safe_float(v) for v in eps_row.values]
                vals = [v for v in vals if v is not None and v > 0]
                if len(vals) >= 2:
                    newest = vals[0]
                    oldest = vals[-1]
                    n_years = len(vals) - 1          # e.g. 4 years if 5 data points
                    if n_years > 0 and oldest > 0 and newest > 0:
                        cagr = ((newest / oldest) ** (1.0 / n_years) - 1) * 100
                        result["EPS_5yr_CAGR"] = round(cagr, 2)
                    else:
                        result["EPS_5yr_CAGR"] = None

    except Exception as e:
        result["fetch_status"] = "FAILED"
        result["notes"].append(str(e))

    return result


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    console.rule("[bold cyan]Fundamental Fetcher — yfinance Edition[/bold cyan]")
    console.print(
        "\n[dim]Source: Yahoo Finance via yfinance library[/dim]\n"
        "[dim]Metrics: ROE, Debt/Equity, OCF/Net Profit, 5Y EPS CAGR[/dim]\n"
    )

    with open(INPUT_FILE, "r") as f:
        universe: list[str] = json.load(f)

    console.print(f"[green]Loaded {len(universe)} stocks from {INPUT_FILE}[/green]\n")

    results = {}

    for ticker in track(universe, description="Fetching fundamentals..."):
        console.print(f"  📊 [cyan]{ticker}[/cyan]")

        data = fetch_fundamentals(ticker)

        # Pretty status line
        roe_s  = f"ROE={data['ROE']:.1f}%"             if data["ROE"]            is not None else "ROE=N/A"
        de_s   = f"D/E={data['DebtEquity']:.2f}"        if data["DebtEquity"]     is not None else "D/E=N/A"
        ocf_s  = f"OCF/NP={data['OCF_NetProfit']:.2f}"  if data["OCF_NetProfit"]  is not None else "OCF/NP=N/A"
        eps_s  = f"EPS5Y={data['EPS_5yr_CAGR']:.1f}%"  if data["EPS_5yr_CAGR"]   is not None else "EPS5Y=N/A"
        status = "✅" if data["fetch_status"] == "OK" else "❌"

        console.print(f"    {status}  {roe_s}  {de_s}  {ocf_s}  {eps_s}")
        if data["notes"]:
            console.print(f"    [yellow]Note: {data['notes'][0][:80]}[/yellow]")

        results[ticker] = data
        time.sleep(FETCH_DELAY)

    # ── Save JSON ────────────────────────────────────────────────────────────
    with open(OUTPUT_FILE, "w") as f:
        json.dump(results, f, indent=2)

    # ── Summary Table ────────────────────────────────────────────────────────
    console.rule("[bold green]Results Summary[/bold green]")
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Ticker",         style="cyan",    width=20)
    table.add_column("ROE (%)",        justify="right", width=10)
    table.add_column("D/E",            justify="right", width=8)
    table.add_column("OCF/NP",         justify="right", width=8)
    table.add_column("EPS 5Y CAGR",    justify="right", width=14)
    table.add_column("Status",         justify="center",width=8)

    ok_count = 0
    for ticker, m in results.items():
        roe  = f"{m['ROE']:.1f}"         if m["ROE"]            is not None else "-"
        de   = f"{m['DebtEquity']:.2f}"  if m["DebtEquity"]     is not None else "-"
        ocf  = f"{m['OCF_NetProfit']:.2f}" if m["OCF_NetProfit"] is not None else "-"
        eps  = f"{m['EPS_5yr_CAGR']:.1f}%" if m["EPS_5yr_CAGR"] is not None else "-"
        st   = "✅" if m["fetch_status"] == "OK" else "❌"
        if m["fetch_status"] == "OK":
            ok_count += 1
        table.add_row(ticker, roe, de, ocf, eps, st)

    console.print(table)
    console.print(f"\n[bold]Successfully fetched: {ok_count}/{len(universe)}[/bold]")
    console.print(f"[green]✓ Saved to {OUTPUT_FILE}[/green]\n")


if __name__ == "__main__":
    main()
