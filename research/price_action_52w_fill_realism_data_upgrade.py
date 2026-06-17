"""Fill-realism data upgrade for Price Action Breakout 52W.

Research-only validation for the selected VOL_TOP25_SKIP frontier candidate.
It uses validated snapshot OHLCV data, rebuilds fixed fill-timing scenarios,
writes local reports only, and does not call broker/execution/router code or
mutate production state.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import price_action_52w_oos_walkforward_validation as oos
import price_action_52w_risk_overlay_experiment as overlay
import strategy_adapter_price_action_breakout_52w as adapter


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_fill_realism"
DOC_OUT = DOCS / "PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE.md"

SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
OVERLAY_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_risk_overlay"
BASE_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w"
TRADE_LEDGER = OVERLAY_DIR / "price_action_52w_overlay_trade_ledger.csv"
CHILD_ORDER_LEDGER = OVERLAY_DIR / "price_action_52w_overlay_child_order_ledger.csv"
READINESS = OVERLAY_DIR / "price_action_52w_overlay_readiness.csv"
CHAMPIONS = OVERLAY_DIR / "price_action_52w_overlay_champion_candidates.csv"
FRONTIER = OVERLAY_DIR / "price_action_52w_risk_return_frontier.csv"
BASE_TRADES = BASE_DIR / "price_action_52w_trade_ledger.csv"
BASE_ORDERS = BASE_DIR / "price_action_52w_child_order_ledger.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_fill_source_inventory.csv"
OHLCV_AUDIT_OUT = OUT_DIR / "price_action_52w_ohlcv_availability_audit.csv"
CONTRACT_OUT = OUT_DIR / "price_action_52w_fill_realism_contract.csv"
TRADE_LEDGER_OUT = OUT_DIR / "price_action_52w_fill_realism_trade_ledger.csv"
CHILD_ORDER_OUT = OUT_DIR / "price_action_52w_fill_realism_child_order_ledger.csv"
PERFORMANCE_OUT = OUT_DIR / "price_action_52w_fill_realism_performance_summary.csv"
TIMING_COMPARISON_OUT = OUT_DIR / "price_action_52w_fill_timing_comparison.csv"
OOS_SUMMARY_OUT = OUT_DIR / "price_action_52w_fill_realism_oos_summary.csv"
STRESS_FLAGS_OUT = OUT_DIR / "price_action_52w_fill_realism_stress_flags.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_fill_realism_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_fill_realism_report.md"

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


def markdown_table(df: pd.DataFrame, max_rows: int = 60) -> str:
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


def selected_trades() -> pd.DataFrame:
    trades = read_csv(TRADE_LEDGER)
    if trades.empty:
        return pd.DataFrame()
    if "overlay_variant" in trades.columns:
        trades = trades[trades["overlay_variant"].astype(str) == SELECTED_VARIANT].copy()
    return trades.sort_values(["entry_date", "symbol", "exit_date"]).reset_index(drop=True)


def source_inventory() -> pd.DataFrame:
    specs = [
        ("adapter_script", ROOT / "research" / "strategy_adapter_price_action_breakout_52w.py", "script"),
        ("overlay_script", ROOT / "research" / "price_action_52w_risk_overlay_experiment.py", "script"),
        ("stress_script", ROOT / "research" / "price_action_52w_robustness_stress_tests.py", "script"),
        ("overlay_trade_ledger", TRADE_LEDGER, "csv"),
        ("overlay_child_order_ledger", CHILD_ORDER_LEDGER, "csv"),
        ("overlay_readiness", READINESS, "csv"),
        ("overlay_champions", CHAMPIONS, "csv"),
        ("overlay_frontier", FRONTIER, "csv"),
        ("base_trade_ledger", BASE_TRADES, "csv"),
        ("base_child_order_ledger", BASE_ORDERS, "csv"),
        ("snapshot_data_cache", SNAPSHOT_CACHE, "folder"),
        ("universal_child_order_execution_ledger", ROOT / "research" / "universal_child_order_execution_ledger.py", "script"),
    ]
    rows = []
    for name, path, kind in specs:
        df = read_csv(path) if kind == "csv" else pd.DataFrame()
        columns = list(df.columns.astype(str)) if not df.empty else []
        latest = ""
        if kind == "folder" and path.exists():
            files = list(path.glob("*.csv"))
            row_count = len(files)
            sample = adapter.normalize_ohlcv(files[0]) if files else pd.DataFrame()
            columns = list(sample.columns.astype(str)) if not sample.empty else []
            symbol_count = row_count
        else:
            row_count = len(df) if not df.empty else 0
            symbol_count = int(df["symbol"].nunique()) if "symbol" in df.columns else 0
        for col in ["Date", "date", "entry_date", "exit_date"]:
            if col in df.columns:
                parsed = pd.to_datetime(df[col], errors="coerce").dropna()
                latest = parsed.max().date().isoformat() if not parsed.empty else ""
                break
        has = {col.lower(): col in columns for col in ["Open", "High", "Low", "Close", "Volume"]}
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": int(row_count),
                "symbol_count": symbol_count,
                "columns": ";".join(columns),
                "has_open": has["open"],
                "has_high": has["high"],
                "has_low": has["low"],
                "has_close": has["close"],
                "has_volume": has["volume"],
                "latest_data_date": latest,
                "usable_for_fill_realism": bool(path.exists() and (kind == "folder" or not df.empty)),
                "caveat": "Validated snapshot OHLCV; root data_cache not used." if name == "snapshot_data_cache" else "",
            }
        )
    return pd.DataFrame(rows)


def ohlcv_availability(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for symbol in sorted(trades["symbol"].astype(str).unique()) if not trades.empty else []:
        df = load_ohlcv(symbol)
        trade_dates = set(pd.to_datetime(trades.loc[trades["symbol"].astype(str) == symbol, "entry_date"], errors="coerce").dropna())
        trade_dates.update(pd.to_datetime(trades.loc[trades["symbol"].astype(str) == symbol, "exit_date"], errors="coerce").dropna())
        missing_dates = sum(1 for dt in trade_dates if dt not in df.index)
        cols = set(df.columns.astype(str)) if not df.empty else set()
        has_open = "Open" in cols
        has_high = "High" in cols
        has_low = "Low" in cols
        has_close = "Close" in cols
        has_volume = "Volume" in cols
        rows.append(
            {
                "symbol": symbol,
                "has_open": has_open,
                "has_high": has_high,
                "has_low": has_low,
                "has_close": has_close,
                "has_volume": has_volume,
                "missing_dates_count": missing_dates,
                "usable_for_next_open_fill": bool(has_open and missing_dates == 0),
                "usable_for_intraday_stop_proxy": bool(has_high and has_low and missing_dates == 0),
                "usable_for_worse_of_open_close": bool(has_open and has_close and missing_dates == 0),
                "caveat": "" if not df.empty and missing_dates == 0 else "MISSING_SNAPSHOT_ROWS_OR_OHLC_FIELDS",
            }
        )
    return pd.DataFrame(rows)


def fill_contract() -> pd.DataFrame:
    rows = [
        ("CLOSE_BASELINE", "Existing close-based fill from selected overlay ledger.", "entry/exit close in ledger", True, "Baseline only; not execution proof."),
        ("NEXT_CLOSE_DELAYED", "Delay both entry and exit to next available close after recorded fill date.", "next close", True, "Tests one-bar delayed execution."),
        ("NEXT_OPEN", "Use next available open on/after recorded fill date for entry and exit.", "open on/after date", True, "Requires Open field."),
        ("WORSE_OF_OPEN_CLOSE", "Use max(open, close) for long entry and min(open, close) for long exit.", "worse open/close", True, "Conservative same-day proxy."),
        ("ATR_STOP_INTRADAY_PROXY", "Use entry close and adverse exit-day low as conservative intraday stop proxy.", "exit-day low", True, "Requires High/Low; intentionally adverse."),
        ("GAP_RISK_PROXY", "Use open-on/after fill dates and measure entry/exit gaps versus close baseline.", "open gap", True, "Quantifies gap drag; same price logic as NEXT_OPEN."),
    ]
    return pd.DataFrame(rows, columns=["fill_scenario", "method", "price_source", "fixed_rule", "caveat"])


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
    if entry_row is None or exit_row is None:
        return None, None, None, None, "MISSING_OHLC_DATE"

    if scenario == "NEXT_CLOSE_DELAYED":
        return entry_dt, float(entry_row["Close"]), exit_dt, float(exit_row["Close"]), "OK"
    if scenario in {"NEXT_OPEN", "GAP_RISK_PROXY"}:
        return entry_dt, float(entry_row["Open"]), exit_dt, float(exit_row["Open"]), "OK"
    if scenario == "WORSE_OF_OPEN_CLOSE":
        return entry_dt, max(float(entry_row["Open"]), float(entry_row["Close"])), exit_dt, min(float(exit_row["Open"]), float(exit_row["Close"])), "OK"
    if scenario == "ATR_STOP_INTRADAY_PROXY":
        return entry_dt, float(entry_row["Close"]), exit_dt, min(float(exit_row["Low"]), float(trade["exit_price"])), "OK"
    return None, None, None, None, "UNKNOWN_SCENARIO"


def transform_trades(trades: pd.DataFrame, scenario: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    rows = []
    missing = 0
    gap_drags: list[float] = []
    for trade in trades.to_dict("records"):
        df = load_ohlcv(str(trade["symbol"]))
        entry_dt, entry_price, exit_dt, exit_price, fill_status = scenario_prices(trade, scenario, df)
        if fill_status != "OK" or entry_dt is None or exit_dt is None or entry_price is None or exit_price is None or entry_price <= 0:
            missing += 1
            continue
        qty = adapter.TRADE_NOTIONAL / entry_price
        out = dict(trade)
        out["base_trade_id"] = trade.get("base_trade_id", trade.get("trade_id", ""))
        out["trade_id"] = f"{scenario}-{len(rows) + 1:06d}"
        out["fill_scenario"] = scenario
        out["entry_date"] = entry_dt.date().isoformat()
        out["exit_date"] = exit_dt.date().isoformat()
        out["entry_price"] = round(entry_price, 4)
        out["exit_price"] = round(exit_price, 4)
        out["shares_or_units"] = round(qty, 6)
        out["gross_pnl"] = round((exit_price - entry_price) * qty, 4)
        out["gross_return_pct"] = round((exit_price / entry_price - 1.0) * 100.0, 4)
        out["holding_days"] = int((exit_dt - entry_dt).days)
        out["caveat"] = f"Research-only fill realism scenario {scenario}; no production authorization."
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
    orders["strategy_id"] = "PRICE_ACTION_BREAKOUT_52W_FILL_REALISM"
    orders["source_variant"] = SELECTED_VARIANT
    return orders


def metrics_for(scenario: str, trades: pd.DataFrame, orders: pd.DataFrame) -> dict[str, Any]:
    start = str(trades["entry_date"].min()) if not trades.empty else "2020-01-01"
    end = str(trades["exit_date"].max()) if not trades.empty else "2026-06-12"
    row = oos.group_metrics(scenario, trades, orders, start, end)
    row["fill_scenario"] = row.pop("id")
    return row


def oos_summary_for(scenario: str, trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    date_index = oos.snapshot_date_index()
    splits = oos.build_splits(date_index)
    split_trades = oos.assign_by_entry(trades, splits, "split_id", "start_date", "end_date")
    split_orders = oos.attach_order_group(orders, split_trades, "split_id")
    perf = oos.performance_for_windows(splits, split_trades, split_orders, "split_id", "start_date", "end_date", "split_id")
    perf.insert(0, "fill_scenario", scenario)
    return perf


def scenario_status(row: dict[str, Any], baseline_net: float, fill_status: str) -> str:
    net = float(row["net_return_fees_slippage_pct"])
    dd = float(row["max_drawdown_pct"])
    if fill_status != "OK" or net <= 0:
        return "BLOCK"
    if dd < -35 or net < baseline_net * 0.5:
        return "WATCH"
    return "PASS"


def stress_flags(performance: pd.DataFrame, timing: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for record in performance.to_dict("records"):
        scenario = record["fill_scenario"]
        timing_row = timing[timing["fill_scenario"] == scenario]
        status = str(record.get("status", "BLOCK"))
        rows.append(
            {
                "fill_scenario": scenario,
                "status": status,
                "evidence": (
                    f"net {record['net_return_fees_slippage_pct']}%, DD {record['max_drawdown_pct']}%, "
                    f"missing fills {int(timing_row['missing_fill_count'].iloc[0]) if not timing_row.empty else 0}"
                ),
            }
        )
    return pd.DataFrame(rows)


def readiness(performance: pd.DataFrame, timing: pd.DataFrame, ohlcv: pd.DataFrame) -> pd.DataFrame:
    by = {row["fill_scenario"]: row for row in performance.to_dict("records")}
    baseline = by.get("CLOSE_BASELINE", {})
    next_open = by.get("NEXT_OPEN", {})
    delayed = by.get("NEXT_CLOSE_DELAYED", {})
    worse = by.get("WORSE_OF_OPEN_CLOSE", {})
    intraday = by.get("ATR_STOP_INTRADAY_PROXY", {})
    required = ["NEXT_OPEN", "NEXT_CLOSE_DELAYED", "WORSE_OF_OPEN_CLOSE"]
    statuses = {scenario: str(by.get(scenario, {}).get("status", "BLOCK")) for scenario in required}
    if all(status == "PASS" for status in statuses.values()):
        final_status = "PASS"
        label = "PRICE_ACTION_52W_FILL_REALISM_PASS_SHADOW_CANDIDATE"
        rank_eligible = True
        next_task = "RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS"
    elif all(status in {"PASS", "WATCH"} for status in statuses.values()):
        final_status = "WATCH"
        label = "PRICE_ACTION_52W_FILL_REALISM_WATCH_SHADOW_CANDIDATE"
        rank_eligible = True
        next_task = "RECERTIFY_PRICE_ACTION_52W_ARENA_STATUS"
    else:
        final_status = "BLOCK"
        label = "PRICE_ACTION_52W_FILL_REALISM_BLOCKED"
        rank_eligible = False
        next_task = "BUILD_PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE"
    return pd.DataFrame(
        [
            {
                "fill_realism_upgrade_created": True,
                "ohlcv_data_available": bool(not ohlcv.empty and ohlcv[["has_open", "has_high", "has_low", "has_close", "has_volume"]].all().all()),
                "selected_candidate_variant": SELECTED_VARIANT,
                "next_open_fill_test_ran": "NEXT_OPEN" in by,
                "delayed_close_fill_test_ran": "NEXT_CLOSE_DELAYED" in by,
                "worse_of_open_close_test_ran": "WORSE_OF_OPEN_CLOSE" in by,
                "intraday_stop_proxy_ran": "ATR_STOP_INTRADAY_PROXY" in by,
                "baseline_net_return_fees_slippage_pct": baseline.get("net_return_fees_slippage_pct", np.nan),
                "next_open_net_return_fees_slippage_pct": next_open.get("net_return_fees_slippage_pct", np.nan),
                "delayed_close_net_return_fees_slippage_pct": delayed.get("net_return_fees_slippage_pct", np.nan),
                "worse_of_open_close_net_return_fees_slippage_pct": worse.get("net_return_fees_slippage_pct", np.nan),
                "baseline_max_drawdown_pct": baseline.get("max_drawdown_pct", np.nan),
                "next_open_max_drawdown_pct": next_open.get("max_drawdown_pct", np.nan),
                "delayed_close_max_drawdown_pct": delayed.get("max_drawdown_pct", np.nan),
                "worse_of_open_close_max_drawdown_pct": worse.get("max_drawdown_pct", np.nan),
                "intraday_stop_proxy_net_return_fees_slippage_pct": intraday.get("net_return_fees_slippage_pct", np.nan),
                "intraday_stop_proxy_max_drawdown_pct": intraday.get("max_drawdown_pct", np.nan),
                "fill_realism_status": final_status,
                "final_fill_realism_label": label,
                "arena_rank_eligible_after_fill_realism": rank_eligible,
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


def report_text(ready: pd.DataFrame, inventory: pd.DataFrame, ohlcv: pd.DataFrame, timing: pd.DataFrame, performance: pd.DataFrame, oos_perf: pd.DataFrame, flags: pd.DataFrame) -> str:
    row = ready.iloc[0].to_dict()
    return f"""# Price Action 52W Fill Realism Data Upgrade

Research-only fill-realism validation for `VOL_TOP25_SKIP`. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final fill realism label: `{row['final_fill_realism_label']}`
- Fill realism status: `{row['fill_realism_status']}`
- Selected candidate variant: `{row['selected_candidate_variant']}`
- OHLCV data available: `{row['ohlcv_data_available']}`
- Baseline net/DD: `{row['baseline_net_return_fees_slippage_pct']}%` / `{row['baseline_max_drawdown_pct']}%`
- Next-open net/DD: `{row['next_open_net_return_fees_slippage_pct']}%` / `{row['next_open_max_drawdown_pct']}%`
- Delayed-close net/DD: `{row['delayed_close_net_return_fees_slippage_pct']}%` / `{row['delayed_close_max_drawdown_pct']}%`
- Worse-of open/close net/DD: `{row['worse_of_open_close_net_return_fees_slippage_pct']}%` / `{row['worse_of_open_close_max_drawdown_pct']}%`
- Arena rank eligible after fill realism: `{row['arena_rank_eligible_after_fill_realism']}`
- Promotion eligible: `False`
- Exact next task: `{row['exact_next_task']}`

## OHLCV Availability
{markdown_table(ohlcv)}

## Fill Timing Comparison
{markdown_table(timing)}

## Performance Summary
{markdown_table(performance)}

## OOS Summary
{markdown_table(oos_perf)}

## Stress Flags
{markdown_table(flags)}

## Source Inventory
{markdown_table(inventory)}

## Interpretation
`VOL_TOP25_SKIP` survives only as a shadow research candidate if next-open, delayed-close, and worse-of open/close tests remain profitable without missing OHLC fields. Promotion remains disabled because fill tests are still research proxies, PIT/corporate-action evidence is not production-grade, and no live execution proof exists.

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def update_reference_docs(ready: pd.DataFrame) -> None:
    row = ready.iloc[0]
    snippet = (
        "\n\n## Price Action 52W Fill Realism Update\n"
        f"- Fill realism label: `{row['final_fill_realism_label']}`\n"
        f"- Fill realism status: `{row['fill_realism_status']}`\n"
        f"- Selected candidate: `{row['selected_candidate_variant']}`\n"
        f"- Next-open return/DD: `{row['next_open_net_return_fees_slippage_pct']}%` / `{row['next_open_max_drawdown_pct']}%`\n"
        f"- Promotion eligible: `False`\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT.md",
        DOCS / "PRICE_ACTION_52W_ROBUSTNESS_STRESS_TESTS.md",
        DOCS / "STRATEGY_ADAPTER_PRICE_ACTION_BREAKOUT_52W.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W Fill Realism Update"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    inventory = source_inventory()
    trades = selected_trades()
    ohlcv = ohlcv_availability(trades)
    contract = fill_contract()
    scenarios = ["CLOSE_BASELINE", "NEXT_CLOSE_DELAYED", "NEXT_OPEN", "WORSE_OF_OPEN_CLOSE", "ATR_STOP_INTRADAY_PROXY", "GAP_RISK_PROXY"]

    all_trades = []
    all_orders = []
    perf_rows = []
    timing_rows = []
    oos_rows = []
    baseline_net = np.nan
    scenario_payload: list[tuple[str, pd.DataFrame, pd.DataFrame, dict[str, Any]]] = []
    for scenario in scenarios:
        scenario_trades, timing = transform_trades(trades, scenario)
        scenario_orders = build_orders(scenario_trades)
        metric = metrics_for(scenario, scenario_trades, scenario_orders)
        if scenario == "CLOSE_BASELINE":
            baseline_net = float(metric["net_return_fees_slippage_pct"])
        scenario_payload.append((scenario, scenario_trades, scenario_orders, timing | metric))

    if not np.isfinite(baseline_net):
        baseline_net = 0.0

    for scenario, scenario_trades, scenario_orders, info in scenario_payload:
        metric = {k: v for k, v in info.items() if k in metrics_for(scenario, scenario_trades, scenario_orders).keys()}
        metric["status"] = scenario_status(metric, baseline_net, "OK" if info.get("missing_fill_count", 0) == 0 else "BLOCKED_MISSING_OHLC_FIELDS")
        metric["fill_slippage_or_gap_drag_pct"] = info.get("avg_gap_drag_pct", 0.0)
        perf_rows.append(metric)
        timing_rows.append(
            {
                "fill_scenario": scenario,
                "fill_status": "OK" if info.get("missing_fill_count", 0) == 0 else "BLOCKED_MISSING_OHLC_FIELDS",
                "missing_fill_count": info.get("missing_fill_count", 0),
                "avg_gap_drag_pct": info.get("avg_gap_drag_pct", 0.0),
                "trade_count": len(scenario_trades),
                "status": metric["status"],
            }
        )
        if not scenario_trades.empty:
            all_trades.append(scenario_trades)
        if not scenario_orders.empty:
            all_orders.append(scenario_orders)
        oos_rows.append(oos_summary_for(scenario, scenario_trades, scenario_orders))

    trade_ledger = pd.concat(all_trades, ignore_index=True) if all_trades else pd.DataFrame()
    order_ledger = pd.concat(all_orders, ignore_index=True) if all_orders else pd.DataFrame()
    performance = pd.DataFrame(perf_rows)
    timing = pd.DataFrame(timing_rows)
    oos_perf = pd.concat(oos_rows, ignore_index=True) if oos_rows else pd.DataFrame()
    if not oos_perf.empty:
        oos_summary = oos_perf[oos_perf["is_oos"].astype(bool)].groupby("fill_scenario").agg(
            oos_profitable_window_count=("net_return_fees_slippage_pct", lambda s: int((s > 0).sum())),
            worst_oos_window_return=("net_return_fees_slippage_pct", "min"),
            total_oos_return=("net_return_fees_slippage_pct", "sum"),
        ).reset_index()
        performance = performance.merge(oos_summary, on="fill_scenario", how="left")
    else:
        performance["oos_profitable_window_count"] = 0
        performance["worst_oos_window_return"] = np.nan
        performance["total_oos_return"] = np.nan
    flags = stress_flags(performance, timing)
    ready = readiness(performance, timing, ohlcv)
    report = report_text(ready, inventory, ohlcv, timing, performance, oos_perf, flags)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(OHLCV_AUDIT_OUT, ohlcv)
    write_csv(CONTRACT_OUT, contract)
    write_csv(TRADE_LEDGER_OUT, trade_ledger)
    write_csv(CHILD_ORDER_OUT, order_ledger)
    write_csv(PERFORMANCE_OUT, performance)
    write_csv(TIMING_COMPARISON_OUT, timing)
    write_csv(OOS_SUMMARY_OUT, oos_perf)
    write_csv(STRESS_FLAGS_OUT, flags)
    write_csv(READINESS_OUT, ready)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(ready)

    for path in [
        SOURCE_INVENTORY_OUT,
        OHLCV_AUDIT_OUT,
        CONTRACT_OUT,
        TRADE_LEDGER_OUT,
        CHILD_ORDER_OUT,
        PERFORMANCE_OUT,
        TIMING_COMPARISON_OUT,
        OOS_SUMMARY_OUT,
        STRESS_FLAGS_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
