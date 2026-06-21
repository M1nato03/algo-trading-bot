"""Read-only prospective OOS monitor for frozen PA52 primary and Router C.

Only observations on or after 2026-06-22 count as decision evidence. Historical
data is context only. This script does not tune, replace, promote, or execute any
strategy and writes only research reports plus its dossier.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
OUT = ARENA / "price_action_breakout_52w_prospective_oos_monitor"
DOSSIER = ROOT / "docs" / "strategy_dossiers" / "PRICE_ACTION_52W_PROSPECTIVE_OOS_MONITOR.md"

PRIMARY_ID = "PRICE_ACTION_BREAKOUT_52W"
PRIMARY_FULL_ID = (
    "PRICE_ACTION_BREAKOUT_52W / VOL_TOP25_SKIP / NEXT_CLOSE_DELAYED / "
    "D_NIFTY_HALF_BELOW200"
)
ROUTER_C_ID = "PRICE_ACTION_BREAKOUT_52W_ROUTER_C_RISK_ON_OFF"
FREEZE_TIMESTAMP = pd.Timestamp("2026-06-19T17:05:10")
FREEZE_DATE = FREEZE_TIMESTAMP.date().isoformat()
FIRST_ELIGIBLE_DATE = "2026-06-22"
CAPITAL = 1_000_000.0
WAITING_LABEL = "PRICE_ACTION_52W_PROSPECTIVE_OOS_MONITOR_WAITING_FOR_SAMPLE"
PRELIMINARY_LABEL = "PRICE_ACTION_52W_PROSPECTIVE_OOS_MONITOR_PRELIMINARY_WATCH"
READY_LABEL = "PRICE_ACTION_52W_PROSPECTIVE_OOS_MONITOR_RECERTIFICATION_READY"
HARD_WARNING = (
    "This monitor is research-only and does not authorize live trading, broker "
    "execution, tiny paper, production routing, parameter tuning, or variant replacement."
)

INPUTS = {
    "oos_deep_dive_readiness": ARENA
    / "price_action_breakout_52w_oos_deep_dive"
    / "pa52_oos_deep_dive_readiness.csv",
    "oos_deep_dive_windows": ARENA
    / "price_action_breakout_52w_oos_deep_dive"
    / "pa52_oos_window_breakdown.csv",
    "router_true_oos_contract": ARENA
    / "price_action_breakout_52w_router_c_true_oos"
    / "pa52_router_c_true_oos_contract.csv",
    "router_true_oos_performance": ARENA
    / "price_action_breakout_52w_router_c_true_oos"
    / "pa52_router_c_true_oos_performance.csv",
    "router_true_oos_summary": ARENA
    / "price_action_breakout_52w_router_c_true_oos"
    / "pa52_router_c_true_oos_recertification_summary.csv",
    "post_sizing_status": ARENA
    / "price_action_breakout_52w_post_sizing_recertification"
    / "price_action_52w_post_sizing_candidate_status.csv",
    "post_router_status": ARENA
    / "price_action_breakout_52w_post_variant_router_recertification"
    / "price_action_52w_post_variant_router_candidate_status.csv",
    "router_contract": ARENA
    / "price_action_breakout_52w_variant_router"
    / "pa52_variant_router_contract.csv",
    "common_capital_contract": ARENA
    / "price_action_breakout_52w_variant_router"
    / "pa52_variant_common_capital_contract.csv",
    "arena_rankings": ARENA / "strategy_arena_baseline_rankings.csv",
    "primary_trade_ledger": ARENA
    / "price_action_breakout_52w_position_sizing"
    / "price_action_52w_position_sizing_trade_ledger.csv",
    "primary_child_orders": ARENA
    / "price_action_breakout_52w_position_sizing"
    / "price_action_52w_position_sizing_child_order_ledger.csv",
    "snapshot_nifty": ROOT
    / "reports"
    / "research_snapshots"
    / "v0_8_market_data_refresh"
    / "data_cache"
    / "NIFTY.csv",
    "snapshot_cache": ROOT
    / "reports"
    / "research_snapshots"
    / "v0_8_market_data_refresh"
    / "data_cache",
    "extended_ohlcv": ARENA
    / "price_action_breakout_52w_data_upgrade"
    / "extended_ohlcv",
}

OUTPUTS = {
    "source_inventory": OUT / "pa52_prospective_oos_source_inventory.csv",
    "contract": OUT / "pa52_prospective_oos_monitor_contract.csv",
    "sample_status": OUT / "pa52_prospective_oos_sample_status.csv",
    "primary_tracking": OUT / "pa52_prospective_oos_primary_candidate_tracking.csv",
    "router_tracking": OUT / "pa52_prospective_oos_router_c_tracking.csv",
    "thresholds": OUT / "pa52_prospective_oos_decision_thresholds.csv",
    "readiness": OUT / "pa52_prospective_oos_monitor_readiness.csv",
    "report": OUT / "pa52_prospective_oos_monitor_report.md",
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")


def selected(frame: pd.DataFrame, column: str, value: str) -> dict[str, Any]:
    if frame.empty or column not in frame.columns:
        return {}
    rows = frame[frame[column].astype(str).eq(value)]
    return rows.iloc[0].to_dict() if not rows.empty else {}


def as_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def number(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        return default if pd.isna(result) else result
    except (TypeError, ValueError):
        return default


def latest_file_date(path: Path) -> str:
    frame = read_csv(path)
    if frame.empty:
        return ""
    date_columns = [
        column
        for column in ["Date", "date", "entry_date", "exit_date", "start_date", "end_date"]
        if column in frame.columns
    ]
    if not date_columns:
        return ""
    values = [
        pd.to_datetime(frame[column], errors="coerce").max()
        for column in date_columns
    ]
    valid = [value for value in values if pd.notna(value)]
    latest = max(valid) if valid else pd.NaT
    return latest.date().isoformat() if pd.notna(latest) else ""


def latest_folder_date(path: Path) -> str:
    latest = pd.NaT
    if not path.exists():
        return ""
    for csv_path in path.glob("*.csv"):
        value = latest_file_date(csv_path)
        if value:
            timestamp = pd.Timestamp(value)
            if pd.isna(latest) or timestamp > latest:
                latest = timestamp
    return latest.date().isoformat() if pd.notna(latest) else ""


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    roles = {
        "oos_deep_dive_readiness": "Prior OOS explanation and next-task handoff.",
        "oos_deep_dive_windows": "Historical context only; never prospective evidence.",
        "router_true_oos_contract": "Authoritative freeze timestamp and first eligible date.",
        "router_true_oos_performance": "Existing true-OOS candidate tracking surface.",
        "router_true_oos_summary": "Previous sample insufficiency state.",
        "post_sizing_status": "Frozen primary identity and permissions.",
        "post_router_status": "Primary retained and Router C WATCH identity.",
        "router_contract": "Frozen Router C variants and routing rule.",
        "common_capital_contract": "INR 10L common-capital/no-leverage contract.",
        "arena_rankings": "Current Arena #1 identity.",
        "primary_trade_ledger": "Frozen-primary completed-trade source if refreshed post-freeze.",
        "primary_child_orders": "Existing common cost/slippage proof if refreshed.",
        "snapshot_nifty": "Observed trading sessions and causal regime-event context.",
        "snapshot_cache": "Validated research-only OHLCV horizon.",
        "extended_ohlcv": "Research-only extended PA52 OHLCV horizon.",
    }
    for name, path in INPUTS.items():
        is_folder = path.is_dir()
        frame = frames.get(name, pd.DataFrame())
        exists = path.exists() and (is_folder or path.stat().st_size > 0)
        usable = exists and (is_folder or not frame.empty)
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": exists,
                "usable": usable,
                "row_count": (
                    len(list(path.glob("*.csv"))) if is_folder else len(frame)
                ),
                "latest_observation_date": (
                    latest_folder_date(path)
                    if is_folder
                    else latest_file_date(path)
                ),
                "prospective_decision_evidence": name
                in {
                    "router_true_oos_performance",
                    "primary_trade_ledger",
                    "primary_child_orders",
                    "snapshot_nifty",
                    "snapshot_cache",
                    "extended_ohlcv",
                },
                "role": roles[name],
                "caveat": (
                    "Historical pre-freeze rows are context only."
                    if name in {"oos_deep_dive_windows", "primary_trade_ledger"}
                    else ""
                ),
            }
        )
    return pd.DataFrame(rows)


def validate_frozen_contract(frames: dict[str, pd.DataFrame], inventory: pd.DataFrame) -> None:
    if not inventory["usable"].all():
        missing = inventory[~inventory["usable"]]["source_name"].tolist()
        raise RuntimeError(f"Required prospective-monitor sources missing: {missing}")

    primary = selected(frames["post_sizing_status"], "strategy_id", PRIMARY_ID)
    router = selected(frames["post_router_status"], "candidate_id", ROUTER_C_ID)
    rank = selected(frames["arena_rankings"], "strategy_id", PRIMARY_ID)
    route_contract = selected(frames["router_contract"], "router_id", "ROUTER_C_RISK_ON_OFF")
    common = selected(
        frames["common_capital_contract"], "comparison_type", "BASE_COMPARISON"
    )
    frozen_contract = frames["router_true_oos_contract"].set_index("contract_item")[
        "frozen_value"
    ].to_dict()
    deep_dive = frames["oos_deep_dive_readiness"].iloc[0].to_dict()
    checks = {
        "freeze_timestamp": frozen_contract.get("freeze_timestamp")
        == FREEZE_TIMESTAMP.isoformat(),
        "first_eligible_date": frozen_contract.get("first_eligible_true_oos_date")
        == FIRST_ELIGIBLE_DATE,
        "primary_identity": (
            primary.get("selected_variant") == "VOL_TOP25_SKIP"
            and primary.get("selected_fill_scenario") == "NEXT_CLOSE_DELAYED"
            and primary.get("selected_sizing_variant") == "D_NIFTY_HALF_BELOW200"
        ),
        "primary_oos_watch": primary.get("oos_status") == "WATCH",
        "router_watch": router.get("decision") == "WATCH_ALTERNATE",
        "arena_rank_one": str(rank.get("arena_rank", "")) in {"1", "1.0"},
        "router_rule": route_contract.get("fixed_rule")
        == "BULL_LOW_VOL -> risk-on; normal -> default; high-risk -> low-DD",
        "capital": number(common.get("capital")) == CAPITAL,
        "no_leverage": not as_bool(common.get("leverage_allowed", True)),
        "deep_dive_handoff": deep_dive.get("final_oos_deep_dive_label")
        == "PRICE_ACTION_52W_OOS_WATCH_EXPLAINED",
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"Prospective monitor froze closed: {failed}")


def observed_market_dates(nifty: pd.DataFrame) -> pd.DatetimeIndex:
    if nifty.empty or "Date" not in nifty.columns:
        return pd.DatetimeIndex([])
    dates = pd.to_datetime(nifty["Date"], errors="coerce").dropna().dt.normalize()
    dates = dates[dates >= pd.Timestamp(FIRST_ELIGIBLE_DATE)]
    return pd.DatetimeIndex(sorted(dates.unique()))


def latest_available_date(inventory: pd.DataFrame) -> str:
    values = pd.to_datetime(
        inventory.loc[
            inventory["source_name"].isin(
                ["snapshot_cache", "extended_ohlcv", "snapshot_nifty"]
            ),
            "latest_observation_date",
        ],
        errors="coerce",
    ).dropna()
    return values.max().date().isoformat() if not values.empty else ""


def primary_post_freeze_trades(
    ledger: pd.DataFrame, child_orders: pd.DataFrame
) -> pd.DataFrame:
    trades = ledger.copy()
    if trades.empty:
        return trades
    trades = trades[
        trades["sizing_variant"].astype(str).eq("D_NIFTY_HALF_BELOW200")
    ].copy()
    trades["entry_date"] = pd.to_datetime(trades["entry_date"], errors="coerce")
    trades["exit_date"] = pd.to_datetime(trades["exit_date"], errors="coerce")
    trades = trades[
        (trades["entry_date"] >= pd.Timestamp(FIRST_ELIGIBLE_DATE))
        & trades["exit_date"].notna()
    ].copy()
    costs = child_orders.copy()
    if not costs.empty and {"trade_id", "total_execution_cost"}.issubset(costs.columns):
        costs["total_execution_cost"] = pd.to_numeric(
            costs["total_execution_cost"], errors="coerce"
        ).fillna(0.0)
        trade_costs = costs.groupby("trade_id")["total_execution_cost"].sum()
        trades["execution_cost"] = trades["trade_id"].map(trade_costs).fillna(0.0)
    else:
        trades["execution_cost"] = 0.0
    trades["net_pnl_proxy"] = (
        pd.to_numeric(trades["gross_pnl"], errors="coerce").fillna(0.0)
        - trades["execution_cost"]
    )
    return trades


def trade_metrics(trades: pd.DataFrame) -> dict[str, Any]:
    if trades.empty:
        return {
            "trade_count": 0,
            "return_pct": None,
            "drawdown_pct": None,
            "win_rate_pct": None,
            "worst_trade_pct": None,
            "concentration_pct": None,
            "signal_scarcity": "NO_POST_FREEZE_COMPLETED_TRADES",
        }
    pnl = trades["net_pnl_proxy"].fillna(0.0)
    curve = CAPITAL + pnl.cumsum()
    peaks = curve.cummax()
    drawdown = (curve / peaks - 1.0) * 100.0
    positive = trades[trades["net_pnl_proxy"] > 0].groupby("symbol")[
        "net_pnl_proxy"
    ].sum()
    concentration = (
        float(positive.max() / positive.sum() * 100.0)
        if not positive.empty and positive.sum() > 0
        else None
    )
    return {
        "trade_count": len(trades),
        "return_pct": float(pnl.sum() / CAPITAL * 100.0),
        "drawdown_pct": float(drawdown.min()),
        "win_rate_pct": float((trades["gross_return_pct"] > 0).mean() * 100.0),
        "worst_trade_pct": float(trades["gross_return_pct"].min()),
        "concentration_pct": concentration,
        "signal_scarcity": (
            "SPARSE_POST_FREEZE_SAMPLE"
            if len(trades) < 20
            else "MINIMUM_TRADE_SAMPLE_REACHED"
        ),
    }


def router_metrics(frame: pd.DataFrame) -> dict[str, Any]:
    row = selected(frame, "candidate_id", ROUTER_C_ID)
    count = int(number(row.get("trade_count")))
    return {
        "trade_count": count,
        "return_pct": row.get("net_return_fees_slippage_pct")
        if count > 0 and pd.notna(row.get("net_return_fees_slippage_pct"))
        else None,
        "drawdown_pct": row.get("max_drawdown_pct")
        if count > 0 and pd.notna(row.get("max_drawdown_pct"))
        else None,
        "win_rate_pct": row.get("win_rate_pct")
        if count > 0 and pd.notna(row.get("win_rate_pct"))
        else None,
        "worst_trade_pct": row.get("worst_trade_pct")
        if count > 0 and pd.notna(row.get("worst_trade_pct"))
        else None,
        "concentration_pct": row.get("concentration_pct")
        if count > 0 and pd.notna(row.get("concentration_pct"))
        else None,
        "signal_scarcity": (
            "NO_POST_FREEZE_COMPLETED_TRADES"
            if count == 0
            else (
                "SPARSE_POST_FREEZE_SAMPLE"
                if count < 20
                else "MINIMUM_TRADE_SAMPLE_REACHED"
            )
        ),
        "evidence_status": row.get(
            "evidence_status", "NO_POST_FREEZE_MARKET_OBSERVATIONS"
        ),
    }


def regime_event_status(nifty: pd.DataFrame, eligible_trades: int) -> dict[str, Any]:
    data = nifty.copy()
    if data.empty or "Date" not in data.columns or "Close" not in data.columns:
        return {
            "regime_event": False,
            "regime_event_type": "NOT_MEASURABLE",
            "sma_state_switch_count": 0,
            "high_vol_day_count": 0,
        }
    data["Date"] = pd.to_datetime(data["Date"], errors="coerce")
    data["Close"] = pd.to_numeric(data["Close"], errors="coerce")
    data = data.dropna(subset=["Date", "Close"]).sort_values("Date")
    returns = data["Close"].pct_change()
    data["sma200"] = data["Close"].rolling(200).mean()
    data["state"] = (data["Close"] >= data["sma200"]).map(
        {True: "ABOVE", False: "BELOW"}
    )
    data["vol20"] = returns.rolling(20).std() * (252**0.5)
    data["vol_rank"] = data["vol20"].rank(pct=True) * 100.0
    post = data[data["Date"] >= pd.Timestamp(FIRST_ELIGIBLE_DATE)].copy()
    switches = int((post["state"] != post["state"].shift()).sum() - (1 if len(post) else 0))
    switches = max(switches, 0)
    high_vol_days = int((post["vol_rank"] >= 80.0).sum())
    meaningful = eligible_trades > 0 and (switches > 0 or high_vol_days >= 5)
    event_type = (
        "SMA200_STATE_SWITCH_WITH_TRADES"
        if meaningful and switches > 0
        else (
            "HIGH_VOL_EVENT_WITH_TRADES"
            if meaningful
            else "NO_MEANINGFUL_POST_FREEZE_REGIME_EVENT_WITH_TRADES"
        )
    )
    return {
        "regime_event": meaningful,
        "regime_event_type": event_type,
        "sma_state_switch_count": switches,
        "high_vol_day_count": high_vol_days,
    }


def contract_frame() -> pd.DataFrame:
    rows = [
        ("monitor_mode", "READ_ONLY_REPORT_ONLY", "No execution or state mutation."),
        ("freeze_timestamp", FREEZE_TIMESTAMP.isoformat(), "Immutable."),
        ("freeze_date", FREEZE_DATE, "Historical data through this date is context only."),
        ("first_eligible_oos_date", FIRST_ELIGIBLE_DATE, "Decision evidence begins here."),
        ("primary_candidate", PRIMARY_FULL_ID, "No rule or identity change."),
        ("router_c_candidate", ROUTER_C_ID, "WATCH alternate tracked separately."),
        ("common_capital", CAPITAL, "Same INR 10L pool as prior recertification."),
        ("leverage_allowed", False, "No leverage."),
        ("cost_slippage_policy", "INHERIT_PRIOR_SYMBOL_LEVEL_COST_AND_SLIPPAGE_MODEL", "No new assumptions."),
        ("parameter_tuning", False, "Forbidden."),
        ("variant_replacement", False, "Forbidden."),
        ("historical_reuse", "CONTEXT_ONLY", "Never counted toward thresholds."),
    ]
    return pd.DataFrame(
        rows, columns=["contract_item", "frozen_value", "validation_rule"]
    )


def threshold_frame(
    eligible_days: int,
    eligible_trades: int,
    monthly_windows: int,
    regime: dict[str, Any],
) -> pd.DataFrame:
    rows = [
        (
            "POST_FREEZE_TRADES",
            "eligible_trade_count >= 20",
            eligible_trades,
            eligible_trades >= 20,
        ),
        (
            "POST_FREEZE_TRADING_DAYS",
            "eligible_day_count >= 60",
            eligible_days,
            eligible_days >= 60,
        ),
        (
            "POST_FREEZE_MONTHLY_WINDOWS",
            "post_freeze_monthly_window_count >= 3",
            monthly_windows,
            monthly_windows >= 3,
        ),
        (
            "MEANINGFUL_REGIME_EVENT_WITH_TRADES",
            "one post-freeze regime event with completed trades",
            regime["regime_event_type"],
            regime["regime_event"],
        ),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "threshold_id",
            "threshold_rule",
            "observed_value",
            "threshold_met",
        ],
    )


def tracking_frame(
    candidate_id: str,
    role: str,
    latest: str,
    eligible_days: int,
    metrics: dict[str, Any],
    status: str,
) -> pd.DataFrame:
    count = int(metrics["trade_count"])
    return pd.DataFrame(
        [
            {
                "candidate_id": candidate_id,
                "candidate_role": role,
                "freeze_date": FREEZE_DATE,
                "first_eligible_oos_date": FIRST_ELIGIBLE_DATE,
                "latest_available_data_date": latest,
                "eligible_day_count": eligible_days,
                "eligible_trade_count": count,
                "post_freeze_return_pct": metrics["return_pct"],
                "post_freeze_max_drawdown_pct": metrics["drawdown_pct"],
                "win_rate_pct": metrics["win_rate_pct"],
                "worst_trade_pct": metrics["worst_trade_pct"],
                "positive_pnl_concentration_pct": metrics["concentration_pct"],
                "signal_scarcity_status": metrics["signal_scarcity"],
                "fill_sensitivity_status": (
                    "NOT_MEASURABLE_ZERO_TRADES"
                    if count == 0
                    else "MONITOR_AGAINST_FROZEN_FILL_CONTRACT"
                ),
                "sizing_sensitivity_status": (
                    "NOT_MEASURABLE_ZERO_TRADES"
                    if count == 0
                    else "MONITOR_AGAINST_FROZEN_SIZING_CONTRACT"
                ),
                "candidate_status": status,
                "parameters_optimized": False,
                "variant_reselected": False,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
            }
        ]
    )


def markdown_table(frame: pd.DataFrame) -> str:
    view = frame.fillna("").astype(str)
    lines = [
        "| " + " | ".join(view.columns) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append(
            "| "
            + " | ".join(row[column].replace("|", "/") for column in view.columns)
            + " |"
        )
    return "\n".join(lines)


def report_text(
    inventory: pd.DataFrame,
    contract: pd.DataFrame,
    sample: pd.DataFrame,
    primary: pd.DataFrame,
    router: pd.DataFrame,
    thresholds: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    r = readiness.iloc[0]
    return f"""# Price Action 52W Prospective OOS Monitor

Generated: {r["generated_at"]}

## Executive verdict

The monitor is active in read-only mode. Historical pre-freeze evidence remains
context only. Current sample status is `{r["sample_status"]}` and final label is
`{r["final_monitor_label"]}`.

- Freeze date: `{r["freeze_date"]}`
- First eligible OOS date: `{FIRST_ELIGIBLE_DATE}`
- Latest available data date: `{r["latest_available_data_date"]}`
- Eligible observed trading days: `{r["eligible_day_count"]}`
- Eligible completed trades: `{r["eligible_trade_count"]}`
- Recertification ready: `{r["recertification_ready"]}`

## Sample status

{markdown_table(sample)}

## Primary tracking

{markdown_table(primary)}

## Router C tracking

{markdown_table(router)}

## Decision thresholds

{markdown_table(thresholds)}

The threshold policy is OR-based for preliminary evidence. A full
`RECERTIFICATION_READY` decision additionally requires evaluable post-freeze metrics
for both the primary and Router C so a fair common-capital comparison can be made.

## Frozen monitor contract

{markdown_table(contract)}

## Source inventory

{markdown_table(inventory)}

## Decision

No rule, parameter, candidate, router mapping, fill assumption, or sizing assumption
was changed. Exact next task: `{r["exact_next_task"]}`.

## Hard warning

{HARD_WARNING}
"""


def dossier_text(readiness: pd.DataFrame, thresholds: pd.DataFrame) -> str:
    r = readiness.iloc[0]
    return f"""# Price Action 52W Prospective OOS Monitor

## Verdict

The research-only monitor is created for the frozen PA52 primary and Router C.
Only observations from `{FIRST_ELIGIBLE_DATE}` onward count as decision evidence.

Current final label: `{r["final_monitor_label"]}`.

## Current sample

- Latest available data: `{r["latest_available_data_date"]}`
- Eligible observed trading days: `{r["eligible_day_count"]}`
- Eligible completed trades: `{r["eligible_trade_count"]}`
- Sample status: `{r["sample_status"]}`
- Recertification ready: `{r["recertification_ready"]}`

## Evidence gates

{markdown_table(thresholds)}

Any one threshold permits preliminary review. A recertification-ready comparison
also requires post-freeze performance, drawdown, and concentration evidence for
both candidates.

## Frozen identities

- Primary: `{PRIMARY_FULL_ID}`
- Router C: `{ROUTER_C_ID}`
- Capital: INR 10L common pool, no leverage
- Parameters: unchanged
- Variant selection: unchanged

## Exact next task

`{r["exact_next_task"]}`

## Hard warning

{HARD_WARNING}
"""


def main() -> None:
    frames = {
        name: read_csv(path)
        for name, path in INPUTS.items()
        if not path.is_dir()
    }
    inventory = source_inventory(frames)
    validate_frozen_contract(frames, inventory)

    latest = latest_available_date(inventory)
    dates = observed_market_dates(frames["snapshot_nifty"])
    eligible_days = len(dates)
    monthly_windows = len({(date.year, date.month) for date in dates})

    primary_trades = primary_post_freeze_trades(
        frames["primary_trade_ledger"], frames["primary_child_orders"]
    )
    primary_metrics = trade_metrics(primary_trades)
    router_c_metrics = router_metrics(frames["router_true_oos_performance"])
    eligible_trade_count = max(
        int(primary_metrics["trade_count"]), int(router_c_metrics["trade_count"])
    )
    regime = regime_event_status(frames["snapshot_nifty"], eligible_trade_count)
    thresholds = threshold_frame(
        eligible_days, eligible_trade_count, monthly_windows, regime
    )
    threshold_count = int(thresholds["threshold_met"].sum())
    preliminary = threshold_count > 0
    both_evaluable = (
        int(primary_metrics["trade_count"]) > 0
        and int(router_c_metrics["trade_count"]) > 0
        and primary_metrics["return_pct"] is not None
        and router_c_metrics["return_pct"] is not None
    )
    recertification_ready = bool(preliminary and both_evaluable)
    if recertification_ready:
        sample_status = "RECERTIFICATION_READY"
        final_label = READY_LABEL
        next_task = "RECERTIFY_PRICE_ACTION_52W_PRIMARY_VS_ROUTER_C_PROSPECTIVE_OOS"
    elif preliminary:
        sample_status = "PRELIMINARY_WATCH"
        final_label = PRELIMINARY_LABEL
        next_task = "CONTINUE_PA52_PROSPECTIVE_OOS_MONITOR_UNTIL_COMPARABLE_SAMPLE"
    else:
        sample_status = "INSUFFICIENT_SAMPLE"
        final_label = WAITING_LABEL
        next_task = "ACCUMULATE_POST_FREEZE_PA52_PRIMARY_AND_ROUTER_C_SAMPLE"

    primary_status = (
        "PRIMARY_RETAINED_WAITING_FOR_SAMPLE"
        if not preliminary
        else "PRIMARY_PROSPECTIVE_WATCH"
    )
    router_status = (
        "WATCH_ALTERNATE_WAITING_FOR_SAMPLE"
        if not preliminary
        else "WATCH_ALTERNATE_PROSPECTIVE_WATCH"
    )
    primary_tracking = tracking_frame(
        PRIMARY_ID,
        "ARENA_PRIMARY",
        latest,
        eligible_days,
        primary_metrics,
        primary_status,
    )
    router_tracking = tracking_frame(
        ROUTER_C_ID,
        "WATCH_ALTERNATE",
        latest,
        eligible_days,
        router_c_metrics,
        router_status,
    )
    sample_status_frame = pd.DataFrame(
        [
            {
                "freeze_date": FREEZE_DATE,
                "first_eligible_oos_date": FIRST_ELIGIBLE_DATE,
                "latest_available_data_date": latest,
                "latest_data_precedes_first_eligible_date": (
                    not latest or pd.Timestamp(latest) < pd.Timestamp(FIRST_ELIGIBLE_DATE)
                ),
                "eligible_day_count": eligible_days,
                "eligible_trade_count": eligible_trade_count,
                "primary_eligible_trade_count": int(primary_metrics["trade_count"]),
                "router_c_eligible_trade_count": int(router_c_metrics["trade_count"]),
                "post_freeze_monthly_window_count": monthly_windows,
                "meaningful_regime_event_with_trades": regime["regime_event"],
                "regime_event_type": regime["regime_event_type"],
                "sma200_state_switch_count": regime["sma_state_switch_count"],
                "high_vol_day_count": regime["high_vol_day_count"],
                "thresholds_met_count": threshold_count,
                "sample_status": sample_status,
                "historical_pre_freeze_rows_counted": 0,
                "parameters_optimized": False,
                "variant_reselected": False,
            }
        ]
    )
    readiness = pd.DataFrame(
        [
            {
                "monitor_created": True,
                "latest_available_data_date": latest,
                "freeze_date": FREEZE_DATE,
                "eligible_trade_count": eligible_trade_count,
                "eligible_day_count": eligible_days,
                "sample_status": sample_status,
                "primary_candidate_status": primary_status,
                "router_c_status": router_status,
                "recertification_ready": recertification_ready,
                "final_monitor_label": final_label,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": next_task,
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )
    contract = contract_frame()

    OUT.mkdir(parents=True, exist_ok=True)
    csv_frames = {
        "source_inventory": inventory,
        "contract": contract,
        "sample_status": sample_status_frame,
        "primary_tracking": primary_tracking,
        "router_tracking": router_tracking,
        "thresholds": thresholds,
        "readiness": readiness,
    }
    for key, frame in csv_frames.items():
        frame.to_csv(OUTPUTS[key], index=False)
    OUTPUTS["report"].write_text(
        report_text(
            inventory,
            contract,
            sample_status_frame,
            primary_tracking,
            router_tracking,
            thresholds,
            readiness,
        ),
        encoding="utf-8",
    )
    DOSSIER.parent.mkdir(parents=True, exist_ok=True)
    DOSSIER.write_text(dossier_text(readiness, thresholds), encoding="utf-8")

    if len(list(OUT.iterdir())) != 8:
        raise RuntimeError("Expected exactly eight prospective-monitor artifacts")
    if any(not path.exists() or path.stat().st_size == 0 for path in OUTPUTS.values()):
        raise RuntimeError("One or more prospective-monitor artifacts are missing or empty")
    permission_columns = [
        "promotion_eligible",
        "tiny_paper_allowed",
        "production_allowed",
        "live_router_allowed",
    ]
    if readiness[permission_columns].any(axis=None):
        raise RuntimeError("A forbidden prospective-monitor permission was enabled")


if __name__ == "__main__":
    main()
