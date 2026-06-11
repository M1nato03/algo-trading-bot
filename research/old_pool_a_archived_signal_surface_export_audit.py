"""Old Pool A archived signal-surface export audit.

Research-only archived signal-surface audit. This script reads archive and
report artifacts, but does not run archive engines, overwrite archive canonical
outputs, enable trading, place orders, call broker/execution_router, or mutate
production JSON state.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import json
import re
import sys
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
REPORTS = ROOT / "reports"
PIT_REPORTS = REPORTS / "pit_universe"
POOL_A_ADAPTER = REPORTS / "pool_a_champion_adapter"

ENGINE_PY = ARCHIVE / "walk_forward_engine.py"
SIM_PY = ARCHIVE / "walk_forward_portfolio_sim.py"
OOS_PARQUET = ARCHIVE / "walk_forward_oos_signals.parquet"
TRADES_CSV = ARCHIVE / "walk_forward_trades.csv"
EQUITY_CSV = ARCHIVE / "walk_forward_equity.csv"
CANONICAL_SIGNAL_CSV = POOL_A_ADAPTER / "old_pool_a_champion_signals.csv"

LATE_FIRST_WINDOW = PIT_REPORTS / "old_pool_a_late_drift_first_divergence_window.csv"
LATE_SIGNAL_RANK = PIT_REPORTS / "old_pool_a_late_drift_signal_rank_diff.csv"
LATE_POSITION_SIZE = PIT_REPORTS / "old_pool_a_late_drift_position_size_diff.csv"
LATE_PAIRING = PIT_REPORTS / "old_pool_a_late_drift_trade_pairing_detail.csv"
LATE_ROOT_CAUSE = PIT_REPORTS / "old_pool_a_late_drift_root_cause_summary.csv"

INVENTORY_OUT = PIT_REPORTS / "old_pool_a_archived_signal_surface_inventory.csv"
EXPORT_OUT = PIT_REPORTS / "old_pool_a_archived_signal_surface_export.csv"
SELECTED_TRADES_OUT = PIT_REPORTS / "old_pool_a_archived_signal_surface_selected_trades.csv"
CASH_SLOT_OUT = PIT_REPORTS / "old_pool_a_archived_signal_surface_cash_slot_state.csv"
MISSING_FIELDS_OUT = PIT_REPORTS / "old_pool_a_archived_signal_surface_missing_fields.csv"
REPORT_OUT = PIT_REPORTS / "old_pool_a_archived_signal_surface_report.md"

KEY_CENTER_DATE = pd.Timestamp("2025-06-17")
REPLAY_VARIANT = "ORIGINAL_REPLAY_FULL_SPAN"


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except Exception:
        return str(path)


def clean_symbol(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            symbol = symbol[: -len(suffix)]
    return symbol


def safe_read_csv(path: Path, **kwargs: Any) -> tuple[pd.DataFrame, str]:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame(), "MISSING_OR_EMPTY"
    try:
        return pd.read_csv(path, **kwargs), "READ_OK"
    except Exception as exc:
        return pd.DataFrame(), f"READ_ERROR:{type(exc).__name__}:{exc}"


def try_read_table(path: Path) -> tuple[pd.DataFrame, str]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return safe_read_csv(path)
    if suffix == ".json":
        try:
            with path.open("r", encoding="utf-8") as file:
                raw = json.load(file)
            if isinstance(raw, list):
                return pd.DataFrame(raw), "READ_OK"
            if isinstance(raw, dict):
                return pd.DataFrame([raw]), "READ_OK"
            return pd.DataFrame(), "READ_OK_UNSTRUCTURED_JSON"
        except Exception as exc:
            return pd.DataFrame(), f"READ_ERROR:{type(exc).__name__}:{exc}"
    if suffix == ".parquet":
        try:
            return pd.read_parquet(path), "READ_OK"
        except ImportError:
            return pd.DataFrame(), "PARQUET_UNREADABLE_MISSING_DEPENDENCY"
        except Exception as exc:
            message = str(exc)
            if "pyarrow" in message.lower() or "fastparquet" in message.lower():
                return pd.DataFrame(), "PARQUET_UNREADABLE_MISSING_DEPENDENCY"
            return pd.DataFrame(), f"READ_ERROR:{type(exc).__name__}:{exc}"
    if suffix == ".py":
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            return pd.DataFrame([{"line_count": len(text.splitlines()), "char_count": len(text)}]), "READ_OK_CODE_TEXT"
        except Exception as exc:
            return pd.DataFrame(), f"READ_ERROR:{type(exc).__name__}:{exc}"
    return pd.DataFrame(), "UNSUPPORTED_FILE_TYPE"


def date_bounds(df: pd.DataFrame) -> tuple[str, str]:
    date_cols = [col for col in df.columns if str(col).lower() in {"date", "entry_date", "exit_date"}]
    values: list[pd.Series] = []
    for col in date_cols:
        parsed = pd.to_datetime(df[col], errors="coerce")
        if parsed.notna().any():
            values.append(parsed.dropna())
    if not values:
        return "", ""
    combined = pd.concat(values, ignore_index=True)
    return combined.min().date().isoformat(), combined.max().date().isoformat()


def has_any(columns: list[str], needles: list[str]) -> bool:
    lowered = {str(col).lower() for col in columns}
    return any(needle.lower() in lowered for needle in needles)


def inventory_sources() -> pd.DataFrame:
    paths: list[Path] = [
        ENGINE_PY,
        SIM_PY,
        OOS_PARQUET,
        TRADES_CSV,
        EQUITY_CSV,
        CANONICAL_SIGNAL_CSV,
        LATE_FIRST_WINDOW,
        LATE_SIGNAL_RANK,
        LATE_POSITION_SIZE,
        LATE_PAIRING,
        LATE_ROOT_CAUSE,
    ]
    for pattern in ("*.csv", "*.json", "*.parquet"):
        for path in sorted(ARCHIVE.glob(pattern)):
            if path not in paths:
                paths.append(path)

    rows: list[dict[str, Any]] = []
    for path in paths:
        df, status = try_read_table(path)
        columns = list(df.columns) if not df.empty else []
        min_date, max_date = date_bounds(df) if not df.empty else ("", "")
        rows.append(
            {
                "path": rel(path),
                "file_type": path.suffix.lower().lstrip("."),
                "read_status": status,
                "row_count": int(len(df)) if not df.empty else 0,
                "min_date": min_date,
                "max_date": max_date,
                "available_columns": "|".join(map(str, columns)),
                "contains_rank_or_score": has_any(columns, ["rank", "candidate_rank", "Probability", "probability_score", "score"]),
                "contains_selected_vs_candidate": has_any(columns, ["entry_allowed", "selected_flag", "match_status", "rejection_reason"]),
                "contains_cash_slot_position_state": has_any(columns, ["Cash", "cash", "Open_Positions", "open_positions", "capital_cap", "risk_amount", "shares"]),
            }
        )
    return pd.DataFrame(rows)


def read_required_csv(path: Path, **kwargs: Any) -> pd.DataFrame:
    df, status = safe_read_csv(path, **kwargs)
    if status != "READ_OK":
        raise FileNotFoundError(f"{rel(path)} not readable: {status}")
    return df


def parse_dates(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = pd.to_datetime(out[col], errors="coerce").dt.tz_localize(None)
    return out


def load_reconciliation_inputs() -> dict[str, pd.DataFrame]:
    trades = parse_dates(read_required_csv(TRADES_CSV), ["entry_date", "exit_date"])
    equity = parse_dates(read_required_csv(EQUITY_CSV), ["Date"])
    signals = parse_dates(read_required_csv(CANONICAL_SIGNAL_CSV), ["date"])
    late_rank = parse_dates(read_required_csv(LATE_SIGNAL_RANK), ["entry_date"])
    late_pos = parse_dates(read_required_csv(LATE_POSITION_SIZE), ["entry_date", "exit_date"])
    late_pair = parse_dates(read_required_csv(LATE_PAIRING), ["entry_date", "exit_date"])
    first_window = parse_dates(read_required_csv(LATE_FIRST_WINDOW), ["date"])
    for frame, col in [(trades, "ticker"), (signals, "candidate_symbol"), (late_rank, "ticker"), (late_pos, "ticker"), (late_pair, "ticker")]:
        if col in frame.columns:
            frame[col] = frame[col].map(clean_symbol)
    return {
        "trades": trades,
        "equity": equity,
        "signals": signals,
        "late_rank": late_rank,
        "late_pos": late_pos,
        "late_pair": late_pair,
        "first_window": first_window,
    }


def key_dates(inputs: dict[str, pd.DataFrame]) -> list[pd.Timestamp]:
    signals = inputs["signals"]
    dates = pd.Series(pd.to_datetime(signals["date"], errors="coerce").dropna().sort_values().unique())
    idx = dates[dates.eq(KEY_CENTER_DATE)].index
    selected: set[pd.Timestamp] = set()
    if len(idx):
        pos = int(idx[0])
        selected.update(pd.Timestamp(v) for v in dates.iloc[max(0, pos - 20) : min(len(dates), pos + 21)].tolist())
    for frame_name, col in [("late_rank", "entry_date"), ("late_pair", "entry_date"), ("first_window", "date")]:
        frame = inputs[frame_name]
        if col in frame.columns:
            selected.update(pd.Timestamp(v) for v in frame[col].dropna().tolist())
    return sorted(selected)


def selected_symbols_on(trades: pd.DataFrame, date_value: pd.Timestamp) -> str:
    rows = trades[pd.to_datetime(trades["entry_date"], errors="coerce").eq(date_value)]
    return ",".join(sorted(rows["ticker"].map(clean_symbol).dropna().astype(str).tolist()))


def rank_candidates(signals: pd.DataFrame, dates: list[pd.Timestamp], trades: pd.DataFrame) -> pd.DataFrame:
    rows: list[pd.DataFrame] = []
    date_set = set(dates)
    filtered = signals[signals["date"].isin(date_set)].copy()
    if filtered.empty:
        return pd.DataFrame()
    filtered = filtered.sort_values(["date", "probability_score", "candidate_symbol"], ascending=[True, False, True], kind="mergesort")
    filtered["candidate_rank"] = filtered.groupby("date", observed=True).cumcount() + 1
    selected_pairs = {
        (pd.Timestamp(row["entry_date"]), clean_symbol(row["ticker"]))
        for _, row in trades.iterrows()
        if pd.notna(row.get("entry_date"))
    }
    filtered["selected_flag_in_archived_trade_ledger"] = [
        (pd.Timestamp(row["date"]), clean_symbol(row["candidate_symbol"])) in selected_pairs
        for _, row in filtered.iterrows()
    ]
    filtered["archived_selected_symbol_same_day"] = [
        selected_symbols_on(trades, pd.Timestamp(date_value))
        for date_value in filtered["date"]
    ]
    cols = [
        "date",
        "candidate_symbol",
        "candidate_rank",
        "probability_score",
        "regime_state",
        "threshold_used",
        "entry_allowed",
        "volume_veto_result",
        "selected_flag_in_archived_trade_ledger",
        "archived_selected_symbol_same_day",
        "stop_loss",
        "take_profit",
        "reason_codes",
        "source_file",
    ]
    existing = [col for col in cols if col in filtered.columns]
    out = filtered[existing].rename(columns={"candidate_symbol": "symbol", "probability_score": "candidate_score"})
    out["archive_source"] = rel(CANONICAL_SIGNAL_CSV)
    out["surface_status"] = "RECONSTRUCTED_SIGNAL_CSV_NOT_TRUE_ARCHIVED_PARQUET_SURFACE"
    return out


def build_selected_trades(inputs: dict[str, pd.DataFrame], dates: list[pd.Timestamp]) -> pd.DataFrame:
    trades = inputs["trades"].copy()
    trades = trades[trades["entry_date"].isin(set(dates))].copy()
    if trades.empty:
        return pd.DataFrame()
    cols = [
        "entry_date",
        "exit_date",
        "ticker",
        "entry_probability",
        "entry_threshold",
        "entry_regime",
        "entry_volume",
        "risk_amount",
        "risk_per_share",
        "capital_cap",
        "shares",
        "entry_price",
        "entry_value",
        "cash_after_exit",
        "fold",
        "test_year",
    ]
    out = trades[[col for col in cols if col in trades.columns]].copy()
    out = out.rename(columns={"ticker": "symbol", "shares": "archived_quantity", "capital_cap": "archived_slot_budget"})
    out["selected_flag"] = True
    out["archive_source"] = rel(TRADES_CSV)
    return out.sort_values(["entry_date", "symbol"])


def build_cash_slot_state(inputs: dict[str, pd.DataFrame], dates: list[pd.Timestamp]) -> pd.DataFrame:
    equity = inputs["equity"].copy()
    trades = inputs["trades"].copy()
    late_pos = inputs["late_pos"].copy()
    selected = equity[equity["Date"].isin(set(dates))].copy()
    rows: list[dict[str, Any]] = []
    for _, row in selected.sort_values("Date").iterrows():
        date_value = pd.Timestamp(row["Date"])
        selected_trades = trades[trades["entry_date"].eq(date_value)]
        pos_rows = late_pos[late_pos["entry_date"].eq(date_value)]
        rows.append(
            {
                "date": date_value.strftime("%Y-%m-%d"),
                "archived_day_end_cash": row.get("Cash", np.nan),
                "archived_open_positions_day_end": row.get("Open_Positions", np.nan),
                "archived_open_market_value": row.get("Open_Market_Value", np.nan),
                "archived_total_equity": row.get("Total_Equity", np.nan),
                "archived_selected_symbol": ",".join(sorted(selected_trades["ticker"].map(clean_symbol).astype(str).tolist())),
                "archived_selected_count": int(len(selected_trades)),
                "archived_cash_before_entry": np.nan,
                "archived_cash_before_entry_status": "MISSING_NOT_IN_LOCAL_LEDGER",
                "archived_slot_budget": float(selected_trades["capital_cap"].max()) if not selected_trades.empty and "capital_cap" in selected_trades.columns else np.nan,
                "archived_quantity": ",".join(map(str, selected_trades["shares"].dropna().astype(int).tolist())) if not selected_trades.empty and "shares" in selected_trades.columns else "",
                "late_position_size_rows_for_date": int(len(pos_rows)),
                "archive_source": f"{rel(EQUITY_CSV)};{rel(TRADES_CSV)}",
            }
        )
    return pd.DataFrame(rows)


def inspect_code() -> dict[str, Any]:
    sim_text = SIM_PY.read_text(encoding="utf-8", errors="replace") if SIM_PY.exists() else ""
    engine_text = ENGINE_PY.read_text(encoding="utf-8", errors="replace") if ENGINE_PY.exists() else ""
    output_paths = []
    for text in (sim_text, engine_text):
        output_paths.extend(re.findall(r"([A-Z_]+FILE)\s*=\s*ARCHIVE_DIR\s*/\s*\"([^\"]+)\"", text))
    return {
        "signal_ranking_formula": "candidates sorted by Probability descending; no explicit stable secondary tie-break in archived sim",
        "tie_break_logic": "pandas sort_values('Probability', ascending=False); equal-score order inherits current row order",
        "selection_filters": "Probability >= Dynamic_Threshold; Volume >= 500000; Ticker not already open; max 10 positions",
        "slot_count_rule": "MAX_OPEN_POSITIONS = 10",
        "position_sizing_rule": "shares = min(floor(risk_amount/risk_per_share), floor(capital_cap/entry_price), floor(cash/entry_price))",
        "cash_before_entry_calculation": "cash variable inside open_new_positions before each candidate; not emitted to canonical CSV",
        "normal_output_paths": ";".join([f"{name}:{filename}" for name, filename in output_paths]),
        "engine_import_risk": "walk_forward_engine imports xgboost at module import and writes archive/walk_forward_oos_signals.parquet in main",
        "sim_run_mutation_risk": "walk_forward_portfolio_sim main writes archive/walk_forward_trades.csv and archive/walk_forward_equity.csv",
    }


def missing_fields(conclusion: str) -> pd.DataFrame:
    rows = [
        {
            "missing_field": "true_archived_candidate_rank_surface",
            "why_needed": "Required to prove whether 2025 missing/extra selections are due candidate order, tie-break, eligibility, or state.",
            "source_likely_to_contain_it": rel(OOS_PARQUET),
            "xgboost_required": False,
            "parquet_reader_required": True,
            "recommended_safe_next_step": "Convert archive/walk_forward_oos_signals.parquet to CSV in an environment with pyarrow/fastparquet, writing to reports/pit_universe or data/research only.",
        },
        {
            "missing_field": "cash_before_each_candidate_entry",
            "why_needed": "Required to distinguish cash-limit sizing from capital-cap/risk sizing for large 2025 share mismatches.",
            "source_likely_to_contain_it": "Read-only wrapper around archive/walk_forward_portfolio_sim.open_new_positions",
            "xgboost_required": False,
            "parquet_reader_required": True,
            "recommended_safe_next_step": "After parquet conversion, run a wrapper that redirects outputs to reports/tmp and emits pre-entry cash/slot state.",
        },
        {
            "missing_field": "slot_state_before_each_candidate",
            "why_needed": "Required to determine why ranked candidates were skipped or selected differently on missing/extra dates.",
            "source_likely_to_contain_it": "Read-only wrapper around archive/walk_forward_portfolio_sim.open_new_positions",
            "xgboost_required": False,
            "parquet_reader_required": True,
            "recommended_safe_next_step": "Instrument wrapper to emit open tickers and available slots before candidate loop.",
        },
        {
            "missing_field": "stable tie_break_order",
            "why_needed": "Archived sim sorts only by Probability descending, so equal/near-equal rows need original row order from parquet.",
            "source_likely_to_contain_it": rel(OOS_PARQUET),
            "xgboost_required": False,
            "parquet_reader_required": True,
            "recommended_safe_next_step": "Preserve original parquet row order during conversion and add per-date rank columns.",
        },
    ]
    out = pd.DataFrame(rows)
    out["audit_conclusion"] = conclusion
    return out


def feasibility(inventory: pd.DataFrame) -> tuple[str, str, str]:
    parquet_row = inventory[inventory["path"].eq(rel(OOS_PARQUET))]
    parquet_status = parquet_row.iloc[0]["read_status"] if not parquet_row.empty else "MISSING"
    if parquet_status == "READ_OK":
        return (
            "READ_ONLY_WRAPPER_FEASIBLE",
            "ARCHIVED_SIGNAL_SURFACE_AVAILABLE",
            "Parquet is readable locally; next step is wrapper output redirection and pre-entry state instrumentation.",
        )
    if parquet_status == "PARQUET_UNREADABLE_MISSING_DEPENDENCY":
        return (
            "NEEDS_PARQUET_TO_CSV_CONVERSION",
            "NEEDS_PARQUET_TO_CSV_CONVERSION",
            "Predictions already exist, so xgboost retraining is not needed; install/read parquet elsewhere or convert to CSV safely.",
        )
    return (
        "LOCAL_FIELDS_INSUFFICIENT",
        "LOCAL_FIELDS_INSUFFICIENT_REPLAY_REMAINS_DIRECTIONAL_ONLY",
        "Local readable ledgers lack true rank/cash/slot state and the source parquet is unavailable.",
    )


def markdown_table(df: pd.DataFrame, max_rows: int = 30) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        values = [str(row[col]).replace("|", "/") for col in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(
    *,
    inventory: pd.DataFrame,
    export: pd.DataFrame,
    selected: pd.DataFrame,
    cash_slot: pd.DataFrame,
    missing: pd.DataFrame,
    code_info: dict[str, Any],
    wrapper_verdict: str,
    conclusion: str,
    next_step: str,
) -> None:
    report = f"""# Old Pool A Archived Signal-Surface Export Audit

Research-only archived signal-surface audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, archive canonical files, `archive/walk_forward_trades.csv`, or `archive/walk_forward_equity.csv` was modified.

## Executive Verdict
- Report conclusion: `{conclusion}`
- Read-only wrapper feasibility: `{wrapper_verdict}`
- Exact next step: {next_step}
- Archived OOS parquet status: `{inventory.loc[inventory['path'].eq(rel(OOS_PARQUET)), 'read_status'].iloc[0] if not inventory[inventory['path'].eq(rel(OOS_PARQUET))].empty else 'MISSING'}`
- Rank/score exists locally: `{bool(inventory['contains_rank_or_score'].any())}`
- True archived rank surface available locally: `{conclusion == 'ARCHIVED_SIGNAL_SURFACE_AVAILABLE'}`
- Cash-before-entry state exists locally: `False`

## Archived Engine / Simulator Logic
- Signal ranking formula: {code_info['signal_ranking_formula']}
- Tie-break logic: {code_info['tie_break_logic']}
- Selection filters: {code_info['selection_filters']}
- Slot rule: {code_info['slot_count_rule']}
- Position sizing: {code_info['position_sizing_rule']}
- Cash-before-entry: {code_info['cash_before_entry_calculation']}
- Normal output paths: `{code_info['normal_output_paths']}`
- Engine import risk: {code_info['engine_import_risk']}
- Simulator mutation risk: {code_info['sim_run_mutation_risk']}

## Source Inventory
{markdown_table(inventory, max_rows=40)}

## Reconstructed Export Preview
{markdown_table(export, max_rows=40)}

## Archived Selected Trades Preview
{markdown_table(selected, max_rows=40)}

## Cash / Slot State Preview
{markdown_table(cash_slot, max_rows=40)}

## Missing Fields
{markdown_table(missing, max_rows=20)}

## Recommendation
- Do not run `archive/walk_forward_portfolio_sim.py` directly because its `main()` writes canonical archive trade/equity CSVs.
- Do not run `archive/walk_forward_engine.py` directly because it writes `archive/walk_forward_oos_signals.parquet` and imports xgboost.
- Convert the existing OOS parquet to CSV, preserving original row order, or install a parquet reader in this runtime.
- Then build a read-only simulator wrapper that redirects all outputs to `reports/pit_universe/` and emits candidate rank, pre-entry cash, slot state, open tickers, and computed share constraints.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""
    REPORT_OUT.write_text(report, encoding="utf-8")


def main() -> None:
    configure_stdout()
    PIT_REPORTS.mkdir(parents=True, exist_ok=True)
    inventory = inventory_sources()
    inputs = load_reconciliation_inputs()
    dates = key_dates(inputs)
    export = rank_candidates(inputs["signals"], dates, inputs["trades"])
    selected = build_selected_trades(inputs, dates)
    cash_slot = build_cash_slot_state(inputs, dates)
    wrapper_verdict, conclusion, next_step = feasibility(inventory)
    code_info = inspect_code()
    missing = missing_fields(conclusion)

    inventory.to_csv(INVENTORY_OUT, index=False)
    export.to_csv(EXPORT_OUT, index=False)
    selected.to_csv(SELECTED_TRADES_OUT, index=False)
    cash_slot.to_csv(CASH_SLOT_OUT, index=False)
    missing.to_csv(MISSING_FIELDS_OUT, index=False)
    write_report(
        inventory=inventory,
        export=export,
        selected=selected,
        cash_slot=cash_slot,
        missing=missing,
        code_info=code_info,
        wrapper_verdict=wrapper_verdict,
        conclusion=conclusion,
        next_step=next_step,
    )
    print(f"Wrote archived signal-surface audit outputs to {rel(PIT_REPORTS)}")


if __name__ == "__main__":
    main()
