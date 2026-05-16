"""Research-only Pool B historical replay from exit-experiment trades.

This script does not place orders, call broker/execution code, mutate
production JSON state, or modify live Pool A/Pool B execution. It builds an
event/cost-basis equity curve from the existing Pool B historical exit
experiment trade file.

Important limitation: the source trade file has entry/exit economics but not a
true daily mark-to-market path for every open position. The resulting curve is
therefore replayable only with assumptions, not a certified production Pool B
historical equity curve.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


SOURCE_TRADES = Path("reports/pool_b_exit_experiments/pool_b_exit_historical_trades.csv")
OUTPUT_DIR = Path("reports/pool_b_replay")


@dataclass
class Position:
    trade_id: int
    ticker: str
    entry_date: pd.Timestamp
    exit_date: pd.Timestamp
    total_cost: float
    proceeds: float
    return_pct: float
    source_row: dict[str, Any]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Research-only Pool B historical replay.")
    parser.add_argument("--initial-capital", type=float, default=500000.0)
    parser.add_argument("--max-open-positions", type=int, default=8)
    parser.add_argument("--source", type=Path, default=SOURCE_TRADES)
    return parser.parse_args()


def load_source_trades(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Pool B historical trade source not found: {path}")
    trades = pd.read_csv(path)
    required = {
        "variant",
        "ticker",
        "entry_date",
        "exit_date",
        "total_cost",
        "proceeds",
        "return_pct",
    }
    missing = required - set(trades.columns)
    if missing:
        raise ValueError(f"Pool B historical trade source missing columns: {sorted(missing)}")
    trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce")
    trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce")
    for col in ["total_cost", "proceeds", "return_pct"]:
        trades[col] = pd.to_numeric(trades[col], errors="coerce")
    trades = trades.dropna(subset=["variant", "ticker", "entry_date", "exit_date", "total_cost", "proceeds"])
    trades = trades[trades["exit_date"] >= trades["entry_date"]].copy()
    return trades.sort_values(["variant", "entry_date", "ticker"]).reset_index(drop=True)


def replay_variant(
    trades: pd.DataFrame,
    variant: str,
    initial_capital: float,
    max_open_positions: int,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    group = trades[trades["variant"] == variant].copy()
    if group.empty:
        return pd.DataFrame(), pd.DataFrame(), {"variant": variant, "status": "NO_TRADES"}

    start = group["entry_date"].min()
    end = group["exit_date"].max()
    timeline = pd.date_range(start, end, freq="D")

    cash = float(initial_capital)
    open_positions: list[Position] = []
    taken_rows: list[dict[str, Any]] = []
    skipped_rows: list[dict[str, Any]] = []
    equity_rows: list[dict[str, Any]] = []
    trade_id = 0

    entries_by_date = {date: block.copy() for date, block in group.groupby("entry_date")}

    for current_date in timeline:
        # Exits first. Source proceeds already includes the experiment's cost/slippage math.
        exiting = [pos for pos in open_positions if pos.exit_date <= current_date]
        for pos in sorted(exiting, key=lambda p: (p.exit_date, p.ticker)):
            cash += pos.proceeds
            record = pos.source_row.copy()
            record.update({
                "replay_trade_id": pos.trade_id,
                "replay_status": "TAKEN",
                "cash_after_exit": round(cash, 2),
            })
            taken_rows.append(record)
        open_positions = [pos for pos in open_positions if pos.exit_date > current_date]

        entries = entries_by_date.get(current_date)
        if entries is not None and not entries.empty:
            entries = entries.sort_values(["return_pct", "ticker"], ascending=[False, True])
            for _, row in entries.iterrows():
                ticker = str(row["ticker"])
                cost = float(row["total_cost"])
                if any(pos.ticker == ticker for pos in open_positions):
                    skipped_rows.append({
                        "variant": variant,
                        "ticker": ticker,
                        "entry_date": current_date.date().isoformat(),
                        "skip_reason": "duplicate_open_ticker",
                        "total_cost": cost,
                    })
                    continue
                if len(open_positions) >= max_open_positions:
                    skipped_rows.append({
                        "variant": variant,
                        "ticker": ticker,
                        "entry_date": current_date.date().isoformat(),
                        "skip_reason": "max_open_positions",
                        "total_cost": cost,
                    })
                    continue
                if cost > cash:
                    skipped_rows.append({
                        "variant": variant,
                        "ticker": ticker,
                        "entry_date": current_date.date().isoformat(),
                        "skip_reason": "insufficient_cash",
                        "total_cost": cost,
                    })
                    continue
                trade_id += 1
                cash -= cost
                open_positions.append(Position(
                    trade_id=trade_id,
                    ticker=ticker,
                    entry_date=current_date,
                    exit_date=pd.Timestamp(row["exit_date"]),
                    total_cost=cost,
                    proceeds=float(row["proceeds"]),
                    return_pct=float(row["return_pct"]),
                    source_row=row.to_dict(),
                ))

        invested_cost_basis = sum(pos.total_cost for pos in open_positions)
        total_equity = cash + invested_cost_basis
        equity_rows.append({
            "date": current_date.date().isoformat(),
            "variant": variant,
            "cash": round(cash, 2),
            "invested_cost_basis": round(invested_cost_basis, 2),
            "open_positions": len(open_positions),
            "total_equity": round(total_equity, 2),
        })

    equity = pd.DataFrame(equity_rows)
    taken = pd.DataFrame(taken_rows)
    skipped = pd.DataFrame(skipped_rows)
    if not equity.empty:
        equity["daily_return_pct"] = equity["total_equity"].pct_change().fillna(0.0) * 100.0
        equity["drawdown_pct"] = (equity["total_equity"] / equity["total_equity"].cummax() - 1.0) * 100.0

    summary = summarize_variant(variant, equity, taken, skipped, initial_capital)
    return equity, pd.concat([taken, skipped], ignore_index=True, sort=False), summary


def summarize_variant(
    variant: str,
    equity: pd.DataFrame,
    taken: pd.DataFrame,
    skipped: pd.DataFrame,
    initial_capital: float,
) -> dict[str, Any]:
    if equity.empty:
        return {"variant": variant, "status": "NO_EQUITY"}
    final_equity = float(equity["total_equity"].iloc[-1])
    total_return = (final_equity / initial_capital - 1.0) * 100.0
    start = pd.Timestamp(equity["date"].iloc[0])
    end = pd.Timestamp(equity["date"].iloc[-1])
    years = max((end - start).days / 365.25, 0.0)
    cagr = ((final_equity / initial_capital) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else np.nan
    max_dd = float(equity["drawdown_pct"].min())
    taken_count = len(taken)
    win_rate = float((pd.to_numeric(taken.get("pnl", pd.Series(dtype=float)), errors="coerce") > 0).mean() * 100.0) if taken_count else np.nan
    return {
        "variant": variant,
        "status": "ASSUMPTION_BASED_CURVE",
        "start_date": start.date().isoformat(),
        "end_date": end.date().isoformat(),
        "rows": len(equity),
        "final_equity": round(final_equity, 2),
        "total_return_pct": round(total_return, 2),
        "cagr_pct": round(cagr, 2) if not pd.isna(cagr) else np.nan,
        "max_drawdown_pct": round(max_dd, 2),
        "trades_taken": taken_count,
        "trades_skipped": len(skipped),
        "win_rate_pct": round(win_rate, 2) if not pd.isna(win_rate) else np.nan,
        "avg_open_positions": round(float(equity["open_positions"].mean()), 2),
        "max_open_positions": int(equity["open_positions"].max()),
    }


def yearly_returns(equity_all: pd.DataFrame) -> pd.DataFrame:
    if equity_all.empty:
        return pd.DataFrame()
    rows: list[dict[str, Any]] = []
    work = equity_all.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce")
    for (variant, year), group in work.groupby(["variant", work["date"].dt.year]):
        group = group.sort_values("date")
        if len(group) < 2:
            continue
        start_equity = float(group["total_equity"].iloc[0])
        end_equity = float(group["total_equity"].iloc[-1])
        rows.append({
            "year": int(year),
            "variant": variant,
            "return_pct": round((end_equity / start_equity - 1.0) * 100.0, 2) if start_equity else np.nan,
            "max_drawdown_pct": round(float(group["drawdown_pct"].min()), 2),
            "avg_open_positions": round(float(group["open_positions"].mean()), 2),
        })
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    work = df.copy().fillna("")
    headers = list(work.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in work.iterrows():
        values = []
        for col in headers:
            val = row[col]
            values.append(f"{val:.2f}" if isinstance(val, float) else str(val))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(summary: pd.DataFrame, yearly: pd.DataFrame, args: argparse.Namespace) -> None:
    report = f"""# Pool B Historical Replay

## Purpose

Build a research-only Pool B equity curve from the existing Pool B exit-experiment trade file.

## Source

- Input: `{args.source}`
- Initial capital: INR {args.initial_capital:,.0f}
- Max open positions: {args.max_open_positions}

## Trust Classification

**Replayable only with assumptions.** This is not live Pool B runtime history and not a true daily MTM curve. It uses historical exit-experiment trades and values open positions at cost basis until the source exit/MTM date.

## Summary

{markdown_table(summary)}

## Yearly Returns

{markdown_table(yearly)}

## Limitations

- Source trades come from `research/pool_b_exit_experiment.py`, not production Pool B execution.
- Emergency vault, exact production cash routing, and daily mark-to-market are not fully represented.
- Same-day candidate ranking uses source return as a deterministic ranking proxy; this is not a deployable selection rule.
- This curve is suitable for architecture planning, not for certifying production Pool B PnL.

## Research-Only Disclaimer

No live trading, broker routing, production JSON state, Pool A/Pool B execution, or approved universe file is modified.
"""
    (OUTPUT_DIR / "pool_b_replay_report.md").write_text(report, encoding="utf-8")


def run_replay(args: argparse.Namespace) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    trades = load_source_trades(args.source)
    equity_frames: list[pd.DataFrame] = []
    replay_trade_frames: list[pd.DataFrame] = []
    summaries: list[dict[str, Any]] = []

    for variant in sorted(trades["variant"].dropna().unique()):
        equity, replay_trades, summary = replay_variant(
            trades,
            variant,
            args.initial_capital,
            args.max_open_positions,
        )
        equity_frames.append(equity)
        replay_trade_frames.append(replay_trades)
        summaries.append(summary)

    equity_all = pd.concat(equity_frames, ignore_index=True) if equity_frames else pd.DataFrame()
    replay_trades_all = pd.concat(replay_trade_frames, ignore_index=True, sort=False) if replay_trade_frames else pd.DataFrame()
    summary = pd.DataFrame(summaries)
    yearly = yearly_returns(equity_all)

    equity_all.to_csv(OUTPUT_DIR / "pool_b_equity_curve.csv", index=False)
    yearly.to_csv(OUTPUT_DIR / "pool_b_yearly_returns.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "pool_b_replay_summary.csv", index=False)
    replay_trades_all.to_csv(OUTPUT_DIR / "pool_b_replay_trades.csv", index=False)
    write_report(summary, yearly, args)

    print("=" * 72)
    print(" Quant Sniper v8 - Pool B Historical Replay")
    print("=" * 72)
    print(f"Source trades : {args.source}")
    print(f"Variants      : {', '.join(summary['variant'].astype(str).tolist()) if not summary.empty else 'None'}")
    if not summary.empty:
        print(summary[["variant", "total_return_pct", "max_drawdown_pct", "trades_taken", "trades_skipped"]].to_string(index=False))
    print(f"Output dir    : {OUTPUT_DIR}")
    print("=" * 72)


def main() -> None:
    run_replay(parse_args())


if __name__ == "__main__":
    main()
