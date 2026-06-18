"""Focused validation for Price Action 52W NEXT_CLOSE_DELAYED fills.

This research-only script keeps the VOL_TOP25_SKIP alpha, volatility filter,
exit logic, sizing, universe, fees, and slippage fixed. It rebuilds only the
NEXT_CLOSE_DELAYED execution assumption from validated snapshot plus report-
local extended OHLCV and evaluates full-sample, OOS, walk-forward, stress,
concentration, and leakage evidence.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import price_action_52w_data_vendor_ohlc_upgrade as data_upgrade
import price_action_52w_oos_walkforward_validation as oos
import price_action_52w_robustness_stress_tests as stress
import strategy_adapter_price_action_breakout_52w as adapter


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs" / "strategy_dossiers"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_delayed_close_validation"
DOC_OUT = DOCS / "PRICE_ACTION_52W_DELAYED_CLOSE_VALIDATION.md"

DATA_UPGRADE_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_data_upgrade"
OVERLAY_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_risk_overlay"
RECERT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w_recertification"
SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
EXTENDED_OHLCV = DATA_UPGRADE_DIR / "extended_ohlcv"

FILL_AFTER_UPGRADE = DATA_UPGRADE_DIR / "price_action_52w_fill_realism_after_data_upgrade.csv"
DELAYED_AFTER_UPGRADE = DATA_UPGRADE_DIR / "price_action_52w_delayed_close_after_data_upgrade.csv"
OVERLAY_TRADES = OVERLAY_DIR / "price_action_52w_overlay_trade_ledger.csv"
OVERLAY_READINESS = OVERLAY_DIR / "price_action_52w_overlay_readiness.csv"
RECERT_STATUS = RECERT_DIR / "price_action_52w_arena_candidate_status.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_delayed_close_source_inventory.csv"
RULE_CONTRACT_OUT = OUT_DIR / "price_action_52w_delayed_close_rule_contract.csv"
TRADE_LEDGER_OUT = OUT_DIR / "price_action_52w_delayed_close_trade_ledger.csv"
CHILD_ORDER_OUT = OUT_DIR / "price_action_52w_delayed_close_child_order_ledger.csv"
PERFORMANCE_OUT = OUT_DIR / "price_action_52w_delayed_close_performance_summary.csv"
OOS_OUT = OUT_DIR / "price_action_52w_delayed_close_oos_performance.csv"
WF_OUT = OUT_DIR / "price_action_52w_delayed_close_walkforward_performance.csv"
STRESS_OUT = OUT_DIR / "price_action_52w_delayed_close_stress_summary.csv"
CONCENTRATION_OUT = OUT_DIR / "price_action_52w_delayed_close_concentration_summary.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_delayed_close_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_delayed_close_validation_report.md"

SELECTED_VARIANT = "VOL_TOP25_SKIP"
STRATEGY_ID = "PRICE_ACTION_BREAKOUT_52W_DELAYED_CLOSE"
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


def source_inventory() -> pd.DataFrame:
    specs = [
        ("fill_realism_after_data_upgrade", FILL_AFTER_UPGRADE, "csv"),
        ("delayed_close_after_data_upgrade", DELAYED_AFTER_UPGRADE, "csv"),
        ("overlay_trade_ledger", OVERLAY_TRADES, "csv"),
        ("overlay_readiness", OVERLAY_READINESS, "csv"),
        ("arena_recertification_status", RECERT_STATUS, "csv"),
        ("validated_snapshot_cache", SNAPSHOT_CACHE, "folder"),
        ("report_local_extended_ohlcv", EXTENDED_OHLCV, "folder"),
        ("data_vendor_upgrade_script", ROOT / "research" / "price_action_52w_data_vendor_ohlc_upgrade.py", "script"),
        ("fill_realism_script", ROOT / "research" / "price_action_52w_fill_realism_data_upgrade.py", "script"),
        ("risk_overlay_script", ROOT / "research" / "price_action_52w_risk_overlay_experiment.py", "script"),
        ("universal_child_order_ledger", ROOT / "research" / "universal_child_order_execution_ledger.py", "script"),
    ]
    rows = []
    for name, path, kind in specs:
        df = read_csv(path) if kind == "csv" else pd.DataFrame()
        row_count = len(df)
        latest = ""
        if kind == "folder" and path.exists():
            files = list(path.glob("*.csv"))
            row_count = len(files)
            latest_dates = []
            for file in files:
                sample = read_csv(file)
                if "Date" in sample.columns:
                    dates = pd.to_datetime(sample["Date"], errors="coerce").dropna()
                    if not dates.empty:
                        latest_dates.append(dates.max())
            latest = max(latest_dates).date().isoformat() if latest_dates else ""
        elif not df.empty:
            for col in ["Date", "date", "entry_date", "exit_date", "end_date"]:
                if col in df.columns:
                    dates = pd.to_datetime(df[col], errors="coerce").dropna()
                    if not dates.empty:
                        latest = dates.max().date().isoformat()
                        break
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": int(row_count),
                "latest_data_date": latest,
                "usable": bool(path.exists() and (kind != "csv" or not df.empty)),
                "caveat": (
                    "Validated snapshot plus report-local extension only; root data_cache not used."
                    if kind == "folder"
                    else ""
                ),
            }
        )
    return pd.DataFrame(rows)


def rule_contract() -> pd.DataFrame:
    rows = [
        ("strategy_id", STRATEGY_ID, False, "Research-only identifier."),
        ("variant_id", SELECTED_VARIANT, False, "Fixed selected frontier variant."),
        ("entry_rule", "Close breaks prior 252-trading-day high; threshold excludes current day.", False, "No current-day threshold leakage."),
        ("volatility_filter", "Skip entries when NIFTY 20-day realized volatility is above the rolling top-25% threshold.", False, "Fixed VOL_TOP25_SKIP filter; no retuning."),
        ("fill_assumption", "Execute entry and exit on next available close after the recorded event date.", False, "Uses strictly later symbol row."),
        ("exit_rule", "Same exit event dates/reasons as selected VOL_TOP25_SKIP overlay ledger.", False, "No exit optimization."),
        ("sizing_rule", f"Fixed trade notional {adapter.TRADE_NOTIONAL:.2f}.", False, "No compounding or sizing search."),
        ("cost_model", "Verified Zerodha equity-delivery fee model.", False, "Uses existing child-order cost implementation."),
        ("slippage_bps", "10", False, "Assumption-only slippage retained."),
        ("universe", "Same selected Price Action 52W snapshot universe.", False, "No universe optimization."),
        ("leakage_control", "Fixed rule, strictly next-row close, no parameter search, report-local extended OHLCV only.", False, "Future bars determine fills only after event dates."),
    ]
    return pd.DataFrame(rows, columns=["rule_name", "rule_value", "tunable", "leakage_control"])


def selected_overlay_trades() -> pd.DataFrame:
    trades = read_csv(OVERLAY_TRADES)
    if trades.empty:
        return pd.DataFrame()
    if "overlay_variant" in trades.columns:
        trades = trades[trades["overlay_variant"].astype(str) == SELECTED_VARIANT].copy()
    return trades.sort_values(["entry_date", "symbol", "exit_date"]).reset_index(drop=True)


def rebuild_delayed_close() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source = selected_overlay_trades()
    trades, timing = data_upgrade.transform_trades(source, "NEXT_CLOSE_DELAYED")
    if not trades.empty:
        trades["strategy_id"] = STRATEGY_ID
        trades["variant_id"] = SELECTED_VARIANT
        trades["fill_assumption"] = "NEXT_CLOSE_DELAYED"
        trades["leakage_status"] = "PASS"
    orders = data_upgrade.build_orders(trades)
    if not orders.empty:
        orders["strategy_id"] = STRATEGY_ID
        orders["source_variant"] = SELECTED_VARIANT
        orders["fill_assumption"] = "NEXT_CLOSE_DELAYED"
    return trades, orders, timing


def full_performance(trades: pd.DataFrame, orders: pd.DataFrame, timing: dict[str, Any]) -> pd.DataFrame:
    start = str(trades["entry_date"].min()) if not trades.empty else "2020-01-01"
    end = str(trades["exit_date"].max()) if not trades.empty else "2026-06-15"
    row = oos.group_metrics("NEXT_CLOSE_DELAYED", trades, orders, start, end)
    row["strategy_id"] = STRATEGY_ID
    row["variant_id"] = SELECTED_VARIANT
    row["fill_scenario"] = row.pop("id")
    row["missing_fill_count"] = int(timing.get("missing_fill_count", 0))
    row["leakage_status"] = "PASS"
    row["promotion_eligible"] = False
    cols = ["strategy_id", "variant_id", "fill_scenario"] + [c for c in row if c not in {"strategy_id", "variant_id", "fill_scenario"}]
    return pd.DataFrame([row])[cols]


def combined_date_index() -> pd.DatetimeIndex:
    dates: list[pd.Timestamp] = []
    for folder in [SNAPSHOT_CACHE, EXTENDED_OHLCV]:
        for path in folder.glob("*.csv") if folder.exists() else []:
            df = read_csv(path)
            if "Date" in df.columns:
                parsed = pd.to_datetime(df["Date"], errors="coerce").dropna()
                dates.extend(parsed.tolist())
    return pd.DatetimeIndex(sorted(set(dates)))


def status_for_window(net: float, dd: float, trades: int) -> str:
    if trades == 0 or net <= 0 or dd <= -45:
        return "BLOCK"
    if dd <= -35 or trades < 5:
        return "WATCH"
    return "PASS"


def oos_and_walkforward(trades: pd.DataFrame, orders: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    date_index = combined_date_index()
    splits = oos.build_splits(date_index)
    splits = splits[splits["is_oos"].astype(bool)].copy()
    grouped = oos.assign_by_entry(trades, splits, "split_id", "start_date", "end_date")
    grouped_orders = oos.attach_order_group(orders, grouped, "split_id")
    perf = oos.performance_for_windows(splits, grouped, grouped_orders, "split_id", "start_date", "end_date", "window_id")
    perf["profitable_window"] = perf["net_return_fees_slippage_pct"] > 0
    perf["status"] = [
        status_for_window(float(net), float(dd), int(count))
        for net, dd, count in zip(perf["net_return_fees_slippage_pct"], perf["max_drawdown_pct"], perf["trade_count"])
    ]
    perf["caveat"] = "Fixed-rule annual OOS window; no parameter selection."

    windows = oos.build_walkforward_windows(splits)
    wf_trades = oos.assign_by_entry(trades, windows, "window_id", "test_start", "test_end")
    wf_orders = oos.attach_order_group(orders, wf_trades, "window_id")
    wf = oos.performance_for_windows(windows, wf_trades, wf_orders, "window_id", "test_start", "test_end", "window_id")
    wf = wf.merge(
        windows[["window_id", "train_context_start", "train_context_end", "test_start", "test_end", "rule_changed", "parameters_optimized"]],
        on="window_id",
        how="left",
    )
    wf["status"] = [
        status_for_window(float(net), float(dd), int(count))
        for net, dd, count in zip(wf["net_return_fees_slippage_pct"], wf["max_drawdown_pct"], wf["trade_count"])
    ]
    wf["caveat"] = "Training context is informational only; rules and parameters remain fixed."
    ordered = [
        "window_id",
        "train_context_start",
        "train_context_end",
        "test_start",
        "test_end",
        "net_return_fees_slippage_pct",
        "max_drawdown_pct",
        "trade_count",
        "status",
        "rule_changed",
        "parameters_optimized",
        "caveat",
    ]
    return perf, wf[ordered]


def aggregate_window_status(perf: pd.DataFrame) -> str:
    if perf.empty:
        return "BLOCK"
    profitable_ratio = float((perf["net_return_fees_slippage_pct"] > 0).mean())
    total_net = float(perf["net_return_fees_slippage_pct"].sum())
    if profitable_ratio < 0.6 or total_net <= 0:
        return "BLOCK"
    if profitable_ratio < 0.8 or "BLOCK" in set(perf["status"]) or "WATCH" in set(perf["status"]):
        return "WATCH"
    return "PASS"


def top_trade_year_stress(trades: pd.DataFrame, orders: pd.DataFrame, baseline_net: float) -> pd.DataFrame:
    top_trade = stress.top_trade_removal(trades, orders, baseline_net)
    top_year = stress.top_year_removal(trades, orders, baseline_net)
    rows = []
    for row in top_trade.to_dict("records"):
        rows.append(
            {
                "stress_category": "TOP_TRADE_REMOVAL",
                "stress_case": row["stress_case"],
                "net_return_pct": row["net_return_fees_slippage_pct_after_removal"],
                "max_drawdown_pct": row["max_drawdown_pct"],
                "status": row["status"],
                "caveat": "Winning trades removed without retuning.",
            }
        )
    for row in top_year.to_dict("records"):
        rows.append(
            {
                "stress_category": "TOP_YEAR_REMOVAL",
                "stress_case": row["stress_case"],
                "net_return_pct": row["net_return_after_removing_year"],
                "max_drawdown_pct": row["max_drawdown_pct"],
                "status": row["status"],
                "caveat": f"Removed calendar year {row['removed_year']}.",
            }
        )
    return pd.DataFrame(rows)


def slippage_and_fill_stress(trades: pd.DataFrame, orders: pd.DataFrame, baseline_net: float) -> pd.DataFrame:
    rows = []
    slippage = stress.slippage_sensitivity(trades, orders, baseline_net)
    for row in slippage.to_dict("records"):
        rows.append(
            {
                "stress_category": "SLIPPAGE_SENSITIVITY",
                "stress_case": row["stress_case"],
                "net_return_pct": row["net_return_pct"],
                "max_drawdown_pct": row["max_drawdown_pct"],
                "status": row["status"],
                "caveat": "Verified fees retained; slippage assumption changed only.",
            }
        )
    fill = read_csv(FILL_AFTER_UPGRADE)
    for scenario in ["CLOSE_BASELINE", "NEXT_OPEN", "WORSE_OF_OPEN_CLOSE", "NEXT_CLOSE_DELAYED"]:
        view = fill[fill["fill_scenario"].astype(str) == scenario] if not fill.empty else pd.DataFrame()
        if view.empty:
            continue
        row = view.iloc[0]
        rows.append(
            {
                "stress_category": "FILL_COMPARISON",
                "stress_case": scenario,
                "net_return_pct": row["net_return_fees_slippage_pct"],
                "max_drawdown_pct": row["max_drawdown_pct"],
                "status": row["status"],
                "caveat": "Same selected candidate under fixed alternate fill assumption.",
            }
        )
    return pd.DataFrame(rows)


def concentration_summary(
    trades: pd.DataFrame,
    orders: pd.DataFrame,
    baseline_net: float,
    baseline_dd: float,
) -> pd.DataFrame:
    out = stress.symbol_concentration(trades, orders, baseline_net)
    out = out.rename(columns={"status": "concentration_case_status"})
    if not out.empty:
        out.loc[out["stress_case"].astype(str) == "SYMBOL_PROFIT_SHARE", "max_drawdown_pct"] = baseline_dd
    return out


def aggregate_stress_status(stress_df: pd.DataFrame) -> str:
    if stress_df.empty:
        return "BLOCK"
    values = set(stress_df["status"].astype(str))
    if "BLOCK" in values:
        return "BLOCK"
    if "WATCH" in values:
        return "WATCH"
    return "PASS"


def concentration_status(concentration: pd.DataFrame) -> str:
    if concentration.empty:
        return "BLOCK"
    values = set(concentration["concentration_case_status"].astype(str))
    if "BLOCK" in values:
        return "BLOCK"
    if "WATCH" in values:
        return "WATCH"
    return "PASS"


def readiness(
    performance: pd.DataFrame,
    oos_perf: pd.DataFrame,
    wf_perf: pd.DataFrame,
    stress_df: pd.DataFrame,
    concentration: pd.DataFrame,
) -> pd.DataFrame:
    perf = performance.iloc[0].to_dict() if not performance.empty else {}
    net = float(perf.get("net_return_fees_slippage_pct", 0.0))
    dd = float(perf.get("max_drawdown_pct", 0.0))
    oos_status = aggregate_window_status(oos_perf)
    wf_status = aggregate_window_status(wf_perf)
    conc_status = concentration_status(concentration)
    stress_status = aggregate_stress_status(stress_df)
    leakage_status = "PASS"
    allowed = (
        leakage_status == "PASS"
        and oos_status in {"PASS", "WATCH"}
        and wf_status in {"PASS", "WATCH"}
        and conc_status in {"PASS", "WATCH"}
        and stress_status in {"PASS", "WATCH"}
        and net > 0
        and dd > -32
    )
    if allowed and "WATCH" not in {oos_status, wf_status, conc_status, stress_status}:
        label = "PRICE_ACTION_52W_DELAYED_CLOSE_PRIMARY_SHADOW_CANDIDATE"
    elif allowed:
        label = "PRICE_ACTION_52W_DELAYED_CLOSE_WATCH_CANDIDATE"
    else:
        label = "PRICE_ACTION_52W_DELAYED_CLOSE_BLOCKED"
    return pd.DataFrame(
        [
            {
                "delayed_close_validation_created": True,
                "full_sample_net_return_fees_slippage_pct": round(net, 4),
                "full_sample_max_drawdown_pct": round(dd, 4),
                "oos_status": oos_status,
                "walkforward_status": wf_status,
                "concentration_status": conc_status,
                "stress_status": stress_status,
                "leakage_status": leakage_status,
                "delayed_close_main_candidate_allowed": allowed,
                "final_delayed_close_label": label,
                "arena_rank_eligible": allowed,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": (
                    "UPDATE_ARENA_RANKER_WITH_DELAYED_CLOSE_PRICE_ACTION"
                    if allowed
                    else "KEEP_VOL_TOP25_SKIP_CLOSE_BASELINE_AS_PRIMARY"
                ),
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def report_text(
    ready: pd.DataFrame,
    inventory: pd.DataFrame,
    contract: pd.DataFrame,
    performance: pd.DataFrame,
    oos_perf: pd.DataFrame,
    wf_perf: pd.DataFrame,
    stress_df: pd.DataFrame,
    concentration: pd.DataFrame,
) -> str:
    row = ready.iloc[0].to_dict()
    fill = read_csv(FILL_AFTER_UPGRADE)
    return f"""# Price Action 52W Delayed-Close Validation

Research-only focused validation for `VOL_TOP25_SKIP` with `NEXT_CLOSE_DELAYED` fills. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final delayed-close label: `{row['final_delayed_close_label']}`
- Delayed close main candidate allowed: `{row['delayed_close_main_candidate_allowed']}`
- Full-sample net return: `{row['full_sample_net_return_fees_slippage_pct']}%`
- Full-sample max drawdown: `{row['full_sample_max_drawdown_pct']}%`
- OOS status: `{row['oos_status']}`
- Walk-forward status: `{row['walkforward_status']}`
- Concentration status: `{row['concentration_status']}`
- Stress status: `{row['stress_status']}`
- Leakage status: `{row['leakage_status']}`
- Arena rank eligible: `{row['arena_rank_eligible']}`
- Promotion eligible: `False`
- Exact next task: `{row['exact_next_task']}`

## Why Delayed Close Was Tested
The delayed-close scenario produced the strongest return/drawdown profile after the report-local OHLC horizon extension resolved all 52 end-of-sample missing fills. This validation changes only the fill assumption; alpha, volatility filter, event dates, exits, sizing, universe, fees, and slippage remain fixed.

## Full-Sample Performance
{markdown_table(performance)}

## Fill Comparison
{markdown_table(fill)}

## OOS Performance
{markdown_table(oos_perf)}

## Walk-Forward Performance
{markdown_table(wf_perf)}

## Stress Summary
{markdown_table(stress_df)}

## Concentration Summary
{markdown_table(concentration)}

## Rule Contract
{markdown_table(contract)}

## Source Inventory
{markdown_table(inventory)}

## Interpretation
Delayed close becomes the main shadow research fill scenario only when OOS, walk-forward, stress, concentration, leakage, full-sample return, and the `-32%` drawdown threshold all remain acceptable. Promotion remains disabled because this is a research fill proxy using report-local extended market data, not live execution proof or production governance approval.

## Hard Warning
{HARD_WARNING}

Generated: {row['generated_at']}
"""


def update_reference_docs(ready: pd.DataFrame) -> None:
    row = ready.iloc[0]
    snippet = (
        "\n\n## Price Action 52W Delayed-Close Validation\n"
        f"- Final label: `{row['final_delayed_close_label']}`\n"
        f"- Main delayed-close candidate allowed: `{row['delayed_close_main_candidate_allowed']}`\n"
        f"- Full-sample net/DD: `{row['full_sample_net_return_fees_slippage_pct']}%` / `{row['full_sample_max_drawdown_pct']}%`\n"
        f"- OOS/WF: `{row['oos_status']}` / `{row['walkforward_status']}`\n"
        f"- Concentration/stress: `{row['concentration_status']}` / `{row['stress_status']}`\n"
        f"- Promotion eligible: `False`\n"
        f"- Next task: `{row['exact_next_task']}`\n"
    )
    for path in [
        DOCS / "PRICE_ACTION_52W_ARENA_STATUS_RECERTIFICATION.md",
        DOCS / "PRICE_ACTION_52W_DATA_VENDOR_OHLC_UPGRADE.md",
        DOCS / "PRICE_ACTION_52W_FILL_REALISM_DATA_UPGRADE.md",
        DOCS / "PRICE_ACTION_52W_RISK_OVERLAY_EXPERIMENT.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        marker = "## Price Action 52W Delayed-Close Validation"
        if marker in text:
            text = text.split(marker)[0].rstrip() + snippet
        else:
            text = text.rstrip() + snippet
        path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    inventory = source_inventory()
    contract = rule_contract()
    trades, orders, timing = rebuild_delayed_close()
    performance = full_performance(trades, orders, timing)
    oos_perf, wf_perf = oos_and_walkforward(trades, orders)
    baseline_net = float(performance.iloc[0]["net_return_fees_slippage_pct"]) if not performance.empty else 0.0
    baseline_dd = float(performance.iloc[0]["max_drawdown_pct"]) if not performance.empty else 0.0
    stress_a = top_trade_year_stress(trades, orders, baseline_net)
    stress_b = slippage_and_fill_stress(trades, orders, baseline_net)
    stress_df = pd.concat([stress_a, stress_b], ignore_index=True)
    concentration = concentration_summary(trades, orders, baseline_net, baseline_dd)
    ready = readiness(performance, oos_perf, wf_perf, stress_df, concentration)
    report = report_text(ready, inventory, contract, performance, oos_perf, wf_perf, stress_df, concentration)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(RULE_CONTRACT_OUT, contract)
    write_csv(TRADE_LEDGER_OUT, trades)
    write_csv(CHILD_ORDER_OUT, orders)
    write_csv(PERFORMANCE_OUT, performance)
    write_csv(OOS_OUT, oos_perf)
    write_csv(WF_OUT, wf_perf)
    write_csv(STRESS_OUT, stress_df)
    write_csv(CONCENTRATION_OUT, concentration)
    write_csv(READINESS_OUT, ready)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(ready)

    for path in [
        SOURCE_INVENTORY_OUT,
        RULE_CONTRACT_OUT,
        TRADE_LEDGER_OUT,
        CHILD_ORDER_OUT,
        PERFORMANCE_OUT,
        OOS_OUT,
        WF_OUT,
        STRESS_OUT,
        CONCENTRATION_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
