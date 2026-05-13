"""
plot_benchmark.py - Quant Sniper v8 strategy vs Nifty 50 benchmark chart.

Loads walk-forward strategy equity, downloads the matching Nifty 50 index range,
normalizes both curves to 100, calculates CAGR and max drawdown, and saves a
benchmark comparison plot.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

try:
    import yfinance as yf
except ModuleNotFoundError as exc:
    raise SystemExit("Missing dependency: pip install yfinance") from exc


ARCHIVE_DIR = Path(__file__).resolve().parent
EQUITY_FILE = ARCHIVE_DIR / "walk_forward_equity.csv"
OUTPUT_FILE = ARCHIVE_DIR / "benchmark_battle.png"
BENCHMARK_SYMBOL = "^NSEI"


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def load_strategy_equity() -> pd.DataFrame:
    if not EQUITY_FILE.exists():
        raise FileNotFoundError(
            f"Missing equity file: {EQUITY_FILE}. "
            "Run archive/walk_forward_portfolio_sim.py first."
        )

    equity = pd.read_csv(EQUITY_FILE, usecols=["Date", "Total_Equity"])
    equity["Date"] = pd.to_datetime(equity["Date"], errors="coerce").dt.tz_localize(None)
    equity["Total_Equity"] = pd.to_numeric(equity["Total_Equity"], errors="coerce")
    equity = equity.dropna(subset=["Date", "Total_Equity"])
    equity = equity.sort_values("Date").drop_duplicates(subset=["Date"], keep="last")

    if equity.empty:
        raise ValueError("Strategy equity file has no valid Date/Total_Equity rows.")
    return equity


def download_benchmark(start_date: pd.Timestamp, end_date: pd.Timestamp) -> pd.DataFrame:
    # yfinance end date is exclusive, so add one day to include the final equity date.
    benchmark = yf.download(
        BENCHMARK_SYMBOL,
        start=start_date.strftime("%Y-%m-%d"),
        end=(end_date + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
        progress=False,
        auto_adjust=False,
    )
    if benchmark.empty:
        raise RuntimeError(f"yfinance returned no data for {BENCHMARK_SYMBOL}.")

    benchmark = benchmark.reset_index()
    if isinstance(benchmark.columns, pd.MultiIndex):
        benchmark.columns = benchmark.columns.get_level_values(0)
    benchmark["Date"] = pd.to_datetime(benchmark["Date"], errors="coerce").dt.tz_localize(None)
    close_col = "Close" if "Close" in benchmark.columns else "Adj Close"
    benchmark["Nifty_Close"] = pd.to_numeric(benchmark[close_col], errors="coerce")
    benchmark = benchmark[["Date", "Nifty_Close"]].dropna()
    benchmark = benchmark.sort_values("Date").drop_duplicates(subset=["Date"], keep="last")
    return benchmark


def normalize(series: pd.Series) -> pd.Series:
    first_value = float(series.dropna().iloc[0])
    if first_value <= 0:
        raise ValueError("Cannot normalize a series with a non-positive first value.")
    return series / first_value * 100.0


def calculate_cagr(values: pd.Series, dates: pd.Series) -> float:
    clean = pd.DataFrame({"value": values, "date": dates}).dropna()
    if len(clean) < 2:
        return 0.0

    start_value = float(clean["value"].iloc[0])
    end_value = float(clean["value"].iloc[-1])
    years = (clean["date"].iloc[-1] - clean["date"].iloc[0]).days / 365.25
    if start_value <= 0 or years <= 0:
        return 0.0
    return ((end_value / start_value) ** (1 / years) - 1) * 100.0


def calculate_max_drawdown(values: pd.Series) -> float:
    running_max = values.cummax()
    drawdown = values / running_max - 1.0
    return float(drawdown.min() * 100.0)


def build_comparison_frame(strategy: pd.DataFrame, benchmark: pd.DataFrame) -> pd.DataFrame:
    comparison = pd.merge_asof(
        strategy.sort_values("Date"),
        benchmark.sort_values("Date"),
        on="Date",
        direction="backward",
    )
    comparison = comparison.dropna(subset=["Total_Equity", "Nifty_Close"]).copy()
    comparison["Strategy_Normalized"] = normalize(comparison["Total_Equity"])
    comparison["Nifty_Normalized"] = normalize(comparison["Nifty_Close"])
    return comparison


def plot_comparison(comparison: pd.DataFrame, metrics: dict[str, float]) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")
    fig, ax = plt.subplots(figsize=(14, 7))

    ax.plot(
        comparison["Date"],
        comparison["Strategy_Normalized"],
        color="#1f77b4",
        linewidth=2.4,
        label="Strategy",
    )
    ax.plot(
        comparison["Date"],
        comparison["Nifty_Normalized"],
        color="#6b7280",
        linewidth=2.0,
        linestyle="--",
        label="Nifty 50",
    )

    ax.set_title("Quant Sniper v8 Walk-Forward Strategy vs Nifty 50", fontsize=15, weight="bold")
    ax.set_xlabel("Date")
    ax.set_ylabel("Normalized Value (Base = 100)")
    ax.legend(loc="upper left")
    ax.grid(True, alpha=0.3)

    metrics_text = (
        f"Strategy CAGR: {metrics['strategy_cagr']:.2f}%\n"
        f"Strategy Max DD: {metrics['strategy_max_dd']:.2f}%\n"
        f"Nifty CAGR: {metrics['nifty_cagr']:.2f}%\n"
        f"Nifty Max DD: {metrics['nifty_max_dd']:.2f}%"
    )
    ax.text(
        0.02,
        0.73,
        metrics_text,
        transform=ax.transAxes,
        fontsize=10,
        bbox=dict(boxstyle="round,pad=0.45", facecolor="white", edgecolor="#d1d5db", alpha=0.9),
    )

    fig.tight_layout()
    fig.savefig(OUTPUT_FILE, dpi=160)
    plt.show(block=False)
    plt.pause(0.001)
    plt.close(fig)


def main() -> None:
    configure_stdout()
    strategy = load_strategy_equity()
    start_date = strategy["Date"].min()
    end_date = strategy["Date"].max()
    benchmark = download_benchmark(start_date, end_date)
    comparison = build_comparison_frame(strategy, benchmark)

    metrics = {
        "strategy_cagr": calculate_cagr(comparison["Total_Equity"], comparison["Date"]),
        "strategy_max_dd": calculate_max_drawdown(comparison["Total_Equity"]),
        "nifty_cagr": calculate_cagr(comparison["Nifty_Close"], comparison["Date"]),
        "nifty_max_dd": calculate_max_drawdown(comparison["Nifty_Close"]),
    }

    print("=" * 72)
    print(" Quant Sniper v8 - Benchmark Battle")
    print("=" * 72)
    print(f"Date Range       : {comparison['Date'].min().date()} to {comparison['Date'].max().date()}")
    print(f"Strategy CAGR    : {metrics['strategy_cagr']:.2f}%")
    print(f"Strategy Max DD  : {metrics['strategy_max_dd']:.2f}%")
    print(f"Nifty 50 CAGR    : {metrics['nifty_cagr']:.2f}%")
    print(f"Nifty 50 Max DD  : {metrics['nifty_max_dd']:.2f}%")
    print(f"Output           : {OUTPUT_FILE}")
    print("=" * 72)

    plot_comparison(comparison, metrics)


if __name__ == "__main__":
    main()
