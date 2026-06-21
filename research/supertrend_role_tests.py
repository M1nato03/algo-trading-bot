"""Research-only fixed-parameter Supertrend role tests.

Tests ST_7_3 and ST_14_3 against the common-capital PA52 ledger as exit,
confirmation, veto, and sizing helpers. No parameter search, live execution,
production mutation, or candidate replacement is performed.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import strategy_adapter_price_action_breakout_52w as cost_adapter
import strategy_interaction_arena_v0_1 as interaction
import supertrend_arena_adapter_v2 as supertrend


ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
OUT = ARENA / "supertrend_role_tests"
DOSSIER = ROOT / "docs" / "strategy_dossiers" / "SUPERTREND_ROLE_TESTS.md"
CAPITAL = 1_000_000.0
VARIANTS = {
    "ST_7_3": (7, 3.0),
    "ST_14_3": (14, 3.0),
}
ROLES = [
    "EXIT_OVERLAY",
    "CONFIRMATION_FILTER",
    "VETO_FILTER",
    "SIZING_HELPER",
]
HARD_WARNING = (
    "This does not authorize live trading, broker execution, tiny paper, "
    "production routing, or strategy-rule changes."
)

INPUTS = {
    "supertrend_readiness": ARENA
    / "supertrend_adapter_v2"
    / "supertrend_v2_arena_readiness.csv",
    "supertrend_role_profile": ARENA
    / "supertrend_adapter_v2"
    / "supertrend_v2_role_profile.csv",
    "supertrend_performance": ARENA
    / "supertrend_adapter_v2"
    / "supertrend_v2_performance_summary.csv",
    "supertrend_trade_ledger": ARENA
    / "supertrend_adapter_v2"
    / "supertrend_v2_trade_ledger.csv",
    "capacity_readiness": ARENA
    / "supertrend_v2_capacity_frontier"
    / "supertrend_capacity_readiness.csv",
    "capacity_champions": ARENA
    / "supertrend_v2_capacity_frontier"
    / "supertrend_capacity_champion_candidates.csv",
    "pa52_status": ARENA
    / "price_action_breakout_52w_post_sizing_recertification"
    / "price_action_52w_post_sizing_candidate_status.csv",
    "pa52_trades": ARENA
    / "price_action_breakout_52w_position_sizing"
    / "price_action_52w_position_sizing_trade_ledger.csv",
    "pa52_orders": ARENA
    / "price_action_breakout_52w_position_sizing"
    / "price_action_52w_position_sizing_child_order_ledger.csv",
    "interaction_roles": ARENA
    / "strategy_interaction_arena_v0_1"
    / "interaction_arena_role_permutation_results.csv",
    "interaction_readiness": ARENA
    / "strategy_interaction_arena_v0_1"
    / "interaction_arena_readiness.csv",
    "arena_rankings": ARENA / "strategy_arena_baseline_rankings.csv",
    "candidate_registry": ARENA
    / "candidate_registry_expansion"
    / "arena_candidate_registry_expanded.csv",
    "snapshot_ohlcv": ARENA.parent / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache",
}

OUTPUTS = {
    "inventory": OUT / "supertrend_role_source_inventory.csv",
    "contract": OUT / "supertrend_role_contract.csv",
    "EXIT_OVERLAY": OUT / "supertrend_exit_overlay_results.csv",
    "CONFIRMATION_FILTER": OUT / "supertrend_confirmation_filter_results.csv",
    "VETO_FILTER": OUT / "supertrend_veto_filter_results.csv",
    "SIZING_HELPER": OUT / "supertrend_sizing_helper_results.csv",
    "scorecard": OUT / "supertrend_role_scorecard.csv",
    "readiness": OUT / "supertrend_role_readiness.csv",
    "report": OUT / "supertrend_role_tests_report.md",
}

STATE_CACHE: dict[tuple[str, int, float], pd.DataFrame] = {}
PRICE_CACHE: dict[str, pd.DataFrame] = {}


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


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, path in INPUTS.items():
        is_folder = path.is_dir()
        frame = frames.get(name, pd.DataFrame())
        exists = path.exists() and (is_folder or path.stat().st_size > 0)
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": exists,
                "usable": exists and (is_folder or not frame.empty),
                "row_count": len(list(path.glob("*.csv"))) if is_folder else len(frame),
                "source_role": (
                    "READ_ONLY_OHLCV"
                    if is_folder
                    else "READ_ONLY_GOVERNANCE_OR_LEDGER_EVIDENCE"
                ),
                "caveat": (
                    "Current available universe; not PIT membership certified."
                    if is_folder
                    else ""
                ),
            }
        )
    return pd.DataFrame(rows)


def validate_inputs(frames: dict[str, pd.DataFrame], inventory: pd.DataFrame) -> None:
    missing = inventory[~inventory["usable"]]["source_name"].tolist()
    if missing:
        raise RuntimeError(f"Required Supertrend role-test inputs missing: {missing}")
    st_ready = frames["supertrend_readiness"].iloc[0].to_dict()
    cap_ready = frames["capacity_readiness"].iloc[0].to_dict()
    pa = frames["pa52_status"].iloc[0].to_dict()
    arena = selected(frames["arena_rankings"], "strategy_id", "PRICE_ACTION_BREAKOUT_52W")
    checks = {
        "st7_identity": st_ready.get("best_standalone_variant") == "ST_7_3 / NEXT_CLOSE",
        "st7_rank_eligible": as_bool(st_ready.get("standalone_arena_rank_eligible")),
        "st14_identity": cap_ready.get("best_unlevered_candidate")
        == "ST_14_3__C_CAP20L_MAX40_50K",
        "st14_rank_eligible": as_bool(cap_ready.get("arena_rank_eligible")),
        "pa_identity": (
            pa.get("selected_variant") == "VOL_TOP25_SKIP"
            and pa.get("selected_fill_scenario") == "NEXT_CLOSE_DELAYED"
            and pa.get("selected_sizing_variant") == "D_NIFTY_HALF_BELOW200"
        ),
        "pa_rank_one": str(arena.get("arena_rank", "")) in {"1", "1.0"},
    }
    failed = [name for name, value in checks.items() if not value]
    if failed:
        raise RuntimeError(f"Supertrend role-test identity mismatch: {failed}")


def role_contract() -> pd.DataFrame:
    rows = []
    definitions = {
        "EXIT_OVERLAY": (
            "Keep PA52 entry; exit at next close after first causal bearish Supertrend flip before base exit.",
            "Reduce drawdown and worst trade without destroying edge.",
        ),
        "CONFIRMATION_FILTER": (
            "Admit PA52 entry only when entry-date Supertrend state is bullish.",
            "Reject entries lacking bullish trend confirmation.",
        ),
        "VETO_FILTER": (
            "Skip PA52 entry only when entry-date Supertrend state is bearish; unknown state remains admitted.",
            "Avoid explicitly bearish entries without requiring confirmation.",
        ),
        "SIZING_HELPER": (
            "Use full size in bullish state and half size in bearish or unavailable state.",
            "Reduce downside while preserving participation.",
        ),
    }
    for variant, (period, multiplier) in VARIANTS.items():
        for role in ROLES:
            rule, objective = definitions[role]
            rows.append(
                {
                    "role_id": role,
                    "supertrend_variant": variant,
                    "atr_period": period,
                    "multiplier": multiplier,
                    "base_candidate": (
                        "PRICE_ACTION_BREAKOUT_52W / VOL_TOP25_SKIP / "
                        "NEXT_CLOSE_DELAYED / D_NIFTY_HALF_BELOW200"
                    ),
                    "fixed_rule": rule,
                    "objective": objective,
                    "signal_timing": "ENTRY_DATE_STATE_OR_POST_ENTRY_CLOSE_FLIP",
                    "fill_rule": "NEXT_CLOSE_FOR_EXIT_OVERLAY; BASE_FILLS_OTHERWISE",
                    "common_capital": CAPITAL,
                    "parameter_optimization": False,
                    "variant_selection": False,
                    "promotion_eligible": False,
                }
            )
    return pd.DataFrame(rows)


def symbol_prices(symbol: str) -> pd.DataFrame:
    if symbol not in PRICE_CACHE:
        path = INPUTS["snapshot_ohlcv"] / f"{symbol}.csv"
        frame = supertrend.load_symbol(path)
        PRICE_CACHE[symbol] = frame.set_index("Date").sort_index() if not frame.empty else frame
    return PRICE_CACHE[symbol]


def state_frame(symbol: str, period: int, multiplier: float) -> pd.DataFrame:
    key = (symbol, period, multiplier)
    if key not in STATE_CACHE:
        prices = symbol_prices(symbol)
        if prices.empty:
            STATE_CACHE[key] = pd.DataFrame(columns=["trend", "bearish_flip"])
        else:
            computed = supertrend.compute_supertrend(
                prices.reset_index(), period, multiplier
            ).set_index("Date")
            computed["bearish_flip"] = (computed["trend"] == -1) & (
                computed["trend"].shift() == 1
            )
            STATE_CACHE[key] = computed[["trend", "bearish_flip"]]
    return STATE_CACHE[key]


def state_at(symbol: str, date_value: Any, period: int, multiplier: float) -> int:
    state = state_frame(symbol, period, multiplier)
    row = state[state.index <= pd.Timestamp(date_value)].tail(1)
    return int(row.iloc[0]["trend"]) if not row.empty else 0


def base_price_action() -> tuple[pd.DataFrame, pd.DataFrame]:
    trades, orders = interaction.selected_price_action()
    return trades.copy(), orders.copy()


def transform(
    base: pd.DataFrame,
    role: str,
    variant: str,
    period: int,
    multiplier: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    admitted: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    for record in base.to_dict("records"):
        symbol = str(record["symbol"])
        trend = state_at(symbol, record["entry_date"], period, multiplier)
        base_return = float(record["gross_return_pct"])
        action = "ADMIT"
        reason = "UNCHANGED"
        scale = 1.0
        if role == "CONFIRMATION_FILTER" and trend != 1:
            action, reason = "SKIP", "NOT_BULLISH"
        elif role == "VETO_FILTER" and trend == -1:
            action, reason = "SKIP", "BEARISH_VETO"
        elif role == "SIZING_HELPER" and trend != 1:
            scale, reason = 0.5, "HALF_SIZE_BEARISH_OR_UNKNOWN"

        out = dict(record)
        exit_advanced = False
        if action == "ADMIT" and role == "EXIT_OVERLAY":
            states = state_frame(symbol, period, multiplier)
            entry = pd.Timestamp(record["entry_date"])
            original_exit = pd.Timestamp(record["exit_date"])
            flips = states[
                (states.index >= entry)
                & (states.index < original_exit)
                & states["bearish_flip"]
            ]
            if not flips.empty:
                prices = symbol_prices(symbol)
                future = prices[
                    (prices.index > flips.index[0]) & (prices.index <= original_exit)
                ]
                if not future.empty:
                    new_exit = future.index[0]
                    new_price = float(future.iloc[0]["Close"])
                    out["exit_date"] = new_exit.date().isoformat()
                    out["exit_price"] = new_price
                    out["gross_pnl"] = (
                        new_price - float(out["entry_price"])
                    ) * float(out["shares_or_units"])
                    out["gross_return_pct"] = (
                        new_price / float(out["entry_price"]) - 1.0
                    ) * 100.0
                    out["holding_days"] = int(
                        (new_exit - pd.Timestamp(out["entry_date"])).days
                    )
                    out["exit_reason"] = "SUPERTREND_BEARISH_FLIP_OVERLAY"
                    exit_advanced = True
                    reason = "EARLY_BEARISH_FLIP_EXIT"

        if action == "ADMIT" and role == "SIZING_HELPER":
            for column in [
                "shares_or_units",
                "gross_pnl",
                "target_notional",
            ]:
                if column in out and pd.notna(out[column]):
                    out[column] = float(out[column]) * scale
            out["size_scale"] = float(out.get("size_scale", 1.0)) * scale

        audit.append(
            {
                "base_trade_id": record["trade_id"],
                "symbol": symbol,
                "role_id": role,
                "supertrend_variant": variant,
                "entry_date": record["entry_date"],
                "entry_state": trend,
                "action": action,
                "reason": reason,
                "size_scale_applied": scale,
                "base_trade_return_pct": base_return,
                "transformed_trade_return_pct": (
                    float(out["gross_return_pct"]) if action == "ADMIT" else np.nan
                ),
                "exit_advanced": exit_advanced,
            }
        )
        if action == "ADMIT":
            out["trade_id"] = f"{variant}_{role}-{len(admitted)+1:06d}"
            out["supertrend_variant"] = variant
            out["role_id"] = role
            admitted.append(out)
    return pd.DataFrame(admitted), pd.DataFrame(audit)


def annual_status(curve: pd.DataFrame, candidate_id: str) -> tuple[str, pd.DataFrame]:
    annual = interaction.annual_validation(candidate_id, curve)
    return interaction.aggregate_window_status(annual), annual


def stress_status(
    metric: dict[str, Any],
    trades: pd.DataFrame,
    orders: pd.DataFrame,
) -> tuple[str, str]:
    net = float(metric["net_return_fees_slippage_pct"])
    turnover = float(metric["turnover"])
    stressed = []
    for bps in [20, 30, 50]:
        extra = turnover / CAPITAL * (bps - 10) / 100.0
        stressed.append(net - extra)
    cost_map = (
        orders.groupby("trade_id")["total_execution_cost"].sum()
        if not orders.empty
        else pd.Series(dtype=float)
    )
    pnl = (
        pd.to_numeric(trades["gross_pnl"], errors="coerce").fillna(0.0)
        - trades["trade_id"].map(cost_map).fillna(0.0)
    )
    remove_top = net - max(float(pnl.nlargest(min(3, len(pnl))).sum()) / CAPITAL * 100.0, 0.0)
    status = "PASS" if min(stressed + [remove_top]) > 0 else "WATCH"
    detail = (
        f"slippage50_return={stressed[-1]:.4f};"
        f"remove_top3_return={remove_top:.4f}"
    )
    return status, detail


def evaluate_role(
    base: pd.DataFrame,
    role: str,
    variant: str,
    period: int,
    multiplier: float,
    base_metric: dict[str, Any],
) -> tuple[dict[str, Any], pd.DataFrame]:
    trades, audit = transform(base, role, variant, period, multiplier)
    orders = cost_adapter.build_child_orders(trades) if not trades.empty else pd.DataFrame()
    curve = interaction.curve_from_trades(trades, orders, CAPITAL)
    meta = interaction.trade_metadata(trades, orders)
    candidate_id = f"PA52_{variant}_{role}"
    metric = interaction.metric_from_curve(
        candidate_id,
        curve,
        "SUPERTREND_ROLE_TEST",
        complexity=3,
        caveat="Fixed Supertrend role on common-capital PA52 research ledger.",
        **meta,
    )
    oos_status, annual = annual_status(curve, candidate_id)
    stress, stress_detail = stress_status(metric, trades, orders)
    skipped = audit[audit["action"].eq("SKIP")]
    altered = audit[
        audit["exit_advanced"]
        | (audit["size_scale_applied"] < 1.0)
    ]
    base_count = len(base)
    return_preservation = (
        metric["net_return_fees_slippage_pct"]
        / base_metric["net_return_fees_slippage_pct"]
        * 100.0
        if base_metric["net_return_fees_slippage_pct"]
        else np.nan
    )
    dd_improvement = (
        abs(base_metric["max_drawdown_pct"]) - abs(metric["max_drawdown_pct"])
    )
    worst_improvement = (
        metric["worst_trade_return"] - base_metric["worst_trade_return"]
    )
    helped = bool(
        metric["net_return_fees_slippage_pct"]
        > base_metric["net_return_fees_slippage_pct"] + 0.01
        or (
            dd_improvement >= 3.0
            and return_preservation >= 80.0
            and oos_status != "BLOCK"
        )
    )
    no_op = bool(
        len(trades) == base_count
        and altered.empty
        and abs(
            metric["net_return_fees_slippage_pct"]
            - base_metric["net_return_fees_slippage_pct"]
        )
        < 0.0001
    )
    if helped:
        status = "HELPED"
    elif no_op:
        status = "NO_OP"
    elif oos_status == "BLOCK" or return_preservation < 50:
        status = "HARMFUL"
    else:
        status = "WATCH"
    result = {
        "candidate_id": candidate_id,
        "role_id": role,
        "supertrend_variant": variant,
        "atr_period": period,
        "multiplier": multiplier,
        "base_candidate": "PRICE_ACTION_52W_COMMON_CAPITAL_COMPARATOR",
        "base_return_pct": base_metric["net_return_fees_slippage_pct"],
        "base_drawdown_pct": base_metric["max_drawdown_pct"],
        "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
        "CAGR": metric["CAGR"],
        "max_drawdown_pct": metric["max_drawdown_pct"],
        "return_preservation_pct": round(return_preservation, 4),
        "drawdown_improvement_pct_points": round(dd_improvement, 4),
        "worst_trade_return": metric["worst_trade_return"],
        "worst_trade_improvement_pct_points": round(worst_improvement, 4),
        "base_trade_count": base_count,
        "trade_count": metric["trade_count"],
        "admitted_trade_count": len(trades),
        "skipped_trade_count": len(skipped),
        "altered_trade_count": len(altered),
        "skipped_trade_average_base_return_pct": round(
            float(skipped["base_trade_return_pct"].mean()), 4
        )
        if not skipped.empty
        else np.nan,
        "skipped_trade_win_rate_pct": round(
            float((skipped["base_trade_return_pct"] > 0).mean() * 100.0), 4
        )
        if not skipped.empty
        else np.nan,
        "win_rate": metric["win_rate"],
        "concentration_pct": metric["concentration_pct"],
        "cost_drag_pct": metric["cost_drag_pct"],
        "return_drawdown_score": metric["return_drawdown_score"],
        "OOS_status": oos_status,
        "walkforward_status": oos_status,
        "stress_status": stress,
        "fill_realism_status": "PASS" if role != "EXIT_OVERLAY" else "WATCH",
        "stress_detail": stress_detail,
        "did_help_primary": helped,
        "no_op": no_op,
        "role_status": status,
        "parameters_optimized": False,
        "promotion_eligible": False,
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "live_router_allowed": False,
        "annual_profitable_windows": int(
            (annual["net_return_fees_slippage_pct"] > 0).sum()
        ),
        "annual_window_count": len(annual),
    }
    return result, audit


def scorecard(results: pd.DataFrame) -> pd.DataFrame:
    out = results.copy()
    preservation = pd.to_numeric(out["return_preservation_pct"], errors="coerce")
    dd_gain = pd.to_numeric(
        out["drawdown_improvement_pct_points"], errors="coerce"
    )
    worst_gain = pd.to_numeric(
        out["worst_trade_improvement_pct_points"], errors="coerce"
    )
    status_points = {"PASS": 90.0, "WATCH": 55.0, "BLOCK": 0.0}
    out["return_preservation_score"] = np.clip(preservation, 0, 100)
    out["drawdown_help_score"] = np.clip(50 + dd_gain * 5, 0, 100)
    out["worst_trade_help_score"] = np.clip(50 + worst_gain * 4, 0, 100)
    out["OOS_score"] = out["OOS_status"].map(status_points).fillna(40)
    out["stress_score"] = out["stress_status"].map(status_points).fillna(40)
    out["activity_score"] = np.where(out["no_op"], 0.0, 100.0)
    out["no_op_penalty"] = np.where(out["no_op"], 35.0, 0.0)
    out["role_score"] = (
        out["return_preservation_score"] * 0.30
        + out["drawdown_help_score"] * 0.20
        + out["worst_trade_help_score"] * 0.10
        + out["OOS_score"] * 0.15
        + out["stress_score"] * 0.10
        + out["activity_score"] * 0.15
        - out["no_op_penalty"]
    ).round(4)
    out = out.sort_values(
        ["role_score", "candidate_id"], ascending=[False, True]
    ).reset_index(drop=True)
    out["rank"] = range(1, len(out) + 1)
    return out


def markdown_table(frame: pd.DataFrame, max_rows: int = 30) -> str:
    view = frame.head(max_rows).fillna("").astype(str)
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
    score: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    ready = readiness.iloc[0]
    return f"""# Supertrend Role Tests

Generated: {ready["generated_at"]}

## Executive verdict

Fixed ST_7_3 and ST_14_3 were tested as PA52 exit, confirmation, veto, and
sizing helpers on the same INR 10L common-capital comparator. No parameter
optimization or variant replacement occurred.

- Best role: `{ready["best_role"]}`
- Best role status: `{ready["best_role_status"]}`
- Did Supertrend help primary: `{ready["did_supertrend_help_primary_candidate"]}`
- Final label: `{ready["final_role_label"]}`

The 975.1628% PA52 Arena headline uses the post-sizing source-study capital
convention. These role tests use a common-capital exposure-capped comparator and
are not directly comparable to that headline.

## Role scorecard

{markdown_table(score)}

## Interpretation

`NO_OP` means the fixed Supertrend rule did not alter the compatible PA52
sample and therefore cannot be claimed as helpful. `HELPED` requires either
higher common-capital return or material drawdown improvement while preserving
at least 80% of return and avoiding OOS block.

## Contract

{markdown_table(contract)}

## Source inventory

{markdown_table(inventory)}

## Decision

All permissions remain false. Exact next task:
`{ready["exact_next_task"]}`.

## Hard warning

{HARD_WARNING}
"""


def dossier_text(readiness: pd.DataFrame, score: pd.DataFrame) -> str:
    ready = readiness.iloc[0]
    top = score.iloc[0]
    return f"""# Supertrend Role Tests

## Verdict

The fixed Supertrend role pass is complete. Best tested role:
`{ready["best_role"]}` with status `{ready["best_role_status"]}`.

It produced `{top["net_return_fees_slippage_pct"]}%` common-capital net return
and `{top["max_drawdown_pct"]}%` drawdown. Supertrend helped the PA52 primary:
`{ready["did_supertrend_help_primary_candidate"]}`.

## Scope

- ST_7_3 and ST_14_3 only
- Exit overlay, bullish confirmation, bearish veto, and half-size helper
- Frozen PA52 entries and common-capital comparator
- No parameter search or candidate replacement

The PA52 Arena headline and this common-capital role test use different capital
conventions and must not be compared directly.

## Final label

`{ready["final_role_label"]}`

## Exact next task

`{ready["exact_next_task"]}`

## Permissions

Promotion, tiny paper, production, and live routing remain false.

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
    validate_inputs(frames, inventory)
    contract = role_contract()
    base_trades, base_orders = base_price_action()
    base_curve = interaction.curve_from_trades(base_trades, base_orders, CAPITAL)
    base_meta = interaction.trade_metadata(base_trades, base_orders)
    base_metric = interaction.metric_from_curve(
        "PRICE_ACTION_52W_COMMON_CAPITAL_COMPARATOR",
        base_curve,
        "BASE",
        complexity=1,
        **base_meta,
    )

    rows = []
    for variant, (period, multiplier) in VARIANTS.items():
        for role in ROLES:
            result, _audit = evaluate_role(
                base_trades,
                role,
                variant,
                period,
                multiplier,
                base_metric,
            )
            rows.append(result)
    results = pd.DataFrame(rows)
    score = scorecard(results)
    best = score.iloc[0]
    helped_any = bool(score["did_help_primary"].any())
    role_candidate_eligible = bool(
        helped_any
        and best["OOS_status"] != "BLOCK"
        and best["stress_status"] != "BLOCK"
        and not best["no_op"]
    )
    if role_candidate_eligible:
        final_label = "SUPERTREND_ROLE_TESTS_HELPFUL_SHADOW_CANDIDATE"
        next_task = "BUILD_SUPERTREND_BEST_ROLE_TRUE_OOS_RECERTIFICATION"
    elif bool((score["role_status"] == "WATCH").any()):
        final_label = "SUPERTREND_ROLE_TESTS_WATCH_NO_PRIMARY_IMPROVEMENT"
        next_task = "RETAIN_SUPERTREND_STANDALONE_AND_MONITOR_ROLE_EVIDENCE"
    else:
        final_label = "SUPERTREND_ROLE_TESTS_NO_HELPFUL_ROLE"
        next_task = "RETAIN_SUPERTREND_STANDALONE_SHADOW_CANDIDATE"

    readiness = pd.DataFrame(
        [
            {
                "role_tests_created": True,
                "best_role": f"{best['role_id']} / {best['supertrend_variant']}",
                "best_role_status": best["role_status"],
                "best_role_return": best["net_return_fees_slippage_pct"],
                "best_role_drawdown": best["max_drawdown_pct"],
                "did_supertrend_help_primary_candidate": helped_any,
                "standalone_rank_eligible": True,
                "role_candidate_eligible": role_candidate_eligible,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_role_label": final_label,
                "exact_next_task": next_task,
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )

    OUT.mkdir(parents=True, exist_ok=True)
    inventory.to_csv(OUTPUTS["inventory"], index=False)
    contract.to_csv(OUTPUTS["contract"], index=False)
    for role in ROLES:
        role_rows = score[score["role_id"].eq(role)].sort_values(
            "supertrend_variant"
        )
        role_rows.to_csv(OUTPUTS[role], index=False)
    score.to_csv(OUTPUTS["scorecard"], index=False)
    readiness.to_csv(OUTPUTS["readiness"], index=False)
    OUTPUTS["report"].write_text(
        report_text(inventory, contract, score, readiness), encoding="utf-8"
    )
    DOSSIER.parent.mkdir(parents=True, exist_ok=True)
    DOSSIER.write_text(dossier_text(readiness, score), encoding="utf-8")

    if len(list(OUT.iterdir())) != 9:
        raise RuntimeError("Expected exactly nine Supertrend role-test artifacts")
    if any(not path.exists() or path.stat().st_size == 0 for path in OUTPUTS.values()):
        raise RuntimeError("Supertrend role-test artifact missing or empty")
    if readiness[
        [
            "promotion_eligible",
            "tiny_paper_allowed",
            "production_allowed",
            "live_router_allowed",
        ]
    ].any(axis=None):
        raise RuntimeError("Forbidden Supertrend role permission enabled")


if __name__ == "__main__":
    main()
