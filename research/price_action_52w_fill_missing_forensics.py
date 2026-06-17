"""Missing-fill forensic audit for Price Action 52W fill realism.

Research-only audit. Diagnoses why NEXT_CLOSE_DELAYED had missing fills for the
VOL_TOP25_SKIP candidate, using validated snapshot OHLCV only. It writes local
reports and does not call broker/execution/router code or mutate production
state.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import price_action_52w_oos_walkforward_validation as oos
import price_action_52w_fill_realism_data_upgrade as fill_realism
import strategy_adapter_price_action_breakout_52w as adapter


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_fill_realism"
DOC_OUT = DOCS / "PRICE_ACTION_52W_FILL_MISSING_FORENSICS.md"

SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
FILL_SCRIPT = ROOT / "research" / "price_action_52w_fill_realism_data_upgrade.py"
FILL_TRADE_LEDGER = OUT_DIR / "price_action_52w_fill_realism_trade_ledger.csv"
FILL_TIMING = OUT_DIR / "price_action_52w_fill_timing_comparison.csv"
FILL_READINESS = OUT_DIR / "price_action_52w_fill_realism_readiness.csv"
OVERLAY_TRADES = REPORTS / "strategy_arena" / "price_action_breakout_52w_risk_overlay" / "price_action_52w_overlay_trade_ledger.csv"
OVERLAY_READINESS = REPORTS / "strategy_arena" / "price_action_breakout_52w_risk_overlay" / "price_action_52w_overlay_readiness.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_missing_fill_source_inventory.csv"
MISSING_TRADES_OUT = OUT_DIR / "price_action_52w_missing_delayed_close_trades.csv"
REASON_BREAKDOWN_OUT = OUT_DIR / "price_action_52w_missing_fill_reason_breakdown.csv"
SYMBOL_CALENDAR_OUT = OUT_DIR / "price_action_52w_symbol_calendar_audit.csv"
REPAIR_ATTEMPT_OUT = OUT_DIR / "price_action_52w_delayed_close_repair_attempt.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_fill_forensics_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_fill_missing_forensics_report.md"

SELECTED_VARIANT = "VOL_TOP25_SKIP"
HARD_WARNING = adapter.HARD_WARNING
OHLCV_CACHE: dict[str, pd.DataFrame] = {}


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def markdown_table(df: pd.DataFrame, max_rows: int = 80) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy().fillna("")
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    suffix = "" if len(df) <= max_rows else f"\n\n_Showing {max_rows} of {len(df)} rows._"
    return "\n".join([header, sep, *rows]) + suffix


def load_ohlcv(symbol: str) -> pd.DataFrame:
    if symbol in OHLCV_CACHE:
        return OHLCV_CACHE[symbol]
    path = SNAPSHOT_CACHE / f"{symbol}.csv"
    df = adapter.normalize_ohlcv(path)
    if df.empty:
        OHLCV_CACHE[symbol] = df
        return df
    df["Date"] = pd.to_datetime(df["Date"])
    out = df.set_index("Date").sort_index()
    OHLCV_CACHE[symbol] = out
    return out


def market_dates() -> pd.DatetimeIndex:
    nifty = load_ohlcv("NIFTY")
    if not nifty.empty:
        return nifty.index
    return oos.snapshot_date_index()


def source_inventory() -> pd.DataFrame:
    specs = [
        ("fill_realism_script", FILL_SCRIPT, "script"),
        ("fill_realism_trade_ledger", FILL_TRADE_LEDGER, "csv"),
        ("fill_timing_comparison", FILL_TIMING, "csv"),
        ("fill_realism_readiness", FILL_READINESS, "csv"),
        ("overlay_trade_ledger", OVERLAY_TRADES, "csv"),
        ("overlay_readiness", OVERLAY_READINESS, "csv"),
        ("snapshot_data_cache", SNAPSHOT_CACHE, "folder"),
    ]
    rows = []
    for source_name, path, kind in specs:
        df = read_csv(path) if kind == "csv" else pd.DataFrame()
        if kind == "folder" and path.exists():
            files = list(path.glob("*.csv"))
            row_count = len(files)
            symbol_count = len(files)
            sample = adapter.normalize_ohlcv(files[0]) if files else pd.DataFrame()
            columns = set(sample.columns.astype(str)) if not sample.empty else set()
            latest = ""
        else:
            row_count = len(df)
            symbol_count = int(df["symbol"].nunique()) if "symbol" in df.columns and not df.empty else 0
            columns = set(df.columns.astype(str)) if not df.empty else set()
            latest = ""
            for col in ["Date", "date", "entry_date", "exit_date"]:
                if col in columns:
                    parsed = pd.to_datetime(df[col], errors="coerce").dropna()
                    latest = parsed.max().date().isoformat() if not parsed.empty else ""
                    break
        required = {"Open", "High", "Low", "Close", "Volume"}
        rows.append(
            {
                "source_name": source_name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": int(row_count),
                "symbol_count": int(symbol_count),
                "latest_data_date": latest,
                "required_columns_present": required.issubset(columns) if kind == "folder" else bool(columns),
                "usable": bool(path.exists() and (kind != "csv" or not df.empty)),
                "caveat": "Validated snapshot OHLCV; root data_cache not used." if kind == "folder" else "",
            }
        )
    return pd.DataFrame(rows)


def selected_trades() -> pd.DataFrame:
    trades = read_csv(OVERLAY_TRADES)
    if trades.empty:
        return pd.DataFrame()
    if "overlay_variant" in trades.columns:
        trades = trades[trades["overlay_variant"].astype(str) == SELECTED_VARIANT].copy()
    return trades.sort_values(["entry_date", "symbol", "exit_date"]).reset_index(drop=True)


def next_symbol_row(symbol_df: pd.DataFrame, date_value: Any) -> tuple[pd.Timestamp | None, pd.Series | None]:
    if symbol_df.empty:
        return None, None
    date = pd.Timestamp(date_value)
    future = symbol_df[symbol_df.index > date]
    if future.empty:
        return None, None
    return future.index[0], future.iloc[0]


def next_market_date(dates: pd.DatetimeIndex, date_value: Any) -> pd.Timestamp | None:
    if len(dates) == 0:
        return None
    date = pd.Timestamp(date_value)
    future = dates[dates > date]
    return future[0] if len(future) else None


def classify_missing(
    symbol_df: pd.DataFrame,
    side_date: pd.Timestamp,
    expected_market_next: pd.Timestamp | None,
    snapshot_latest: pd.Timestamp | None,
    symbol_last: pd.Timestamp | None,
) -> str:
    if symbol_df.empty:
        return "STALE_OR_DELISTED_SYMBOL"
    if expected_market_next is None or (snapshot_latest is not None and side_date >= snapshot_latest):
        return "END_OF_SAMPLE_BOUNDARY"
    if symbol_last is not None and side_date >= symbol_last:
        return "STALE_OR_DELISTED_SYMBOL"
    if expected_market_next is not None and expected_market_next not in symbol_df.index:
        later = symbol_df[symbol_df.index > side_date]
        if not later.empty:
            return "SYMBOL_CALENDAR_MISMATCH"
        return "SYMBOL_DATA_GAP"
    return "SCRIPT_LOOKUP_BUG_SUSPECTED"


def missing_delayed_close_trades(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    dates = market_dates()
    snapshot_latest = dates.max() if len(dates) else None
    for trade in trades.to_dict("records"):
        symbol = str(trade["symbol"])
        df = load_ohlcv(symbol)
        entry_next_dt, _entry = next_symbol_row(df, trade["entry_date"])
        exit_next_dt, _exit = next_symbol_row(df, trade["exit_date"])
        missing_entry = entry_next_dt is None
        missing_exit = exit_next_dt is None
        if not (missing_entry or missing_exit):
            continue
        entry_market_next = next_market_date(dates, trade["entry_date"])
        exit_market_next = next_market_date(dates, trade["exit_date"])
        symbol_last = df.index.max() if not df.empty else None
        symbol_first = df.index.min() if not df.empty else None
        if missing_entry and missing_exit:
            missing_side = "BOTH"
            expected_next = ";".join(
                [
                    f"ENTRY:{entry_market_next.date().isoformat() if entry_market_next is not None else ''}",
                    f"EXIT:{exit_market_next.date().isoformat() if exit_market_next is not None else ''}",
                ]
            )
            reason = classify_missing(df, max(pd.Timestamp(trade["entry_date"]), pd.Timestamp(trade["exit_date"])), exit_market_next, snapshot_latest, symbol_last)
        elif missing_entry:
            missing_side = "ENTRY"
            expected_next = entry_market_next.date().isoformat() if entry_market_next is not None else ""
            reason = classify_missing(df, pd.Timestamp(trade["entry_date"]), entry_market_next, snapshot_latest, symbol_last)
        else:
            missing_side = "EXIT"
            expected_next = exit_market_next.date().isoformat() if exit_market_next is not None else ""
            reason = classify_missing(df, pd.Timestamp(trade["exit_date"]), exit_market_next, snapshot_latest, symbol_last)
        rows.append(
            {
                "strategy_id": trade.get("strategy_id", ""),
                "variant_id": SELECTED_VARIANT,
                "trade_id": trade.get("trade_id", ""),
                "symbol": symbol,
                "original_entry_date": trade.get("entry_date", ""),
                "original_exit_date": trade.get("exit_date", ""),
                "attempted_delayed_entry_date": entry_next_dt.date().isoformat() if entry_next_dt is not None else "",
                "attempted_delayed_exit_date": exit_next_dt.date().isoformat() if exit_next_dt is not None else "",
                "missing_side": missing_side,
                "expected_next_trading_date": expected_next,
                "symbol_has_data_after_signal": bool((not df.empty) and (symbol_last is not None) and (symbol_last > min(pd.Timestamp(trade["entry_date"]), pd.Timestamp(trade["exit_date"])))),
                "market_has_data_after_signal": bool(exit_market_next is not None or entry_market_next is not None),
                "symbol_first_available_date": symbol_first.date().isoformat() if symbol_first is not None else "",
                "symbol_last_available_date": symbol_last.date().isoformat() if symbol_last is not None else "",
                "snapshot_latest_date": snapshot_latest.date().isoformat() if snapshot_latest is not None else "",
                "reason_code": reason,
                "caveat": "Delayed close requires a future symbol bar after original entry and exit dates.",
            }
        )
    return pd.DataFrame(rows)


def reason_breakdown(missing: pd.DataFrame) -> pd.DataFrame:
    if missing.empty:
        return pd.DataFrame(columns=["reason_code", "missing_fill_count", "share_of_missing"])
    counts = missing.groupby("reason_code").size().reset_index(name="missing_fill_count")
    counts["share_of_missing"] = (counts["missing_fill_count"] / len(missing)).round(4)
    return counts.sort_values("missing_fill_count", ascending=False).reset_index(drop=True)


def symbol_calendar_audit(trades: pd.DataFrame, missing: pd.DataFrame) -> pd.DataFrame:
    dates = market_dates()
    rows = []
    for symbol in sorted(trades["symbol"].astype(str).unique()) if not trades.empty else []:
        df = load_ohlcv(symbol)
        if df.empty:
            first = last = None
            gaps = 0
            has_ohlcv = False
            total_rows = 0
        else:
            first = df.index.min()
            last = df.index.max()
            market_slice = dates[(dates >= first) & (dates <= last)] if len(dates) else pd.DatetimeIndex([])
            gaps = int(len(set(market_slice) - set(df.index))) if len(market_slice) else 0
            has_ohlcv = {"Open", "High", "Low", "Close", "Volume"}.issubset(set(df.columns.astype(str)))
            total_rows = len(df)
        symbol_trades = trades[trades["symbol"].astype(str) == symbol]
        symbol_missing = missing[missing["symbol"].astype(str) == symbol] if not missing.empty else pd.DataFrame()
        fail_count = len(symbol_missing)
        fail_rate = fail_count / len(symbol_trades) if len(symbol_trades) else 0.0
        if fail_count == 0:
            issue = "NO_DELAYED_FILL_FAILURE"
        elif not df.empty and last is not None and pd.to_datetime(symbol_missing["original_exit_date"], errors="coerce").max() >= last:
            issue = "END_OF_SYMBOL_SAMPLE_OR_FINAL_BAR_EXIT"
        elif gaps:
            issue = "SYMBOL_CALENDAR_GAPS"
        else:
            issue = "NEEDS_REVIEW"
        rows.append(
            {
                "symbol": symbol,
                "first_date": first.date().isoformat() if first is not None else "",
                "last_date": last.date().isoformat() if last is not None else "",
                "total_rows": total_rows,
                "missing_calendar_gaps_count": gaps,
                "has_open_high_low_close_volume": has_ohlcv,
                "delayed_fill_fail_count": fail_count,
                "delayed_fill_fail_rate": round(fail_rate, 4),
                "likely_issue": issue,
            }
        )
    return pd.DataFrame(rows)


def repaired_delayed_close_trades(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for trade in trades.to_dict("records"):
        df = load_ohlcv(str(trade["symbol"]))
        entry_dt, entry_row = next_symbol_row(df, trade["entry_date"])
        exit_dt, exit_row = next_symbol_row(df, trade["exit_date"])
        if entry_dt is None or exit_dt is None or entry_row is None or exit_row is None:
            continue
        entry_price = float(entry_row["Close"])
        exit_price = float(exit_row["Close"])
        if entry_price <= 0:
            continue
        qty = adapter.TRADE_NOTIONAL / entry_price
        out = dict(trade)
        out["trade_id"] = f"REPAIRED_DELAYED_CLOSE-{len(rows) + 1:06d}"
        out["entry_date"] = entry_dt.date().isoformat()
        out["exit_date"] = exit_dt.date().isoformat()
        out["entry_price"] = round(entry_price, 4)
        out["exit_price"] = round(exit_price, 4)
        out["shares_or_units"] = round(qty, 6)
        out["gross_pnl"] = round((exit_price - entry_price) * qty, 4)
        out["gross_return_pct"] = round((exit_price / entry_price - 1.0) * 100.0, 4)
        out["caveat"] = "Repair attempt used next available symbol close after entry and exit dates."
        rows.append(out)
    return pd.DataFrame(rows)


def repair_attempt(trades: pd.DataFrame, missing: pd.DataFrame) -> pd.DataFrame:
    repaired = repaired_delayed_close_trades(trades)
    orders = adapter.build_child_orders(repaired) if not repaired.empty else pd.DataFrame()
    metrics = oos.group_metrics(
        "REPAIRED_NEXT_AVAILABLE_CLOSE",
        repaired,
        orders,
        str(repaired["entry_date"].min()) if not repaired.empty else "2020-01-01",
        str(repaired["exit_date"].max()) if not repaired.empty else "2026-06-12",
    )
    repaired_missing = len(trades) - len(repaired)
    net = float(metrics["net_return_fees_slippage_pct"])
    max_dd = float(metrics["max_drawdown_pct"])
    if repaired_missing > 0:
        status = "BLOCK"
    elif net > 0 and max_dd > -35:
        status = "PASS"
    elif net > 0:
        status = "WATCH"
    else:
        status = "BLOCK"
    return pd.DataFrame(
        [
            {
                "original_comparable_trades": len(trades) - len(missing),
                "repaired_comparable_trades": len(repaired),
                "original_missing_trades": len(missing),
                "repaired_missing_trades": repaired_missing,
                "repaired_net_return_fees_slippage_pct": round(net, 4),
                "repaired_max_drawdown_pct": round(max_dd, 4),
                "repair_status": status,
                "caveat": "Repair verified next available symbol close lookup; missing rows remain where no future symbol bar exists.",
            }
        ]
    )


def readiness(missing: pd.DataFrame, breakdown: pd.DataFrame, repair: pd.DataFrame) -> pd.DataFrame:
    missing_count = len(missing)
    dominant = breakdown.iloc[0]["reason_code"] if not breakdown.empty else "NONE"
    repaired_count = int(repair.iloc[0]["repaired_comparable_trades"]) if not repair.empty else 0
    repaired_missing = int(repair.iloc[0]["repaired_missing_trades"]) if not repair.empty else missing_count
    repair_status = str(repair.iloc[0]["repair_status"]) if not repair.empty else "BLOCK"
    data_vendor_needed = dominant in {"END_OF_SAMPLE_BOUNDARY", "STALE_OR_DELISTED_SYMBOL", "SYMBOL_DATA_GAP"} and repaired_missing > 0
    script_fix_needed = dominant == "SCRIPT_LOOKUP_BUG_SUSPECTED"
    if script_fix_needed:
        blocker = "BLOCKER_REQUIRES_SCRIPT_FIX"
        next_task = "PATCH_FILL_REALISM_NEXT_AVAILABLE_CLOSE_LOOKUP"
    elif repaired_missing < missing_count and repair_status in {"PASS", "WATCH"}:
        blocker = "BLOCKER_REDUCED_BY_REPAIR"
        next_task = "RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS"
    elif data_vendor_needed:
        blocker = "BLOCKER_REQUIRES_DATA_VENDOR_UPGRADE"
        next_task = "BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE"
    elif dominant == "END_OF_SAMPLE_BOUNDARY":
        blocker = "BLOCKER_CONFIRMED_TRUE_DATA_GAP"
        next_task = "BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE"
    else:
        blocker = "BLOCKER_UNCHANGED"
        next_task = "KEEP_PRICE_ACTION_52W_FILL_REALISM_BLOCKED"
    return pd.DataFrame(
        [
            {
                "forensics_created": True,
                "missing_fill_count": missing_count,
                "dominant_reason_code": dominant,
                "repair_attempted": True,
                "repaired_comparable_count": repaired_count,
                "repaired_missing_count": repaired_missing,
                "repaired_fill_test_status": repair_status,
                "data_vendor_upgrade_needed": data_vendor_needed,
                "script_fix_needed": script_fix_needed,
                "fill_realism_blocker_status": blocker,
                "exact_next_task": next_task,
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def report_text(
    ready: pd.DataFrame,
    inventory: pd.DataFrame,
    missing: pd.DataFrame,
    breakdown: pd.DataFrame,
    calendar: pd.DataFrame,
    repair: pd.DataFrame,
) -> str:
    row = ready.iloc[0].to_dict()
    return f"""# Price Action 52W Fill Missing Forensics

Research-only forensic audit for the `NEXT_CLOSE_DELAYED` fill-realism blocker. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Missing fill count: `{row['missing_fill_count']}`
- Dominant reason: `{row['dominant_reason_code']}`
- Repair attempted: `{row['repair_attempted']}`
- Repaired comparable count: `{row['repaired_comparable_count']}`
- Repaired missing count: `{row['repaired_missing_count']}`
- Repaired fill status: `{row['repaired_fill_test_status']}`
- Data vendor upgrade needed: `{row['data_vendor_upgrade_needed']}`
- Script fix needed: `{row['script_fix_needed']}`
- Fill realism blocker status: `{row['fill_realism_blocker_status']}`
- Exact next task: `{row['exact_next_task']}`

## Why Delayed Close Failed
The delayed-close scenario already uses the next available symbol trading row after the original entry and exit dates. Missing rows remain when there is no future symbol bar after the original fill date, most commonly at the end of the available snapshot sample or final symbol history.

## Reason Breakdown
{markdown_table(breakdown)}

## Repair Attempt
{markdown_table(repair)}

## Missing Delayed-Close Trades
{markdown_table(missing)}

## Symbol Calendar Audit
{markdown_table(calendar)}

## Source Inventory
{markdown_table(inventory)}

## Interpretation
The forensic result determines whether the blocker is a data problem or a script alignment problem. If the dominant reason is an end-of-sample boundary and the repair does not increase comparable count, the missing delayed-close issue is not fixed by a local script change and should remain blocked pending richer OHLCV/vendor data or a revised, explicitly approved fill-test definition.

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def update_reference_docs(ready: pd.DataFrame) -> None:
    row = ready.iloc[0]
    snippet = (
        "\n\n## Price Action 52W Fill Missing Forensics Update\n"
        f"- Missing fill count: `{row['missing_fill_count']}`\n"
        f"- Dominant reason: `{row['dominant_reason_code']}`\n"
        f"- Repaired comparable count: `{row['repaired_comparable_count']}`\n"
        f"- Fill realism blocker status: `{row['fill_realism_blocker_status']}`\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE.md",
        DOCS / "PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W Fill Missing Forensics Update"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    trades = selected_trades()
    inventory = source_inventory()
    missing = missing_delayed_close_trades(trades)
    breakdown = reason_breakdown(missing)
    calendar = symbol_calendar_audit(trades, missing)
    repair = repair_attempt(trades, missing)
    ready = readiness(missing, breakdown, repair)
    report = report_text(ready, inventory, missing, breakdown, calendar, repair)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(MISSING_TRADES_OUT, missing)
    write_csv(REASON_BREAKDOWN_OUT, breakdown)
    write_csv(SYMBOL_CALENDAR_OUT, calendar)
    write_csv(REPAIR_ATTEMPT_OUT, repair)
    write_csv(READINESS_OUT, ready)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(ready)

    for path in [
        SOURCE_INVENTORY_OUT,
        MISSING_TRADES_OUT,
        REASON_BREAKDOWN_OUT,
        SYMBOL_CALENDAR_OUT,
        REPAIR_ATTEMPT_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
