"""
quality_filter.py
=================
Reads fundamentals.json (produced by fundamental_fetcher.py) and applies
the four Quality-Momentum guardrails validated in our W7-8 research:

  ✅ ROE              > 15%   (high return on equity — profitable business)
  ✅ Debt/Equity      < 0.5   (low leverage — financial safety)
  ✅ OCF/Net Profit   > 0.70  (real cash backing the earnings — not accounting tricks)
  ✅ 5-Year EPS CAGR  > 0%    (growing earnings — avoid value traps)

Stocks passing ALL four filters are written to filtered_universe.json.
This file feeds directly into our momentum engine as a quality-screened
version of the investment universe.

Usage:
  python quality_filter.py
  (Run AFTER fundamental_fetcher.py has generated fundamentals.json)
"""

import json
from rich.console import Console
from rich.table import Table

console = Console()

# ---------------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------------

INPUT_FILE  = "fundamentals.json"
OUTPUT_FILE = "filtered_universe.json"

# Quality thresholds (from W7-8 factor research)
THRESHOLDS = {
    "ROE":           (">",  15.0),   # ROE must be > 15%
    "DebtEquity":    ("<",   0.5),   # D/E must be < 0.5
    "OCF_NetProfit": (">",   0.70),  # OCF/NP must be > 0.70
    "EPS_5yr_CAGR":  (">",   0.0),   # 5Y EPS CAGR must be > 0%
}

# Names for display
METRIC_LABELS = {
    "ROE":           "ROE (%)",
    "DebtEquity":    "Debt/Equity",
    "OCF_NetProfit": "OCF/Net Profit",
    "EPS_5yr_CAGR":  "5Y EPS CAGR (%)",
}


# ---------------------------------------------------------------------------
# FILTER LOGIC
# ---------------------------------------------------------------------------

def passes_threshold(value: float | None, operator: str, threshold: float) -> bool:
    """Check a single metric against its threshold. None = FAIL (conservative)."""
    if value is None:
        return False   # Missing data = conservative rejection
    if operator == ">":
        return value > threshold
    elif operator == "<":
        return value < threshold
    return False


def evaluate_stock(metrics: dict) -> tuple[bool, dict]:
    """
    Apply all 4 quality filters to a stock's metrics dict.

    Returns:
      (passes: bool, breakdown: dict)
      breakdown maps each metric to {"value": float|None, "passes": bool}
    """
    breakdown = {}
    all_pass  = True

    for key, (op, thresh) in THRESHOLDS.items():
        val     = metrics.get(key)
        passed  = passes_threshold(val, op, thresh)
        if not passed:
            all_pass = False
        breakdown[key] = {"value": val, "passes": passed}

    return all_pass, breakdown


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    console.rule("[bold cyan]Quality Filter — Applying W7-8 Factor Guardrails[/bold cyan]")

    # Print the active thresholds
    console.print("\n[bold yellow]Active Quality Thresholds:[/bold yellow]")
    for key, (op, thresh) in THRESHOLDS.items():
        label = METRIC_LABELS[key]
        sign  = ">" if op == ">" else "<"
        console.print(f"  {label:<22} {sign} {thresh}")
    console.print()

    # Load fundamentals
    try:
        with open(INPUT_FILE, "r") as f:
            fundamentals: dict = json.load(f)
    except FileNotFoundError:
        console.print(f"[red]ERROR: {INPUT_FILE} not found.[/red]")
        console.print("[yellow]Run fundamental_fetcher.py first to generate it.[/yellow]")
        return

    total        = len(fundamentals)
    passed_tickers  = []
    failed_tickers  = []
    results_log     = {}

    for ticker, metrics in fundamentals.items():
        # Skip stocks where fetch completely failed (all metrics are None)
        if metrics.get("fetch_status") == "FAILED":
            console.print(f"  ⚠️  [yellow]{ticker}[/yellow] — skipped (fetch failed)")
            failed_tickers.append(ticker)
            continue

        passes, breakdown = evaluate_stock(metrics)

        results_log[ticker] = {
            "passes_quality": passes,
            "breakdown":      breakdown,
        }

        if passes:
            passed_tickers.append(ticker)

    # ── Rich Table ──────────────────────────────────────────────────────────
    console.rule("[bold green]Quality Filter Results[/bold green]")

    table = Table(show_header=True, header_style="bold magenta", title="Quality Screen")
    table.add_column("Ticker",         style="cyan",    width=18)
    table.add_column("ROE (>15%)",     justify="center", width=12)
    table.add_column("D/E (<0.5)",     justify="center", width=12)
    table.add_column("OCF/NP (>0.70)", justify="center", width=15)
    table.add_column("EPS5Y (>0%)",    justify="center", width=13)
    table.add_column("RESULT",         justify="center", width=10)

    def fmt(bk_item: dict, pct: bool = False) -> str:
        """Format a breakdown item as value + pass/fail icon."""
        val    = bk_item["value"]
        passed = bk_item["passes"]
        icon   = "✅" if passed else "❌"
        if val is None:
            return f"{icon} N/A"
        suffix = "%" if pct else ""
        return f"{icon} {val:.1f}{suffix}"

    for ticker, res in results_log.items():
        bk  = res["breakdown"]
        row_result = "[bold green]PASS[/bold green]" if res["passes_quality"] else "[red]FAIL[/red]"
        table.add_row(
            ticker,
            fmt(bk["ROE"],           pct=True),
            fmt(bk["DebtEquity"],    pct=False),
            fmt(bk["OCF_NetProfit"], pct=False),
            fmt(bk["EPS_5yr_CAGR"],  pct=True),
            row_result,
        )

    console.print(table)

    # ── Save filtered universe ──────────────────────────────────────────────
    with open(OUTPUT_FILE, "w") as f:
        json.dump(passed_tickers, f, indent=2)

    # ── Final summary ───────────────────────────────────────────────────────
    fetch_ok    = total - len(failed_tickers)
    passed_count = len(passed_tickers)
    failed_count = fetch_ok - passed_count

    console.rule("[bold]Final Summary[/bold]")
    console.print(f"\n  Total stocks in universe  : [cyan]{total}[/cyan]")
    console.print(f"  Fetch failures (skipped)  : [yellow]{len(failed_tickers)}[/yellow]")
    console.print(f"  Evaluated against filters : [cyan]{fetch_ok}[/cyan]")
    console.print(f"  [bold green]✅ PASSED all 4 filters   : {passed_count} / {fetch_ok}[/bold green]")
    console.print(f"  [red]❌ FAILED one or more     : {failed_count}[/red]")

    if passed_tickers:
        console.print(f"\n  [bold green]Quality universe saved to {OUTPUT_FILE}[/bold green]")
        console.print(f"  Stocks: {', '.join(passed_tickers)}")
    else:
        console.print(
            "\n  [bold red]⚠️  No stocks passed all filters.[/bold red]\n"
            "  Consider relaxing thresholds or re-running the fetcher.\n"
            "  This can also happen if fundamentals.json has many N/A values\n"
            "  (Screener.in sometimes requires login for certain metrics)."
        )

    console.print()


if __name__ == "__main__":
    main()
