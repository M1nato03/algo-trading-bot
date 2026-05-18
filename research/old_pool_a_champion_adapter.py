"""Research-only Old Pool A Champion adapter v0.

This script converts the old Quant Sniper v8 walk-forward artifacts into a
normalized adapter interface for future research/router work. It does not call
broker routing, place orders, mutate production JSON state, modify Pool A/Pool B
execution, or touch approved_universe.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
DOCS = ROOT / "docs" / "strategy_dossiers"
REPORTS = ROOT / "reports"
OUTPUT_DIR = REPORTS / "pool_a_champion_adapter"

TRADES_FILE = ARCHIVE / "walk_forward_trades.csv"
EQUITY_FILE = ARCHIVE / "walk_forward_equity.csv"
REALISTIC_LEDGER_FILE = ARCHIVE / "realistic_ledger.csv"
OOS_SIGNALS_FILE = ARCHIVE / "walk_forward_oos_signals.parquet"
MASTER_HISTORY_FILE = ARCHIVE / "nifty50_master_history.parquet"
EDGE_AUDIT_FILE = DOCS / "OLD_WALK_FORWARD_EDGE_AUDIT.md"
INTEGRATION_DESIGN_FILE = DOCS / "OLD_POOL_A_CHAMPION_INTEGRATION_DESIGN.md"

BULL_BUY_THRESHOLD = 0.50
BEAR_BUY_THRESHOLD = 0.65
MIN_ENTRY_VOLUME = 500_000
RISK_PER_TRADE_PCT = 0.02
MAX_POSITION_FRACTION = 0.20
TAKE_PROFIT_MULTIPLIER = 3.0
STOP_LOSS_MULTIPLIER = 2.0
HOLD_DAYS = 20
SMA_WINDOW = 200

NORMALIZED_COLUMNS = [
    "date",
    "candidate_symbol",
    "probability_score",
    "regime_state",
    "threshold_used",
    "entry_allowed",
    "position_size",
    "stop_loss",
    "take_profit",
    "time_exit",
    "volume_veto_result",
    "risk_allocation_used",
    "exit_reason",
    "trade_return_pct",
    "holding_period_days",
    "reason_codes",
    "source_file",
    "data_quality",
]


def rel_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def clean_ticker(value: Any) -> str:
    return str(value).strip().replace(".NS", "").replace(".BO", "").upper()


def read_csv_safe(path: Path) -> tuple[pd.DataFrame, str]:
    if not path.exists():
        return pd.DataFrame(), "missing"
    if path.stat().st_size <= 2:
        return pd.DataFrame(), "empty"
    try:
        return pd.read_csv(path), "loaded"
    except Exception as exc:  # pragma: no cover - defensive reporting path
        return pd.DataFrame(), f"failed: {exc}"


def read_parquet_safe(path: Path) -> tuple[pd.DataFrame, str]:
    if not path.exists():
        return pd.DataFrame(), "missing"
    if path.stat().st_size <= 2:
        return pd.DataFrame(), "empty"
    try:
        return pd.read_parquet(path), "loaded"
    except Exception as exc:
        return pd.DataFrame(), f"failed: {exc}"


def format_float(value: Any, digits: int = 4) -> Any:
    if pd.isna(value):
        return pd.NA
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return pd.NA


def threshold_code(regime: Any, threshold: Any) -> str:
    regime_str = str(regime).upper()
    try:
        threshold_float = float(threshold)
    except (TypeError, ValueError):
        threshold_float = np.nan
    if regime_str == "BULL" or np.isclose(threshold_float, BULL_BUY_THRESHOLD, equal_nan=False):
        return "BULL_THRESHOLD_050"
    if regime_str == "BEAR" or np.isclose(threshold_float, BEAR_BUY_THRESHOLD, equal_nan=False):
        return "BEAR_THRESHOLD_065"
    return "THRESHOLD_UNKNOWN"


def volume_veto(volume: Any) -> str:
    if pd.isna(volume):
        return "UNKNOWN_VOLUME"
    try:
        return "PASS_VOLUME_VETO" if float(volume) >= MIN_ENTRY_VOLUME else "FAIL_VOLUME_VETO"
    except (TypeError, ValueError):
        return "UNKNOWN_VOLUME"


def join_codes(codes: list[str]) -> str:
    return "|".join(code for code in codes if code)


def build_decisions_from_trades(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame(columns=NORMALIZED_COLUMNS)

    required = {"entry_date", "ticker", "entry_probability", "entry_threshold"}
    missing = sorted(required - set(trades.columns))
    if missing:
        raise ValueError(f"{rel_path(TRADES_FILE)} is missing required columns: {missing}")

    df = trades.copy()
    df["entry_date"] = pd.to_datetime(df["entry_date"], errors="coerce")
    for col in [
        "entry_probability",
        "entry_threshold",
        "shares",
        "initial_stop_loss_price",
        "stop_loss_price",
        "take_profit_price",
        "entry_volume",
        "risk_amount",
        "risk_per_share",
        "capital_cap",
        "entry_value",
        "net_pnl",
        "holding_days",
    ]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    rows: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        volume_result = volume_veto(row.get("entry_volume", np.nan))
        threshold = row.get("entry_threshold", np.nan)
        probability = row.get("entry_probability", np.nan)
        threshold_pass = (
            pd.notna(probability)
            and pd.notna(threshold)
            and float(probability) >= float(threshold)
        )
        regime = row.get("entry_regime", "UNKNOWN")
        stop_loss = row.get("initial_stop_loss_price", row.get("stop_loss_price", np.nan))
        trade_return_pct = np.nan
        if pd.notna(row.get("entry_value", np.nan)) and float(row.get("entry_value", 0.0)) != 0:
            trade_return_pct = float(row.get("net_pnl", 0.0)) / float(row["entry_value"]) * 100.0

        risk_parts = []
        if pd.notna(row.get("risk_amount", np.nan)):
            risk_parts.append(f"risk_amount={float(row['risk_amount']):.2f}")
        if pd.notna(row.get("risk_per_share", np.nan)):
            risk_parts.append(f"risk_per_share={float(row['risk_per_share']):.4f}")
        if pd.notna(row.get("capital_cap", np.nan)):
            risk_parts.append(f"capital_cap={float(row['capital_cap']):.2f}")
        risk_parts.extend(
            [
                f"risk_pct={RISK_PER_TRADE_PCT:.2%}",
                f"max_position_fraction={MAX_POSITION_FRACTION:.2%}",
            ]
        )

        codes = [
            "EXECUTED_FROM_WALK_FORWARD_TRADE_LOG",
            "PASS_PROBABILITY_GATE" if threshold_pass else "FAIL_PROBABILITY_GATE",
            volume_result,
            "PASS_PORTFOLIO_CAP",
            "ATR_SIZE_APPLIED",
            threshold_code(regime, threshold),
            "RANKED_BY_PROBABILITY",
        ]
        if pd.notna(row.get("exit_reason", pd.NA)):
            codes.append(f"EXIT_{str(row['exit_reason']).upper()}")

        rows.append(
            {
                "date": row["entry_date"].date().isoformat() if pd.notna(row["entry_date"]) else "",
                "candidate_symbol": clean_ticker(row.get("ticker", "")),
                "probability_score": format_float(probability, 6),
                "regime_state": str(regime).upper() if pd.notna(regime) else "UNKNOWN",
                "threshold_used": format_float(threshold, 4),
                "entry_allowed": True,
                "position_size": int(row["shares"]) if pd.notna(row.get("shares", np.nan)) else pd.NA,
                "stop_loss": format_float(stop_loss, 4),
                "take_profit": format_float(row.get("take_profit_price", np.nan), 4),
                "time_exit": f"{HOLD_DAYS}_TRADING_DAYS",
                "volume_veto_result": volume_result,
                "risk_allocation_used": "; ".join(risk_parts),
                "exit_reason": row.get("exit_reason", "UNKNOWN"),
                "trade_return_pct": format_float(trade_return_pct, 4),
                "holding_period_days": int(row["holding_days"]) if pd.notna(row.get("holding_days", np.nan)) else pd.NA,
                "reason_codes": join_codes(codes),
                "source_file": rel_path(TRADES_FILE),
                "data_quality": "EXECUTED_TRADE_RECONSTRUCTED_FROM_WALK_FORWARD_LOG",
            }
        )

    return pd.DataFrame(rows, columns=NORMALIZED_COLUMNS)


def add_signal_regime_context(signals: pd.DataFrame, history: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    if signals.empty:
        warnings.append("OOS signal parquet unavailable; signal-level candidate universe was not reconstructed.")
        return pd.DataFrame(columns=NORMALIZED_COLUMNS), warnings
    if history.empty:
        warnings.append("Master history parquet unavailable; signal-level regime and volume gates were not reconstructed.")
        return pd.DataFrame(columns=NORMALIZED_COLUMNS), warnings

    required_signal_cols = {"Date", "Ticker", "Close", "ATR_14", "Probability"}
    required_history_cols = {"Date", "Ticker", "Close", "Volume"}
    missing_signals = sorted(required_signal_cols - set(signals.columns))
    missing_history = sorted(required_history_cols - set(history.columns))
    if missing_signals:
        warnings.append(f"OOS signals missing columns: {missing_signals}")
        return pd.DataFrame(columns=NORMALIZED_COLUMNS), warnings
    if missing_history:
        warnings.append(f"Master history missing columns: {missing_history}")
        return pd.DataFrame(columns=NORMALIZED_COLUMNS), warnings

    sig = signals.copy()
    px = history.copy()
    sig["Date"] = pd.to_datetime(sig["Date"], errors="coerce").dt.tz_localize(None)
    px["Date"] = pd.to_datetime(px["Date"], errors="coerce").dt.tz_localize(None)
    sig["Ticker"] = sig["Ticker"].map(clean_ticker)
    px["Ticker"] = px["Ticker"].map(clean_ticker)

    for col in ["Close", "ATR_14", "Probability"]:
        sig[col] = pd.to_numeric(sig[col], errors="coerce")
    for col in ["Close", "Volume"]:
        px[col] = pd.to_numeric(px[col], errors="coerce")

    px = px.dropna(subset=["Date", "Ticker", "Close"]).sort_values(["Ticker", "Date"])
    px["SMA_200"] = px.groupby("Ticker", observed=True)["Close"].transform(
        lambda series: series.rolling(SMA_WINDOW, min_periods=SMA_WINDOW).mean()
    )
    px["Dist_SMA_200"] = (px["Close"] - px["SMA_200"]) / px["SMA_200"]
    trend = px[["Date", "Ticker", "Volume", "SMA_200", "Dist_SMA_200"]].copy()

    sig = sig.merge(trend, on=["Date", "Ticker"], how="left")
    sig["regime_state"] = np.where(
        sig["Dist_SMA_200"].isna(),
        "UNKNOWN",
        np.where(sig["Dist_SMA_200"] > 0, "BULL", "BEAR"),
    )
    sig["threshold_used"] = np.where(
        sig["regime_state"] == "BULL",
        BULL_BUY_THRESHOLD,
        np.where(sig["regime_state"] == "BEAR", BEAR_BUY_THRESHOLD, np.nan),
    )
    sig["volume_veto_result"] = sig["Volume"].map(volume_veto)
    sig["entry_allowed"] = (
        sig["Probability"].ge(sig["threshold_used"])
        & sig["Volume"].ge(MIN_ENTRY_VOLUME)
        & sig["threshold_used"].notna()
    )
    sig["stop_loss"] = sig["Close"] - (STOP_LOSS_MULTIPLIER * sig["ATR_14"])
    sig["take_profit"] = sig["Close"] + (TAKE_PROFIT_MULTIPLIER * sig["ATR_14"])

    rows: list[dict[str, Any]] = []
    for _, row in sig.sort_values(["Date", "Probability"], ascending=[True, False]).iterrows():
        probability = row.get("Probability", np.nan)
        threshold = row.get("threshold_used", np.nan)
        threshold_pass = (
            pd.notna(probability)
            and pd.notna(threshold)
            and float(probability) >= float(threshold)
        )
        volume_result = row.get("volume_veto_result", "UNKNOWN_VOLUME")
        codes = [
            "OOS_SIGNAL_GATE_RECONSTRUCTION",
            "PASS_PROBABILITY_GATE" if threshold_pass else "FAIL_PROBABILITY_GATE",
            volume_result,
            threshold_code(row.get("regime_state", "UNKNOWN"), threshold),
            "RANKED_BY_PROBABILITY",
            "ENTRY_ALLOWED_GATE_ONLY" if bool(row.get("entry_allowed", False)) else "ENTRY_REJECTED_GATE_ONLY",
        ]
        rows.append(
            {
                "date": row["Date"].date().isoformat() if pd.notna(row["Date"]) else "",
                "candidate_symbol": clean_ticker(row.get("Ticker", "")),
                "probability_score": format_float(probability, 6),
                "regime_state": row.get("regime_state", "UNKNOWN"),
                "threshold_used": format_float(threshold, 4),
                "entry_allowed": bool(row.get("entry_allowed", False)),
                "position_size": pd.NA,
                "stop_loss": format_float(row.get("stop_loss", np.nan), 4),
                "take_profit": format_float(row.get("take_profit", np.nan), 4),
                "time_exit": f"{HOLD_DAYS}_TRADING_DAYS",
                "volume_veto_result": volume_result,
                "risk_allocation_used": (
                    f"risk_pct={RISK_PER_TRADE_PCT:.2%}; "
                    f"max_position_fraction={MAX_POSITION_FRACTION:.2%}; "
                    "exact_current_equity_unavailable_in_signal_file"
                ),
                "exit_reason": pd.NA,
                "trade_return_pct": pd.NA,
                "holding_period_days": pd.NA,
                "reason_codes": join_codes(codes),
                "source_file": rel_path(OOS_SIGNALS_FILE),
                "data_quality": "SIGNAL_GATE_RECONSTRUCTED_NOT_PORTFOLIO_EXECUTION",
            }
        )

    return pd.DataFrame(rows, columns=NORMALIZED_COLUMNS), warnings


def build_interface_sample(signals: pd.DataFrame, decisions: pd.DataFrame) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    if not signals.empty:
        allowed = signals[signals["entry_allowed"] == True].head(15)  # noqa: E712
        rejected = signals[signals["entry_allowed"] == False].head(10)  # noqa: E712
        frames.extend([allowed, rejected])
    if decisions.empty:
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=NORMALIZED_COLUMNS)

    executed_sample = decisions.head(15)
    frames.append(executed_sample)
    return pd.concat(frames, ignore_index=True).drop_duplicates(
        subset=["date", "candidate_symbol", "source_file"], keep="first"
    )[NORMALIZED_COLUMNS]


def summarize_decisions(decisions: pd.DataFrame, signals: pd.DataFrame) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "executed_trade_rows": int(len(decisions)),
        "signal_rows": int(len(signals)),
        "signal_gate_allowed_rows": int(signals["entry_allowed"].sum()) if not signals.empty else 0,
        "date_start": "",
        "date_end": "",
        "unique_executed_symbols": int(decisions["candidate_symbol"].nunique()) if not decisions.empty else 0,
        "avg_trade_return_pct": np.nan,
        "win_rate_pct": np.nan,
        "take_profit_count": 0,
        "stop_loss_count": 0,
        "time_exit_count": 0,
    }
    if decisions.empty:
        return summary

    dates = pd.to_datetime(decisions["date"], errors="coerce").dropna()
    if not dates.empty:
        summary["date_start"] = dates.min().date().isoformat()
        summary["date_end"] = dates.max().date().isoformat()
    returns = pd.to_numeric(decisions["trade_return_pct"], errors="coerce").dropna()
    if not returns.empty:
        summary["avg_trade_return_pct"] = round(float(returns.mean()), 4)
        summary["win_rate_pct"] = round(float((returns > 0).mean() * 100.0), 2)
    exits = decisions["exit_reason"].astype(str).str.upper()
    summary["take_profit_count"] = int((exits == "TAKE_PROFIT").sum())
    summary["stop_loss_count"] = int((exits == "STOP_LOSS").sum())
    summary["time_exit_count"] = int((exits == "TIME_EXIT").sum())
    return summary


def input_inventory(statuses: dict[str, str]) -> pd.DataFrame:
    rows = []
    for label, path in [
        ("walk_forward_trades", TRADES_FILE),
        ("walk_forward_equity", EQUITY_FILE),
        ("realistic_ledger_context", REALISTIC_LEDGER_FILE),
        ("walk_forward_oos_signals", OOS_SIGNALS_FILE),
        ("nifty50_master_history", MASTER_HISTORY_FILE),
        ("old_edge_audit_doc", EDGE_AUDIT_FILE),
        ("integration_design_doc", INTEGRATION_DESIGN_FILE),
    ]:
        rows.append(
            {
                "input": label,
                "path": rel_path(path),
                "exists": path.exists(),
                "bytes": path.stat().st_size if path.exists() else 0,
                "load_status": statuses.get(label, "not_loaded"),
            }
        )
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    headers = list(work.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in work.iterrows():
        values: list[str] = []
        for col in headers:
            value = row[col]
            if isinstance(value, float):
                values.append(f"{value:.4f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(
    inventory: pd.DataFrame,
    summary: dict[str, Any],
    signal_warnings: list[str],
    signals: pd.DataFrame,
    decisions: pd.DataFrame,
) -> None:
    fields_reconstructed = [
        "date",
        "candidate_symbol",
        "probability_score",
        "regime_state",
        "threshold_used",
        "entry_allowed",
        "position_size for executed trades",
        "stop_loss",
        "take_profit",
        "time_exit as 20_TRADING_DAYS",
        "volume_veto_result",
        "risk_allocation_used from trade log where available",
        "exit_reason",
        "trade_return_pct from net_pnl / entry_value",
        "holding_period_days",
        "reason_codes",
        "source_file",
        "data_quality",
    ]
    unavailable_fields = [
        "Full rejected-trade portfolio decisions caused by max slots, cash, or duplicate open positions are not recoverable from the trade ledger alone.",
        "Exact planned time-exit calendar date is not stored; adapter records 20_TRADING_DAYS.",
        "Exact portfolio equity at every rejected candidate decision is not stored in the OOS signal file.",
        "Candidate-level reason ordering after portfolio constraints is only reproducible by rerunning the simulator, not by reading closed trades.",
        "Point-in-time fundamentals, valuation, sentiment, and AI review fields are intentionally excluded.",
    ]

    signal_quality_note = (
        "Full OOS signal gate reconstruction succeeded."
        if not signals.empty
        else "OOS signal gate reconstruction unavailable; executed trade decisions still reconstructed from walk_forward_trades.csv."
    )

    lines = [
        "# Old Pool A Champion Adapter v0 Report",
        "",
        "## 1. Purpose",
        "Create a normalized research-only interface for the old Pool A Champion so the new architecture can consume it later without rewriting or damaging the old edge.",
        "",
        "This adapter does not enable live trading, place orders, call broker routing, mutate production JSON state, modify Pool A/Pool B execution, or modify `approved_universe.json`.",
        "",
        "## 2. Input Files Used",
        markdown_table(inventory),
        "",
        "## 3. Output Summary",
        markdown_table(pd.DataFrame([summary])),
        "",
        "## 4. Fields Successfully Reconstructed",
        "\n".join(f"- {field}" for field in fields_reconstructed),
        "",
        "## 5. Fields Unavailable Or Partial",
        "\n".join(f"- {field}" for field in unavailable_fields),
        "",
        "## 6. Signal Reconstruction Status",
        signal_quality_note,
        "",
    ]
    if signal_warnings:
        lines.extend(["Warnings:", "", *[f"- {warning}" for warning in signal_warnings], ""])

    lines.extend(
        [
            "## 7. Mapping Old Logic To New Interface",
            "| Old champion behavior | Adapter field | Status |",
            "|---|---|---|",
            "| Ranked probability entries | `probability_score`, `reason_codes` | Reconstructed from OOS signals/trades. |",
            "| Bull threshold 0.50 | `regime_state`, `threshold_used` | Reconstructed when SMA200 context exists or from trade log. |",
            "| Bear threshold 0.65 | `regime_state`, `threshold_used` | Reconstructed when SMA200 context exists or from trade log. |",
            "| ATR risk sizing | `position_size`, `risk_allocation_used` | Executed trades reconstructed; signal-only exact sizing remains partial. |",
            "| Max position/capital caps | `reason_codes` | Executed trades marked pass; rejected portfolio constraints require simulator replay. |",
            "| Volume veto | `volume_veto_result` | Reconstructed from entry volume or master history volume. |",
            "| TP/SL/time exits | `stop_loss`, `take_profit`, `time_exit`, `exit_reason` | Reconstructed from trade log and ATR signal fields. |",
            "",
            "## 8. Router Usage Later",
            "The router should treat this adapter as a candidate-decision source, not an execution engine. The router may allocate risk budget to Pool A, but it must not force trades when `entry_allowed` is false or when reason codes show probability/liquidity/risk rejection.",
            "",
            "Unused risky allocation should flow to the defensive sleeve or approved protection layer instead of being forced into lower-quality candidates.",
            "",
            "## 9. Why C466 Remains Challenger",
            "C466 has not beaten the old champion on the same assumptions. It can remain a research challenger or satellite, but this adapter exists to preserve the old champion's proven selectivity, sizing, exits, and walk-forward discipline.",
            "",
            "## 10. Limitations",
            "- Adapter v0 is not a live integration.",
            "- Executed decisions are reconstructed from closed trades, not from a full event-by-event simulator replay.",
            "- Signal-level reconstruction is gate-level only; it does not reproduce cash, slots, duplicate-position filtering, or exact daily portfolio state.",
            "- Missing parquet support in a runtime will reduce this adapter to executed-trade reconstruction only.",
            "- Future production-safe integration requires a replay adapter that reproduces old simulator behavior end to end.",
            "",
            "## 11. Next Implementation Task",
            "Build `research/old_pool_a_champion_replay_adapter.py` to replay old champion candidate selection day by day and reproduce executed trades from OOS signals, prices, cash, open-position constraints, ATR sizing, and exits.",
            "",
            "## 12. Output Files",
            "- `reports/pool_a_champion_adapter/old_pool_a_champion_signals.csv`",
            "- `reports/pool_a_champion_adapter/old_pool_a_champion_decisions.csv`",
            "- `reports/pool_a_champion_adapter/old_pool_a_champion_interface_sample.csv`",
            "- `reports/pool_a_champion_adapter/old_pool_a_champion_adapter_report.md`",
            "",
            "> Research/reporting only. No production mutation.",
        ]
    )

    (OUTPUT_DIR / "old_pool_a_champion_adapter_report.md").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    trades, trades_status = read_csv_safe(TRADES_FILE)
    equity, equity_status = read_csv_safe(EQUITY_FILE)
    realistic_ledger, realistic_status = read_csv_safe(REALISTIC_LEDGER_FILE)
    signals_raw, signals_status = read_parquet_safe(OOS_SIGNALS_FILE)
    history_raw, history_status = read_parquet_safe(MASTER_HISTORY_FILE)

    statuses = {
        "walk_forward_trades": trades_status,
        "walk_forward_equity": equity_status,
        "realistic_ledger_context": realistic_status,
        "walk_forward_oos_signals": signals_status,
        "nifty50_master_history": history_status,
        "old_edge_audit_doc": "available" if EDGE_AUDIT_FILE.exists() else "missing",
        "integration_design_doc": "available" if INTEGRATION_DESIGN_FILE.exists() else "missing",
    }

    # Keep these reads explicit so the report proves they were inspected without
    # mixing later threshold-sweep data into the old champion decision output.
    _ = equity
    _ = realistic_ledger

    decisions = build_decisions_from_trades(trades)
    signals, signal_warnings = add_signal_regime_context(signals_raw, history_raw)
    interface_sample = build_interface_sample(signals, decisions)
    inventory = input_inventory(statuses)
    summary = summarize_decisions(decisions, signals)

    signals.to_csv(OUTPUT_DIR / "old_pool_a_champion_signals.csv", index=False)
    decisions.to_csv(OUTPUT_DIR / "old_pool_a_champion_decisions.csv", index=False)
    interface_sample.to_csv(OUTPUT_DIR / "old_pool_a_champion_interface_sample.csv", index=False)
    write_report(inventory, summary, signal_warnings, signals, decisions)

    print("=" * 80)
    print(" Quant Sniper v8 - Old Pool A Champion Adapter v0")
    print("=" * 80)
    print(f"Executed decisions : {len(decisions):,}")
    print(f"Signal rows        : {len(signals):,}")
    print(f"Gate-allowed rows  : {summary['signal_gate_allowed_rows']:,}")
    print(f"Unique symbols     : {summary['unique_executed_symbols']:,}")
    print(f"Avg trade return   : {summary['avg_trade_return_pct']:.4f}%")
    print(f"Win rate           : {summary['win_rate_pct']:.2f}%")
    print(f"Output folder      : {OUTPUT_DIR}")
    if signal_warnings:
        print("Warnings:")
        for warning in signal_warnings:
            print(f"  - {warning}")
    print("=" * 80)


if __name__ == "__main__":
    main()
