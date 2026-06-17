"""Research-only OHLC horizon extension for Price Action 52W fill realism.

The delayed-close fill test is blocked by end-of-sample exits at the final
validated snapshot date. This script attempts a research-only extension for
only the symbols that need a next close, writes any fetched OHLCV under reports,
and reruns the fill-realism scenarios without mutating root caches or runtime
state.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import price_action_52w_oos_walkforward_validation as oos
import strategy_adapter_price_action_breakout_52w as adapter


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"

SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
FILL_REALISM_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_fill_realism"
OVERLAY_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_risk_overlay"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_data_upgrade"
EXTENDED_OHLCV_DIR = OUT_DIR / "extended_ohlcv"

MISSING_TRADES = FILL_REALISM_DIR / "price_action_52w_missing_delayed_close_trades.csv"
FORENSICS_READINESS = FILL_REALISM_DIR / "price_action_52w_fill_forensics_readiness.csv"
FORENSICS_BREAKDOWN = FILL_REALISM_DIR / "price_action_52w_missing_fill_reason_breakdown.csv"
FILL_READINESS = FILL_REALISM_DIR / "price_action_52w_fill_realism_readiness.csv"
OVERLAY_TRADES = OVERLAY_DIR / "price_action_52w_overlay_trade_ledger.csv"
OVERLAY_READINESS = OVERLAY_DIR / "price_action_52w_overlay_readiness.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_data_upgrade_source_inventory.csv"
REQUIRED_SYMBOLS_OUT = OUT_DIR / "price_action_52w_required_symbol_list.csv"
FETCH_AUDIT_OUT = OUT_DIR / "price_action_52w_extended_ohlc_fetch_audit.csv"
AVAILABILITY_OUT = OUT_DIR / "price_action_52w_extended_ohlc_availability.csv"
DELAYED_CLOSE_OUT = OUT_DIR / "price_action_52w_delayed_close_after_data_upgrade.csv"
FILL_REALISM_OUT = OUT_DIR / "price_action_52w_fill_realism_after_data_upgrade.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_data_upgrade_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_data_vendor_ohlc_upgrade_report.md"
DOC_OUT = DOCS / "PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE.md"

SELECTED_VARIANT = "VOL_TOP25_SKIP"
HARD_WARNING = adapter.HARD_WARNING
SNAPSHOT_FINAL_DATE = pd.Timestamp("2026-06-12")
ESTIMATED_NEXT_CLOSE = pd.Timestamp("2026-06-15")
SCENARIOS = [
    "CLOSE_BASELINE",
    "NEXT_OPEN",
    "GAP_RISK_PROXY",
    "WORSE_OF_OPEN_CLOSE",
    "NEXT_CLOSE_DELAYED",
]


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


def external_fetch_library() -> tuple[bool, Any, str]:
    try:
        import yfinance as yf  # type: ignore

        return True, yf, "yfinance"
    except Exception:
        return False, None, "yfinance_missing"


def normalize_ohlcv_frame(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(col[0]) for col in out.columns]
    out = out.reset_index()
    rename = {}
    for col in out.columns:
        low = str(col).lower()
        if low in {"date", "datetime"}:
            rename[col] = "Date"
        elif low == "open":
            rename[col] = "Open"
        elif low == "high":
            rename[col] = "High"
        elif low == "low":
            rename[col] = "Low"
        elif low == "close":
            rename[col] = "Close"
        elif low in {"volume", "vol"}:
            rename[col] = "Volume"
    out = out.rename(columns=rename)
    required = ["Date", "Open", "High", "Low", "Close", "Volume"]
    if not set(required).issubset(out.columns):
        return pd.DataFrame()
    out = out[required].copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.tz_localize(None)
    out = out.dropna(subset=["Date", "Close"]).sort_values("Date").drop_duplicates("Date")
    return out


def load_snapshot_ohlcv(symbol: str) -> pd.DataFrame:
    path = SNAPSHOT_CACHE / f"{symbol}.csv"
    df = adapter.normalize_ohlcv(path)
    if df.empty:
        return df
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df.dropna(subset=["Date"]).sort_values("Date").drop_duplicates("Date")


def load_extended_ohlcv(symbol: str) -> pd.DataFrame:
    path = EXTENDED_OHLCV_DIR / f"{symbol}.csv"
    df = read_csv(path)
    if df.empty:
        return df
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df.dropna(subset=["Date"]).sort_values("Date").drop_duplicates("Date")


def load_merged_ohlcv(symbol: str) -> pd.DataFrame:
    frames = [load_snapshot_ohlcv(symbol), load_extended_ohlcv(symbol)]
    frames = [frame for frame in frames if not frame.empty]
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True).sort_values("Date").drop_duplicates("Date", keep="last")
    return out.set_index("Date").sort_index()


def selected_trades() -> pd.DataFrame:
    trades = read_csv(OVERLAY_TRADES)
    if trades.empty:
        return pd.DataFrame()
    if "overlay_variant" in trades.columns:
        trades = trades[trades["overlay_variant"].astype(str) == SELECTED_VARIANT].copy()
    return trades.sort_values(["entry_date", "symbol", "exit_date"]).reset_index(drop=True)


def source_inventory(fetch_available: bool, fetch_name: str) -> pd.DataFrame:
    specs = [
        ("snapshot_data_cache", SNAPSHOT_CACHE, "folder"),
        ("missing_delayed_close_trades", MISSING_TRADES, "csv"),
        ("fill_forensics_readiness", FORENSICS_READINESS, "csv"),
        ("missing_fill_reason_breakdown", FORENSICS_BREAKDOWN, "csv"),
        ("fill_realism_readiness", FILL_READINESS, "csv"),
        ("overlay_trade_ledger", OVERLAY_TRADES, "csv"),
        ("overlay_readiness", OVERLAY_READINESS, "csv"),
        ("external_fetch_library_yfinance", Path("yfinance"), "library"),
    ]
    rows: list[dict[str, Any]] = []
    for name, path, kind in specs:
        df = read_csv(path) if kind == "csv" else pd.DataFrame()
        exists = path.exists() if kind != "library" else fetch_available
        row_count = 0
        symbol_count = 0
        latest = ""
        usable = bool(exists)
        caveat = ""
        if kind == "folder" and path.exists():
            files = list(path.glob("*.csv"))
            row_count = len(files)
            symbol_count = len(files)
            latest_dates = []
            for file in files:
                sample = read_csv(file)
                if "Date" in sample.columns:
                    dates = pd.to_datetime(sample["Date"], errors="coerce").dropna()
                    if not dates.empty:
                        latest_dates.append(dates.max())
            latest = max(latest_dates).date().isoformat() if latest_dates else ""
            caveat = "Validated snapshot OHLCV through local report snapshot; root data_cache not used."
        elif kind == "csv":
            row_count = len(df)
            symbol_count = int(df["symbol"].nunique()) if "symbol" in df.columns and not df.empty else 0
            for col in ["Date", "date", "entry_date", "exit_date", "symbol_last_available_date"]:
                if col in df.columns:
                    dates = pd.to_datetime(df[col], errors="coerce").dropna()
                    if not dates.empty:
                        latest = dates.max().date().isoformat()
                        break
            usable = bool(exists and not df.empty)
        else:
            caveat = fetch_name if fetch_available else "DATA_EXTENSION_BLOCKED_FETCH_UNAVAILABLE"
            usable = fetch_available
        rows.append(
            {
                "path_or_source": rel(path) if kind != "library" else str(path),
                "source_name": name,
                "exists_or_available": exists,
                "row_count": int(row_count),
                "symbol_count": int(symbol_count),
                "latest_data_date": latest,
                "usable": usable,
                "caveat": caveat,
            }
        )
    return pd.DataFrame(rows)


def required_symbol_list(missing: pd.DataFrame) -> pd.DataFrame:
    if missing.empty:
        return pd.DataFrame(
            columns=[
                "symbol",
                "missing_fill_count",
                "last_required_signal_or_exit_date",
                "current_snapshot_last_date",
                "required_next_close_date_estimate",
                "ticker_format_used_for_fetch",
                "caveat",
            ]
        )
    rows = []
    for symbol, group in missing.groupby("symbol"):
        exit_dates = pd.to_datetime(group["original_exit_date"], errors="coerce").dropna()
        last_required = exit_dates.max() if not exit_dates.empty else SNAPSHOT_FINAL_DATE
        snapshot = load_snapshot_ohlcv(str(symbol))
        snapshot_last = snapshot["Date"].max() if not snapshot.empty else pd.NaT
        rows.append(
            {
                "symbol": symbol,
                "missing_fill_count": int(len(group)),
                "last_required_signal_or_exit_date": last_required.date().isoformat(),
                "current_snapshot_last_date": snapshot_last.date().isoformat() if pd.notna(snapshot_last) else "",
                "required_next_close_date_estimate": ESTIMATED_NEXT_CLOSE.date().isoformat(),
                "ticker_format_used_for_fetch": f"{symbol}.NS",
                "caveat": "Needs exact next tradable close after the final snapshot exit date; NSE holiday calendar not embedded.",
            }
        )
    return pd.DataFrame(rows).sort_values(["missing_fill_count", "symbol"], ascending=[False, True]).reset_index(drop=True)


def fetch_symbol_ohlcv(symbol: str, yf_module: Any, fetch_available: bool) -> dict[str, Any]:
    ticker = f"{symbol}.NS"
    if not fetch_available or yf_module is None:
        return {
            "symbol": symbol,
            "ticker": ticker,
            "fetch_attempted": False,
            "fetch_success": False,
            "rows_fetched": 0,
            "first_fetched_date": "",
            "last_fetched_date": "",
            "output_path": "",
            "failure_reason": "EXTERNAL_FETCH_LIBRARY_UNAVAILABLE",
            "caveat": "Install/use an approved research data vendor; no synthetic data written.",
        }
    try:
        raw = yf_module.download(ticker, start="2026-06-13", progress=False, auto_adjust=False, actions=False)
        df = normalize_ohlcv_frame(raw)
        if df.empty:
            return {
                "symbol": symbol,
                "ticker": ticker,
                "fetch_attempted": True,
                "fetch_success": False,
                "rows_fetched": 0,
                "first_fetched_date": "",
                "last_fetched_date": "",
                "output_path": "",
                "failure_reason": "FETCH_RETURNED_NO_USABLE_OHLCV",
                "caveat": "No usable Open/High/Low/Close/Volume rows returned.",
            }
        out_path = EXTENDED_OHLCV_DIR / f"{symbol}.csv"
        write_csv(out_path, df)
        return {
            "symbol": symbol,
            "ticker": ticker,
            "fetch_attempted": True,
            "fetch_success": True,
            "rows_fetched": int(len(df)),
            "first_fetched_date": df["Date"].min().date().isoformat(),
            "last_fetched_date": df["Date"].max().date().isoformat(),
            "output_path": rel(out_path),
            "failure_reason": "",
            "caveat": "Research-only fetched OHLCV; not committed by default.",
        }
    except Exception as exc:
        return {
            "symbol": symbol,
            "ticker": ticker,
            "fetch_attempted": True,
            "fetch_success": False,
            "rows_fetched": 0,
            "first_fetched_date": "",
            "last_fetched_date": "",
            "output_path": "",
            "failure_reason": type(exc).__name__,
            "caveat": str(exc)[:240],
        }


def fetch_extended_ohlcv(required: pd.DataFrame, fetch_available: bool, yf_module: Any) -> pd.DataFrame:
    EXTENDED_OHLCV_DIR.mkdir(parents=True, exist_ok=True)
    rows = [fetch_symbol_ohlcv(str(row["symbol"]), yf_module, fetch_available) for row in required.to_dict("records")]
    return pd.DataFrame(rows)


def availability_audit(required: pd.DataFrame, fetch_audit: pd.DataFrame) -> pd.DataFrame:
    rows = []
    by_symbol = {str(row["symbol"]): row for row in fetch_audit.to_dict("records")} if not fetch_audit.empty else {}
    for row in required.to_dict("records"):
        symbol = str(row["symbol"])
        fetched = by_symbol.get(symbol, {})
        merged = load_merged_ohlcv(symbol)
        future = merged[merged.index > SNAPSHOT_FINAL_DATE] if not merged.empty else pd.DataFrame()
        rows.append(
            {
                "symbol": symbol,
                "fetch_success": bool(fetched.get("fetch_success", False)),
                "rows_fetched": int(fetched.get("rows_fetched", 0) or 0),
                "first_fetched_date": fetched.get("first_fetched_date", ""),
                "last_fetched_date": fetched.get("last_fetched_date", ""),
                "has_next_close_after_2026_06_12": bool(not future.empty and "Close" in future.columns and pd.notna(future["Close"].iloc[0])),
                "has_next_open_after_2026_06_12": bool(not future.empty and "Open" in future.columns and pd.notna(future["Open"].iloc[0])),
                "caveat": fetched.get("caveat", "NO_FETCH_AUDIT_ROW"),
            }
        )
    return pd.DataFrame(rows)


def row_on_or_after(df: pd.DataFrame, date_value: Any) -> tuple[pd.Timestamp | None, pd.Series | None]:
    if df.empty:
        return None, None
    date = pd.Timestamp(date_value)
    future = df[df.index >= date]
    if future.empty:
        return None, None
    return future.index[0], future.iloc[0]


def row_after(df: pd.DataFrame, date_value: Any) -> tuple[pd.Timestamp | None, pd.Series | None]:
    if df.empty:
        return None, None
    date = pd.Timestamp(date_value)
    future = df[df.index > date]
    if future.empty:
        return None, None
    return future.index[0], future.iloc[0]


def scenario_prices(trade: dict[str, Any], scenario: str, df: pd.DataFrame) -> tuple[pd.Timestamp | None, float | None, pd.Timestamp | None, float | None, str]:
    if scenario == "CLOSE_BASELINE":
        return pd.Timestamp(trade["entry_date"]), float(trade["entry_price"]), pd.Timestamp(trade["exit_date"]), float(trade["exit_price"]), "OK"
    entry_dt, entry_row = (row_after(df, trade["entry_date"]) if scenario == "NEXT_CLOSE_DELAYED" else row_on_or_after(df, trade["entry_date"]))
    exit_dt, exit_row = (row_after(df, trade["exit_date"]) if scenario == "NEXT_CLOSE_DELAYED" else row_on_or_after(df, trade["exit_date"]))
    if entry_row is None or exit_row is None or entry_dt is None or exit_dt is None:
        return None, None, None, None, "MISSING_OHLC_DATE"
    if scenario == "NEXT_CLOSE_DELAYED":
        return entry_dt, float(entry_row["Close"]), exit_dt, float(exit_row["Close"]), "OK"
    if scenario in {"NEXT_OPEN", "GAP_RISK_PROXY"}:
        return entry_dt, float(entry_row["Open"]), exit_dt, float(exit_row["Open"]), "OK"
    if scenario == "WORSE_OF_OPEN_CLOSE":
        return entry_dt, max(float(entry_row["Open"]), float(entry_row["Close"])), exit_dt, min(float(exit_row["Open"]), float(exit_row["Close"])), "OK"
    return None, None, None, None, "UNKNOWN_SCENARIO"


def transform_trades(trades: pd.DataFrame, scenario: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    missing = 0
    gap_drags: list[float] = []
    for trade in trades.to_dict("records"):
        df = load_merged_ohlcv(str(trade["symbol"]))
        entry_dt, entry_price, exit_dt, exit_price, fill_status = scenario_prices(trade, scenario, df)
        if fill_status != "OK" or entry_dt is None or exit_dt is None or entry_price is None or exit_price is None or entry_price <= 0:
            missing += 1
            continue
        qty = adapter.TRADE_NOTIONAL / entry_price
        out = dict(trade)
        out["base_trade_id"] = trade.get("base_trade_id", trade.get("trade_id", ""))
        out["trade_id"] = f"DATA_UPGRADE_{scenario}-{len(rows) + 1:06d}"
        out["fill_scenario"] = scenario
        out["entry_date"] = entry_dt.date().isoformat()
        out["exit_date"] = exit_dt.date().isoformat()
        out["entry_price"] = round(entry_price, 4)
        out["exit_price"] = round(exit_price, 4)
        out["shares_or_units"] = round(qty, 6)
        out["gross_pnl"] = round((exit_price - entry_price) * qty, 4)
        out["gross_return_pct"] = round((exit_price / entry_price - 1.0) * 100.0, 4)
        out["holding_days"] = int((exit_dt - entry_dt).days)
        out["caveat"] = f"Research-only data-horizon fill scenario {scenario}; no production authorization."
        rows.append(out)
        if scenario in {"NEXT_OPEN", "GAP_RISK_PROXY"}:
            gap_drags.append((float(trade["entry_price"]) - entry_price) / float(trade["entry_price"]) * 100.0)
            gap_drags.append((exit_price - float(trade["exit_price"])) / float(trade["exit_price"]) * 100.0)
    return pd.DataFrame(rows), {
        "scenario": scenario,
        "missing_fill_count": missing,
        "avg_gap_drag_pct": round(float(np.mean(gap_drags)), 4) if gap_drags else 0.0,
    }


def build_orders(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    orders = adapter.build_child_orders(trades)
    if orders.empty:
        return orders
    mapping = trades[["trade_id", "fill_scenario"]].drop_duplicates()
    orders = orders.merge(mapping, on="trade_id", how="left")
    orders["strategy_id"] = "PRICE_ACTION_BREAKOUT_52W_DATA_UPGRADE"
    orders["source_variant"] = SELECTED_VARIANT
    return orders


def metrics_for(scenario: str, trades: pd.DataFrame, orders: pd.DataFrame) -> dict[str, Any]:
    start = str(trades["entry_date"].min()) if not trades.empty else "2020-01-01"
    end = str(trades["exit_date"].max()) if not trades.empty else SNAPSHOT_FINAL_DATE.date().isoformat()
    row = oos.group_metrics(scenario, trades, orders, start, end)
    row["fill_scenario"] = row.pop("id")
    return row


def scenario_status(row: dict[str, Any], baseline_net: float, missing_count: int) -> str:
    net = float(row.get("net_return_fees_slippage_pct", 0.0))
    dd = float(row.get("max_drawdown_pct", 0.0))
    if missing_count > 0 or net <= 0:
        return "BLOCK"
    if dd < -35 or net < baseline_net * 0.5:
        return "WATCH"
    return "PASS"


def run_fill_realism(trades: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    payload: list[tuple[str, pd.DataFrame, pd.DataFrame, dict[str, Any]]] = []
    baseline_net = 0.0
    for scenario in SCENARIOS:
        scenario_trades, timing = transform_trades(trades, scenario)
        scenario_orders = build_orders(scenario_trades)
        metric = metrics_for(scenario, scenario_trades, scenario_orders)
        if scenario == "CLOSE_BASELINE":
            baseline_net = float(metric.get("net_return_fees_slippage_pct", 0.0))
        payload.append((scenario, scenario_trades, scenario_orders, timing | metric))

    perf_rows = []
    timing_rows = []
    for scenario, scenario_trades, _scenario_orders, info in payload:
        metric = {k: v for k, v in info.items() if k in metrics_for(scenario, scenario_trades, _scenario_orders).keys()}
        missing = int(info.get("missing_fill_count", 0) or 0)
        metric["status"] = scenario_status(metric, baseline_net, missing)
        metric["fill_slippage_or_gap_drag_pct"] = info.get("avg_gap_drag_pct", 0.0)
        perf_rows.append(metric)
        timing_rows.append(
            {
                "fill_scenario": scenario,
                "fill_status": "OK" if missing == 0 else "BLOCKED_MISSING_OHLC_FIELDS",
                "missing_fill_count": missing,
                "avg_gap_drag_pct": info.get("avg_gap_drag_pct", 0.0),
                "trade_count": len(scenario_trades),
                "status": metric["status"],
            }
        )
    performance = pd.DataFrame(perf_rows)
    timing = pd.DataFrame(timing_rows)
    return performance, timing


def delayed_close_summary(performance: pd.DataFrame, timing: pd.DataFrame, previous_missing: int) -> pd.DataFrame:
    perf = performance[performance["fill_scenario"] == "NEXT_CLOSE_DELAYED"]
    time = timing[timing["fill_scenario"] == "NEXT_CLOSE_DELAYED"]
    row = perf.iloc[0].to_dict() if not perf.empty else {}
    timing_row = time.iloc[0].to_dict() if not time.empty else {}
    upgraded_missing = int(timing_row.get("missing_fill_count", previous_missing) or 0)
    upgraded_comparable = int(timing_row.get("trade_count", 0) or 0)
    return pd.DataFrame(
        [
            {
                "previous_comparable_trades": 92,
                "previous_missing_trades": previous_missing,
                "upgraded_comparable_trades": upgraded_comparable,
                "upgraded_missing_trades": upgraded_missing,
                "upgraded_net_return_fees_slippage_pct": row.get("net_return_fees_slippage_pct", np.nan),
                "upgraded_max_drawdown_pct": row.get("max_drawdown_pct", np.nan),
                "status": row.get("status", "BLOCK"),
                "caveat": "Research-only merged OHLCV; no production authorization.",
            }
        ]
    )


def readiness(
    fetch_available: bool,
    required: pd.DataFrame,
    fetch_audit: pd.DataFrame,
    availability: pd.DataFrame,
    delayed: pd.DataFrame,
    previous_missing: int,
) -> pd.DataFrame:
    upgraded_missing = int(delayed.iloc[0]["upgraded_missing_trades"]) if not delayed.empty else previous_missing
    delayed_status = str(delayed.iloc[0]["status"]) if not delayed.empty else "BLOCK"
    success_count = int(fetch_audit["fetch_success"].sum()) if "fetch_success" in fetch_audit.columns else 0
    next_close_count = int(availability["has_next_close_after_2026_06_12"].sum()) if "has_next_close_after_2026_06_12" in availability.columns else 0
    if not fetch_available:
        blocker = "DATA_EXTENSION_BLOCKED_FETCH_UNAVAILABLE"
        label = "PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_BLOCKED"
        rank_eligible = False
        next_task = "BUILD_PRICE_ACTION_52W_VENDOR_COMPARISON"
    elif upgraded_missing < previous_missing and delayed_status in {"PASS", "WATCH"}:
        blocker = "BLOCKER_REDUCED_BY_DATA_EXTENSION"
        label = "PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_PASS" if delayed_status == "PASS" else "PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_WATCH"
        rank_eligible = True
        next_task = "RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS"
    elif success_count > 0 and upgraded_missing >= previous_missing:
        blocker = "BLOCKER_CONFIRMED_AFTER_DATA_EXTENSION"
        label = "PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_BLOCKED"
        rank_eligible = False
        next_task = "KEEP_PRICE_ACTION_52W_FILL_REALISM_BLOCKED"
    else:
        blocker = "BLOCKER_REQUIRES_BETTER_VENDOR_DATA"
        label = "PRICE_ACTION_52W_FILL_REALISM_DATA_EXTENSION_BLOCKED"
        rank_eligible = False
        next_task = "BUILD_PRICE_ACTION_52W_VENDOR_COMPARISON"
    return pd.DataFrame(
        [
            {
                "data_upgrade_created": True,
                "external_fetch_available": fetch_available,
                "required_symbol_count": int(required["symbol"].nunique()) if "symbol" in required.columns else 0,
                "successful_symbol_fetch_count": success_count,
                "symbols_with_next_close_count": next_close_count,
                "delayed_close_previous_missing_count": previous_missing,
                "delayed_close_upgraded_missing_count": upgraded_missing,
                "delayed_close_upgraded_status": delayed_status,
                "fill_realism_blocker_status": blocker,
                "final_data_upgrade_label": label,
                "arena_rank_eligible_after_data_upgrade": rank_eligible,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": next_task,
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def report_text(
    ready: pd.DataFrame,
    inventory: pd.DataFrame,
    required: pd.DataFrame,
    fetch_audit: pd.DataFrame,
    availability: pd.DataFrame,
    delayed: pd.DataFrame,
    fill: pd.DataFrame,
) -> str:
    row = ready.iloc[0].to_dict()
    return f"""# Price Action 52W Data Vendor OHLC Upgrade

Research-only OHLC data-horizon extension for `VOL_TOP25_SKIP`. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final data upgrade label: `{row['final_data_upgrade_label']}`
- Fill realism blocker status: `{row['fill_realism_blocker_status']}`
- External/latest OHLC fetch available: `{row['external_fetch_available']}`
- Required symbols: `{row['required_symbol_count']}`
- Successful symbol fetches: `{row['successful_symbol_fetch_count']}`
- Symbols with next close after 2026-06-12: `{row['symbols_with_next_close_count']}`
- Delayed-close missing before/after: `{row['delayed_close_previous_missing_count']}` / `{row['delayed_close_upgraded_missing_count']}`
- Delayed-close upgraded status: `{row['delayed_close_upgraded_status']}`
- Arena rank eligible after data upgrade: `{row['arena_rank_eligible_after_data_upgrade']}`
- Promotion eligible: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{row['exact_next_task']}`

## Delayed-Close Result After Data Upgrade
{markdown_table(delayed)}

## Fill Realism After Data Upgrade
{markdown_table(fill)}

## Required Symbol List
{markdown_table(required)}

## Extended OHLC Availability
{markdown_table(availability)}

## Fetch Audit
{markdown_table(fetch_audit)}

## Source Inventory
{markdown_table(inventory)}

## Interpretation
The prior forensic audit showed the delayed-close blocker came from end-of-sample exits on `2026-06-12`. This run attempts to extend only the required symbols into a research-only reports folder. If no approved/latest external fetch is available, the system fails closed and does not fabricate next-close data.

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def update_reference_docs(ready: pd.DataFrame) -> None:
    row = ready.iloc[0]
    snippet = (
        "\n\n## Price Action 52W Data Vendor OHLC Upgrade\n"
        f"- Data upgrade label: `{row['final_data_upgrade_label']}`\n"
        f"- External fetch available: `{row['external_fetch_available']}`\n"
        f"- Required/successful symbols: `{row['required_symbol_count']}` / `{row['successful_symbol_fetch_count']}`\n"
        f"- Delayed-close missing before/after: `{row['delayed_close_previous_missing_count']}` / `{row['delayed_close_upgraded_missing_count']}`\n"
        f"- Arena rank eligible after data upgrade: `{row['arena_rank_eligible_after_data_upgrade']}`\n"
        f"- Promotion eligible: `False`\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "PRICE_ACTION_52W_FILL_MISSING_FORENSICS.md",
        DOCS / "PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE.md",
        DOCS / "PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W Data Vendor OHLC Upgrade"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    fetch_available, yf_module, fetch_name = external_fetch_library()
    missing = read_csv(MISSING_TRADES)
    required = required_symbol_list(missing)
    previous_ready = read_csv(FORENSICS_READINESS)
    previous_missing = int(previous_ready.iloc[0]["missing_fill_count"]) if not previous_ready.empty and "missing_fill_count" in previous_ready.columns else int(len(missing))

    inventory = source_inventory(fetch_available, fetch_name)
    fetch_audit = fetch_extended_ohlcv(required, fetch_available, yf_module)
    availability = availability_audit(required, fetch_audit)

    trades = selected_trades()
    fill, timing = run_fill_realism(trades)
    delayed = delayed_close_summary(fill, timing, previous_missing)
    ready = readiness(fetch_available, required, fetch_audit, availability, delayed, previous_missing)
    report = report_text(ready, inventory, required, fetch_audit, availability, delayed, fill)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(REQUIRED_SYMBOLS_OUT, required)
    write_csv(FETCH_AUDIT_OUT, fetch_audit)
    write_csv(AVAILABILITY_OUT, availability)
    write_csv(DELAYED_CLOSE_OUT, delayed)
    write_csv(FILL_REALISM_OUT, fill)
    write_csv(READINESS_OUT, ready)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(ready)

    for path in [
        SOURCE_INVENTORY_OUT,
        REQUIRED_SYMBOLS_OUT,
        FETCH_AUDIT_OUT,
        AVAILABILITY_OUT,
        DELAYED_CLOSE_OUT,
        FILL_REALISM_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
