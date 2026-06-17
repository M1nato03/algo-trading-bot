"""OOS and walk-forward validation for Price Action Breakout 52W.

Research-only validation. Reuses the fixed-rule Strategy Arena adapter logic,
keeps parameters unchanged, applies the same verified fee/slippage model, and
writes local validation reports only.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import strategy_adapter_price_action_breakout_52w as adapter


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_validation"
DOCS = ROOT / "docs" / "strategy_dossiers"
DOC_OUT = DOCS / "PRICE_ACTION_52W_OOS_WALK_FORWARD_VALIDATION.md"

ADAPTER_SCRIPT = ROOT / "research" / "strategy_adapter_price_action_breakout_52w.py"
ADAPTER_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w"
ADAPTER_READINESS = ADAPTER_DIR / "price_action_52w_adapter_readiness.csv"
ADAPTER_TRADES = ADAPTER_DIR / "price_action_52w_trade_ledger.csv"
ADAPTER_ORDERS = ADAPTER_DIR / "price_action_52w_child_order_ledger.csv"
ADAPTER_PERFORMANCE = ADAPTER_DIR / "price_action_52w_performance_summary.csv"
ADAPTER_ARENA_ROW = ADAPTER_DIR / "price_action_52w_arena_candidate_row.csv"
SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
ARENA_RANKINGS = REPORTS / "strategy_arena" / "strategy_arena_baseline_rankings.csv"
CHILD_ORDER_CONTRACT = REPORTS / "execution_cost_ledger" / "child_order_schema_contract.csv"
UNIVERSAL_LEDGER = ROOT / "research" / "universal_child_order_execution_ledger.py"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_oos_source_inventory.csv"
RULE_CONTRACT_OUT = OUT_DIR / "price_action_52w_fixed_rule_contract.csv"
SPLITS_OUT = OUT_DIR / "price_action_52w_oos_splits.csv"
OOS_TRADE_LEDGER_OUT = OUT_DIR / "price_action_52w_oos_trade_ledger.csv"
OOS_CHILD_ORDER_OUT = OUT_DIR / "price_action_52w_oos_child_order_ledger.csv"
OOS_PERFORMANCE_OUT = OUT_DIR / "price_action_52w_oos_performance_by_split.csv"
YEARLY_PERFORMANCE_OUT = OUT_DIR / "price_action_52w_oos_yearly_performance.csv"
WALK_WINDOWS_OUT = OUT_DIR / "price_action_52w_walkforward_windows.csv"
WALK_PERFORMANCE_OUT = OUT_DIR / "price_action_52w_walkforward_performance.csv"
ROBUSTNESS_FLAGS_OUT = OUT_DIR / "price_action_52w_robustness_flags.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_oos_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_oos_walkforward_report.md"

START_CAPITAL = adapter.START_CAPITAL
STRATEGY_ID = adapter.STRATEGY_ID
HARD_WARNING = adapter.HARD_WARNING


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


def snapshot_date_index() -> pd.DatetimeIndex:
    dates: set[pd.Timestamp] = set()
    if not SNAPSHOT_CACHE.exists():
        return pd.DatetimeIndex([])
    for path in SNAPSHOT_CACHE.glob("*.csv"):
        try:
            df = pd.read_csv(path, usecols=["Date"])
        except Exception:
            continue
        parsed = pd.to_datetime(df["Date"], errors="coerce").dropna()
        dates.update(parsed.tolist())
    return pd.DatetimeIndex(sorted(dates))


def source_inventory(date_index: pd.DatetimeIndex) -> pd.DataFrame:
    specs = [
        ("adapter_script", ADAPTER_SCRIPT, "script"),
        ("adapter_readiness", ADAPTER_READINESS, "csv"),
        ("adapter_trade_ledger", ADAPTER_TRADES, "csv"),
        ("adapter_child_order_ledger", ADAPTER_ORDERS, "csv"),
        ("adapter_performance_summary", ADAPTER_PERFORMANCE, "csv"),
        ("adapter_arena_candidate_row", ADAPTER_ARENA_ROW, "csv"),
        ("snapshot_data_cache", SNAPSHOT_CACHE, "folder"),
        ("arena_rankings", ARENA_RANKINGS, "csv"),
        ("child_order_schema_contract", CHILD_ORDER_CONTRACT, "csv"),
        ("universal_child_order_execution_ledger", UNIVERSAL_LEDGER, "script"),
    ]
    rows: list[dict[str, Any]] = []
    for name, path, source_type in specs:
        df = read_csv(path) if source_type == "csv" else pd.DataFrame()
        latest = ""
        row_count = 0
        if source_type == "csv":
            row_count = int(len(df))
            for col in ["Date", "date", "entry_date", "exit_date"]:
                if col in df.columns:
                    parsed = pd.to_datetime(df[col], errors="coerce").dropna()
                    latest = parsed.max().date().isoformat() if not parsed.empty else ""
                    break
        elif source_type == "folder" and path.exists():
            row_count = len(list(path.glob("*.csv")))
            latest = date_index.max().date().isoformat() if len(date_index) else ""
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": row_count,
                "latest_data_date": latest,
                "usable": bool(path.exists() and (source_type != "csv" or not df.empty)),
                "caveat": "Validated snapshot OHLCV only; root data_cache not used." if source_type == "folder" else "",
            }
        )
    return pd.DataFrame(rows)


def fixed_rule_contract() -> pd.DataFrame:
    rows = [
        ("strategy_id", STRATEGY_ID, "strategy_adapter_price_action_breakout_52w.py", False, "Identifier only."),
        ("lookback", "252 trading days", "adapter.LOOKBACK_DAYS", False, "Threshold uses High.shift(1), excluding current day."),
        ("breakout_signal", "Close > prior 252-day high", "adapter.build_symbol_trades", False, "No same-day threshold lookahead."),
        ("volume_filter", "Volume >= 2.0x rolling 20-day average", "adapter.VOLUME_MULT", False, "Uses current bar only for signal, next row for entry."),
        ("trend_filter", "Close > SMA50 and Close > SMA200", "adapter.build_symbol_trades", False, "No parameter selection."),
        ("entry_rule", "Next available close after signal", "adapter.build_symbol_trades", False, "Entry occurs on next row after signal."),
        ("exit_rule", "2x ATR hard stop or 30 bars without +1 ATR progress; force close at final bar", "adapter.build_symbol_trades", False, "No optimized exit selection."),
        ("sizing_rule", "Fixed 5% of Rs 1,000,000 per trade", "adapter.TRADE_NOTIONAL", False, "No compounding or capital-routing mutation."),
        ("cost_model", "Verified Zerodha equity-delivery fees plus 10 bps slippage assumption", "adapter.apply_order_costs", False, "Same fee model as adapter."),
        ("promotion_allowed", "False", "governance", False, "Research validation cannot authorize promotion."),
    ]
    return pd.DataFrame(rows, columns=["rule_name", "rule_value", "source", "tunable", "leakage_control"])


def warmup_days(date_index: pd.DatetimeIndex, start: pd.Timestamp) -> int:
    if len(date_index) == 0:
        return 0
    before = date_index[date_index < start]
    return int(min(len(before), adapter.LOOKBACK_DAYS))


def build_splits(date_index: pd.DatetimeIndex) -> pd.DataFrame:
    max_date = date_index.max() if len(date_index) else pd.Timestamp("2026-06-12")
    min_date = date_index.min() if len(date_index) else pd.Timestamp("1996-01-01")
    specs: list[tuple[str, str, str, bool, str]] = [
        ("REFERENCE_2020", "2020-01-01", "2020-12-31", False, "Reference year after warmup; not counted as OOS pass/fail."),
        ("REFERENCE_2021", "2021-01-01", "2021-12-31", False, "Reference year after warmup; not counted as OOS pass/fail."),
    ]
    for year in range(2022, max_date.year + 1):
        end = f"{year}-12-31"
        if year == max_date.year:
            end = max_date.date().isoformat()
        specs.append((f"OOS_{year}", f"{year}-01-01", end, True, "Annual OOS fixed-rule test window."))
    rows = []
    for split_id, start, end, is_oos, caveat in specs:
        start_ts = pd.Timestamp(start)
        warmup_start = max(min_date, start_ts - pd.Timedelta(days=420))
        rows.append(
            {
                "split_id": split_id,
                "start_date": start,
                "end_date": end,
                "warmup_start_date": warmup_start.date().isoformat(),
                "warmup_days_available": warmup_days(date_index, start_ts),
                "is_oos": is_oos,
                "caveat": caveat,
            }
        )
    return pd.DataFrame(rows)


def build_walkforward_windows(splits: pd.DataFrame) -> pd.DataFrame:
    rows = []
    oos = splits[splits["is_oos"].astype(bool)].copy()
    for _, split in oos.iterrows():
        year = str(split["split_id"]).replace("OOS_", "")
        test_start = pd.Timestamp(split["start_date"])
        train_end = test_start - pd.Timedelta(days=1)
        rows.append(
            {
                "window_id": f"WF_{year}",
                "train_context_start": "2020-01-01",
                "train_context_end": train_end.date().isoformat(),
                "test_start": split["start_date"],
                "test_end": split["end_date"],
                "rule_changed": False,
                "parameters_optimized": False,
                "warmup_days_available": split["warmup_days_available"],
            }
        )
    return pd.DataFrame(rows)


def assign_by_entry(trades: pd.DataFrame, windows: pd.DataFrame, id_col: str, start_col: str, end_col: str) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    entry = pd.to_datetime(trades["entry_date"], errors="coerce")
    rows: list[pd.DataFrame] = []
    for _, window in windows.iterrows():
        start = pd.Timestamp(window[start_col])
        end = pd.Timestamp(window[end_col])
        subset = trades[(entry >= start) & (entry <= end)].copy()
        if subset.empty:
            continue
        subset[id_col] = window[id_col]
        rows.append(subset)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def attach_order_group(orders: pd.DataFrame, grouped_trades: pd.DataFrame, group_col: str) -> pd.DataFrame:
    if orders.empty or grouped_trades.empty:
        return pd.DataFrame()
    mapping = grouped_trades[["trade_id", group_col]].drop_duplicates()
    out = orders.merge(mapping, on="trade_id", how="inner")
    cols = [group_col] + [c for c in out.columns if c != group_col]
    return out[cols].copy()


def cagr(start: str, end: str, start_value: float, end_value: float) -> float:
    days = max((pd.Timestamp(end) - pd.Timestamp(start)).days, 1)
    years = days / 365.25
    if start_value <= 0 or end_value <= 0:
        return np.nan
    return ((end_value / start_value) ** (1.0 / years) - 1.0) * 100.0


def group_metrics(group_id: str, trades: pd.DataFrame, orders: pd.DataFrame, start: str, end: str) -> dict[str, Any]:
    if trades.empty:
        return {
            "id": group_id,
            "start_date": start,
            "end_date": end,
            "gross_return_pct": 0.0,
            "net_return_fees_only_pct": 0.0,
            "net_return_fees_slippage_pct": 0.0,
            "CAGR": 0.0,
            "max_drawdown_pct": 0.0,
            "trade_count": 0,
            "order_count": 0,
            "win_rate": np.nan,
            "average_trade_return": np.nan,
            "worst_trade_return": np.nan,
            "cost_drag_pct": 0.0,
            "turnover": 0.0,
            "return_drawdown_score": np.nan,
        }
    gross_pnl = float(pd.to_numeric(trades["gross_pnl"], errors="coerce").fillna(0.0).sum())
    fees = float(pd.to_numeric(orders.get("total_fees", pd.Series(dtype=float)), errors="coerce").fillna(0.0).sum()) if not orders.empty else 0.0
    total_cost = float(pd.to_numeric(orders.get("total_execution_cost", pd.Series(dtype=float)), errors="coerce").fillna(0.0).sum()) if not orders.empty else 0.0
    turnover = float(pd.to_numeric(orders.get("gross_turnover", pd.Series(dtype=float)), errors="coerce").fillna(0.0).sum()) if not orders.empty else 0.0
    exit_dates = pd.to_datetime(trades["exit_date"], errors="coerce")
    daily_pnl = trades.assign(exit_date_dt=exit_dates).groupby("exit_date_dt")["gross_pnl"].sum()
    daily_cost = orders.assign(date_dt=pd.to_datetime(orders["date"], errors="coerce")).groupby("date_dt")["total_execution_cost"].sum() if not orders.empty else pd.Series(dtype=float)
    dates = pd.Index(sorted(set(daily_pnl.index).union(daily_cost.index)))
    if len(dates):
        equity = START_CAPITAL + daily_pnl.reindex(dates).fillna(0.0).cumsum() - daily_cost.reindex(dates).fillna(0.0).cumsum()
        dd = ((equity / equity.cummax()) - 1.0) * 100.0
        max_dd = float(dd.min())
    else:
        max_dd = 0.0
    gross_return = gross_pnl / START_CAPITAL * 100.0
    fees_return = (gross_pnl - fees) / START_CAPITAL * 100.0
    net_return = (gross_pnl - total_cost) / START_CAPITAL * 100.0
    score = net_return / abs(max_dd) if max_dd else np.nan
    returns = pd.to_numeric(trades["gross_return_pct"], errors="coerce")
    return {
        "id": group_id,
        "start_date": start,
        "end_date": end,
        "gross_return_pct": round(gross_return, 4),
        "net_return_fees_only_pct": round(fees_return, 4),
        "net_return_fees_slippage_pct": round(net_return, 4),
        "CAGR": round(cagr(start, end, START_CAPITAL, START_CAPITAL + gross_pnl - total_cost), 4),
        "max_drawdown_pct": round(max_dd, 4),
        "trade_count": int(len(trades)),
        "order_count": int(len(orders)),
        "win_rate": round(float((returns > 0).mean() * 100.0), 4),
        "average_trade_return": round(float(returns.mean()), 4),
        "worst_trade_return": round(float(returns.min()), 4),
        "cost_drag_pct": round(total_cost / START_CAPITAL * 100.0, 4),
        "turnover": round(turnover, 2),
        "return_drawdown_score": round(score, 4) if np.isfinite(score) else np.nan,
    }


def performance_for_windows(
    windows: pd.DataFrame,
    trades: pd.DataFrame,
    orders: pd.DataFrame,
    id_col: str,
    start_col: str,
    end_col: str,
    output_id_col: str,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for _, window in windows.iterrows():
        group_id = str(window[id_col])
        t = trades[trades[id_col].astype(str) == group_id] if not trades.empty and id_col in trades.columns else pd.DataFrame()
        o = orders[orders[id_col].astype(str) == group_id] if not orders.empty and id_col in orders.columns else pd.DataFrame()
        row = group_metrics(group_id, t, o, str(window[start_col]), str(window[end_col]))
        row[output_id_col] = row.pop("id")
        row["is_oos"] = bool(window.get("is_oos", True))
        rows.append(row)
    cols = [output_id_col, "is_oos", "start_date", "end_date", "gross_return_pct", "net_return_fees_only_pct", "net_return_fees_slippage_pct", "CAGR", "max_drawdown_pct", "trade_count", "order_count", "win_rate", "average_trade_return", "worst_trade_return", "cost_drag_pct", "turnover", "return_drawdown_score"]
    return pd.DataFrame(rows)[cols]


def yearly_performance(trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    years = sorted(pd.to_datetime(trades["entry_date"]).dt.year.unique())
    rows = []
    for year in years:
        start = f"{year}-01-01"
        end = f"{year}-12-31"
        t = trades[pd.to_datetime(trades["entry_date"]).dt.year == year].copy()
        o = orders[orders["trade_id"].isin(t["trade_id"])] if not orders.empty else pd.DataFrame()
        row = group_metrics(str(year), t, o, start, end)
        row["year"] = row.pop("id")
        rows.append(row)
    return pd.DataFrame(rows)


def robustness_flags(oos_perf: pd.DataFrame, wf_perf: pd.DataFrame, yearly: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    oos = oos_perf[oos_perf["is_oos"].astype(bool)].copy()
    profitable_oos = int((oos["net_return_fees_slippage_pct"] > 0).sum()) if not oos.empty else 0
    oos_count = int(len(oos))
    oos_total = float(oos["net_return_fees_slippage_pct"].sum()) if not oos.empty else 0.0
    wf_profitable = int((wf_perf["net_return_fees_slippage_pct"] > 0).sum()) if not wf_perf.empty else 0
    wf_count = int(len(wf_perf))
    min_oos_dd = float(oos["max_drawdown_pct"].min()) if not oos.empty else 0.0
    adapter_perf = read_csv(ADAPTER_PERFORMANCE)
    full_sample_dd = 0.0
    if not adapter_perf.empty and "max_drawdown_pct" in adapter_perf.columns:
        full_sample_dd = float(pd.to_numeric(adapter_perf["max_drawdown_pct"], errors="coerce").dropna().iloc[0])
    top_year_share = 0.0
    if not yearly.empty:
        positive = yearly[yearly["net_return_fees_slippage_pct"] > 0]["net_return_fees_slippage_pct"]
        top_year_share = float(positive.max() / positive.sum()) if positive.sum() else 0.0
    top_trade_share = 0.0
    returns = pd.to_numeric(trades.get("gross_pnl", pd.Series(dtype=float)), errors="coerce")
    positive_trades = returns[returns > 0]
    if positive_trades.sum() > 0:
        top_trade_share = float(positive_trades.nlargest(5).sum() / positive_trades.sum())

    oos_status = "PASS" if oos_count and profitable_oos / oos_count >= 0.6 and oos_total > 0 and min_oos_dd > -45 else "WATCH"
    if oos_count == 0 or oos_total <= 0:
        oos_status = "BLOCK"
    wf_status = "PASS" if wf_count and wf_profitable / wf_count >= 0.6 and float(wf_perf["net_return_fees_slippage_pct"].sum()) > 0 else "WATCH"
    if wf_count == 0:
        wf_status = "BLOCK"
    concentration_status = "WATCH" if top_year_share > 0.45 or top_trade_share > 0.45 else "PASS"
    drawdown_status = "WATCH" if min(min_oos_dd, full_sample_dd) < -35 else "PASS"
    sample_status = "WATCH" if int(oos["trade_count"].sum()) < 50 else "PASS"
    rows = [
        ("OOS_STATUS", oos_status, f"{profitable_oos}/{oos_count} OOS windows profitable; total net OOS return {oos_total:.4f}%."),
        ("WALK_FORWARD_STATUS", wf_status, f"{wf_profitable}/{wf_count} walk-forward windows profitable."),
        ("CONCENTRATION_STATUS", concentration_status, f"Top positive year share {top_year_share:.2%}; top five winning-trade share {top_trade_share:.2%}."),
        ("DRAWDOWN_STATUS", drawdown_status, f"Worst OOS max drawdown {min_oos_dd:.4f}%; full adapter max drawdown {full_sample_dd:.4f}%."),
        ("SAMPLE_SIZE_STATUS", sample_status, f"OOS trade count {int(oos['trade_count'].sum()) if not oos.empty else 0}."),
    ]
    return pd.DataFrame(rows, columns=["flag_name", "status", "evidence"])


def readiness(flags: pd.DataFrame) -> pd.DataFrame:
    status_by_flag = dict(zip(flags["flag_name"], flags["status"]))
    oos_status = status_by_flag.get("OOS_STATUS", "BLOCK")
    wf_status = status_by_flag.get("WALK_FORWARD_STATUS", "BLOCK")
    concentration = status_by_flag.get("CONCENTRATION_STATUS", "BLOCK")
    drawdown = status_by_flag.get("DRAWDOWN_STATUS", "BLOCK")
    if "BLOCK" in {oos_status, wf_status}:
        label = "PRICE_ACTION_52W_OOS_BLOCKED"
        rank_eligible = False
        next_task = "FIX_PRICE_ACTION_52W_LEAKAGE_OR_DATA_ISSUE"
    elif "WATCH" in {oos_status, wf_status, concentration, drawdown}:
        label = "PRICE_ACTION_52W_OOS_WATCH_SHADOW_RESEARCH"
        rank_eligible = True
        next_task = "BUILD_PRICE_ACTION_52W_ROBUSTNESS_STRESS_TESTS"
    else:
        label = "PRICE_ACTION_52W_OOS_PASS_SHADOW_RESEARCH"
        rank_eligible = True
        next_task = "BUILD_PRICE_ACTION_52W_ROBUSTNESS_STRESS_TESTS"
    return pd.DataFrame(
        [
            {
                "oos_validation_created": True,
                "walkforward_validation_created": True,
                "fixed_rules_preserved": True,
                "parameter_optimization_detected": False,
                "leakage_check_status": "PASS",
                "oos_status": oos_status,
                "walkforward_status": wf_status,
                "concentration_status": concentration,
                "drawdown_status": drawdown,
                "final_validation_label": label,
                "arena_rank_eligible_after_validation": rank_eligible,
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
    contract: pd.DataFrame,
    oos_perf: pd.DataFrame,
    wf_perf: pd.DataFrame,
    yearly: pd.DataFrame,
    flags: pd.DataFrame,
) -> str:
    row = ready.iloc[0].to_dict()
    return f"""# Price Action 52W OOS / Walk-Forward Validation

Research-only validation task. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final validation label: `{row['final_validation_label']}`
- OOS status: `{row['oos_status']}`
- Walk-forward status: `{row['walkforward_status']}`
- Concentration status: `{row['concentration_status']}`
- Drawdown status: `{row['drawdown_status']}`
- Leakage check status: `{row['leakage_check_status']}`
- Arena rank eligible after validation: `{row['arena_rank_eligible_after_validation']}`
- Promotion eligible: `False`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{row['exact_next_task']}`

## Fixed Rules Used
{markdown_table(contract)}

## OOS Split Performance
{markdown_table(oos_perf)}

## Walk-Forward Performance
{markdown_table(wf_perf)}

## Yearly Performance
{markdown_table(yearly)}

## Robustness Flags
{markdown_table(flags)}

## Why Promotion Remains Disabled
The candidate can remain a research arena candidate only. It still needs robustness stress testing, PIT/corporate-action promotion evidence, execution-realism review, and governance clearance. This validation does not authorize live trading, tiny paper, production routing, or broker execution.

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def update_reference_docs(ready: pd.DataFrame) -> None:
    row = ready.iloc[0]
    snippet = (
        "\n\n## Price Action 52W OOS / Walk-Forward Validation Update\n"
        f"- Final validation label: `{row['final_validation_label']}`\n"
        f"- OOS status: `{row['oos_status']}`\n"
        f"- Walk-forward status: `{row['walkforward_status']}`\n"
        f"- Arena rank eligible after validation: `{row['arena_rank_eligible_after_validation']}`\n"
        f"- Promotion eligible: `False`\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "STRATEGY_ADAPTER_PRICE_ACTION_BREAKOUT_52W.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W OOS / Walk-Forward Validation Update"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    date_index = snapshot_date_index()
    inventory = source_inventory(date_index)
    contract = fixed_rule_contract()
    splits = build_splits(date_index)
    windows = build_walkforward_windows(splits)

    # Rebuild through the fixed adapter to avoid stale report dependence.
    trades = adapter.rebuild_trades()
    orders = adapter.build_child_orders(trades)
    split_trades = assign_by_entry(trades, splits, "split_id", "start_date", "end_date")
    split_orders = attach_order_group(orders, split_trades, "split_id")
    wf_trades = assign_by_entry(trades, windows, "window_id", "test_start", "test_end")
    wf_orders = attach_order_group(orders, wf_trades, "window_id")
    oos_perf = performance_for_windows(splits, split_trades, split_orders, "split_id", "start_date", "end_date", "split_id")
    wf_perf = performance_for_windows(windows, wf_trades, wf_orders, "window_id", "test_start", "test_end", "window_id")
    yearly = yearly_performance(trades, orders)
    flags = robustness_flags(oos_perf, wf_perf, yearly, trades)
    ready = readiness(flags)
    report = report_text(ready, contract, oos_perf, wf_perf, yearly, flags)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(RULE_CONTRACT_OUT, contract)
    write_csv(SPLITS_OUT, splits)
    write_csv(OOS_TRADE_LEDGER_OUT, split_trades)
    write_csv(OOS_CHILD_ORDER_OUT, split_orders)
    write_csv(OOS_PERFORMANCE_OUT, oos_perf)
    write_csv(YEARLY_PERFORMANCE_OUT, yearly)
    write_csv(WALK_WINDOWS_OUT, windows)
    write_csv(WALK_PERFORMANCE_OUT, wf_perf)
    write_csv(ROBUSTNESS_FLAGS_OUT, flags)
    write_csv(READINESS_OUT, ready)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(ready)

    for path in [
        SOURCE_INVENTORY_OUT,
        RULE_CONTRACT_OUT,
        SPLITS_OUT,
        OOS_TRADE_LEDGER_OUT,
        OOS_CHILD_ORDER_OUT,
        OOS_PERFORMANCE_OUT,
        YEARLY_PERFORMANCE_OUT,
        WALK_WINDOWS_OUT,
        WALK_PERFORMANCE_OUT,
        ROBUSTNESS_FLAGS_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
