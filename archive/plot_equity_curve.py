"""
plot_equity_curve.py - Quant Sniper v8 Equity Curve & Drawdown Analysis

Builds a step-wise realized equity curve from archive/realistic_ledger.csv for
the best threshold from the Phase 12 sweep.

Output:
    archive/equity_curve_threshold_060.png
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ARCHIVE_DIR = Path(__file__).resolve().parent
LEDGER_FILE = ARCHIVE_DIR / "realistic_ledger.csv"
OUTPUT_CHART = ARCHIVE_DIR / "equity_curve_threshold_060.png"

INITIAL_CAPITAL = 1_000_000.0
TARGET_THRESHOLD = 0.60


def load_threshold_ledger() -> pd.DataFrame:
    if not LEDGER_FILE.exists():
        raise FileNotFoundError(
            f"Missing {LEDGER_FILE}. Run archive/realistic_backtester.py first."
        )

    ledger = pd.read_csv(LEDGER_FILE)
    required_columns = [
        "entry_date",
        "exit_date",
        "sweep_threshold",
        "net_pnl",
    ]
    missing = [col for col in required_columns if col not in ledger.columns]
    if missing:
        raise ValueError(f"Ledger is missing required columns: {missing}")

    ledger["entry_date"] = pd.to_datetime(ledger["entry_date"], errors="coerce")
    ledger["exit_date"] = pd.to_datetime(ledger["exit_date"], errors="coerce")
    ledger["sweep_threshold"] = pd.to_numeric(
        ledger["sweep_threshold"],
        errors="coerce",
    )
    ledger["net_pnl"] = pd.to_numeric(ledger["net_pnl"], errors="coerce")

    ledger = ledger.dropna(
        subset=["entry_date", "exit_date", "sweep_threshold", "net_pnl"]
    )
    ledger = ledger[np.isclose(ledger["sweep_threshold"], TARGET_THRESHOLD)].copy()
    ledger = ledger.sort_values(["exit_date", "entry_date", "ticker"]).reset_index(drop=True)

    if ledger.empty:
        raise ValueError(f"No ledger rows found for threshold {TARGET_THRESHOLD:.2f}.")

    return ledger


def build_realized_equity_curve(ledger: pd.DataFrame) -> pd.DataFrame:
    start_date = ledger["entry_date"].min().normalize()
    end_date = ledger["exit_date"].max().normalize()
    timeline = pd.date_range(start=start_date, end=end_date, freq="D")

    daily_realized = (
        ledger.groupby(ledger["exit_date"].dt.normalize())["net_pnl"]
        .sum()
        .reindex(timeline, fill_value=0.0)
    )

    curve = pd.DataFrame(index=timeline)
    curve.index.name = "Date"
    curve["daily_realized_pnl"] = daily_realized
    curve["equity"] = INITIAL_CAPITAL + curve["daily_realized_pnl"].cumsum()
    curve["running_max"] = curve["equity"].cummax()
    curve["drawdown_pct"] = (curve["equity"] / curve["running_max"] - 1.0) * 100.0
    return curve.reset_index()


def plot_curve(curve: pd.DataFrame, final_capital: float, max_drawdown: float) -> None:
    fig, (ax_equity, ax_dd) = plt.subplots(
        2,
        1,
        figsize=(14, 8),
        sharex=True,
        gridspec_kw={"height_ratios": [3, 1]},
    )

    ax_equity.plot(
        curve["Date"],
        curve["equity"],
        color="#0f766e",
        linewidth=2.0,
        label="Realized Equity",
    )
    ax_equity.axhline(
        INITIAL_CAPITAL,
        color="#64748b",
        linestyle="--",
        linewidth=1.0,
        label="Initial Capital",
    )
    ax_equity.set_title(
        f"Quant Sniper v8 Equity Curve - Threshold {TARGET_THRESHOLD:.0%}",
        fontsize=14,
        fontweight="bold",
    )
    ax_equity.set_ylabel("Capital (INR)")
    ax_equity.grid(True, alpha=0.25)
    ax_equity.legend(loc="upper left")

    ax_dd.fill_between(
        curve["Date"],
        curve["drawdown_pct"],
        0,
        color="#dc2626",
        alpha=0.35,
    )
    ax_dd.plot(curve["Date"], curve["drawdown_pct"], color="#991b1b", linewidth=1.0)
    ax_dd.set_ylabel("Drawdown %")
    ax_dd.set_xlabel("Date")
    ax_dd.grid(True, alpha=0.25)

    summary_text = (
        f"Final Capital: INR {final_capital:,.2f}\n"
        f"Max Drawdown: {max_drawdown:.2f}%"
    )
    ax_equity.text(
        0.99,
        0.04,
        summary_text,
        transform=ax_equity.transAxes,
        ha="right",
        va="bottom",
        fontsize=10,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "alpha": 0.85},
    )

    fig.tight_layout()
    fig.savefig(OUTPUT_CHART, dpi=160)
    plt.close(fig)


def main() -> None:
    ledger = load_threshold_ledger()
    curve = build_realized_equity_curve(ledger)

    final_capital = float(curve["equity"].iloc[-1])
    max_drawdown = float(curve["drawdown_pct"].min())

    plot_curve(curve, final_capital, max_drawdown)

    print("=" * 72)
    print(" Quant Sniper v8 - Equity Curve & Drawdown Analysis")
    print("=" * 72)
    print(f"Ledger           : {LEDGER_FILE}")
    print(f"Threshold        : {TARGET_THRESHOLD:.2%}")
    print(f"Trades           : {len(ledger):,}")
    print(f"Start Date       : {curve['Date'].min().date()}")
    print(f"End Date         : {curve['Date'].max().date()}")
    print(f"Final Capital    : INR {final_capital:,.2f}")
    print(f"Maximum Drawdown : {max_drawdown:.2f}%")
    print(f"Chart Saved      : {OUTPUT_CHART}")
    print("=" * 72)


if __name__ == "__main__":
    main()
