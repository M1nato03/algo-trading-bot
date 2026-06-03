"""Build a consolidated execution-style cost ledger for research reports.

This script is intentionally read-only with respect to runtime trading state.
It does not import broker/execution modules and does not mutate production JSON
state. Outputs are written only to research/reporting folders.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "turnover_cost"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "CONSOLIDATED_EXECUTION_COST_LEDGER.md"

POOL_A_TRADES = ROOT / "reports" / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
POOL_A_POSITIONS = ROOT / "reports" / "pool_a_champion_adapter" / "old_pool_a_champion_replay_positions.csv"
POOL_B_TRADES = ROOT / "reports" / "pool_b_production_replay" / "pool_b_production_trades.csv"
POOL_B_POSITIONS = ROOT / "reports" / "pool_b_production_replay" / "pool_b_production_positions.csv"
LOW_VOL_TURNOVER = ROOT / "reports" / "sector_rotation_rebalance" / "low_vol_rebalance_turnover.csv"
LOW_VOL_SUMMARY = ROOT / "reports" / "sector_rotation_rebalance" / "low_vol_rebalance_summary.csv"
V08_SHADOW_LEDGER = ROOT / "reports" / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_ledger.csv"
V08_SHADOW_HISTORY = ROOT / "reports" / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_history.csv"
V08_COST_SUMMARY = ROOT / "reports" / "full_system_replay" / "full_system_v0_8_cost_adjusted_summary.csv"
V08_COST_INTEGRITY = ROOT / "reports" / "full_system_replay" / "full_system_v0_8_cost_integrity.csv"
V08_SUMMARY = ROOT / "reports" / "full_system_replay" / "full_system_v0_8_summary.csv"
V08_ALLOCATION_SUMMARY = ROOT / "reports" / "full_system_replay" / "full_system_v0_8_allocation_summary.csv"
OLD_ENGINE_SUMMARY = ROOT / "reports" / "turnover_cost" / "turnover_cost_engine_summary.csv"
OLD_TRADE_ESTIMATES = ROOT / "reports" / "turnover_cost" / "turnover_cost_trade_level_estimates.csv"
OLD_ROUTER_AUDIT = ROOT / "reports" / "turnover_cost" / "turnover_cost_model_router_audit.csv"


LEDGER_COLUMNS = [
    "date",
    "engine",
    "sleeve",
    "symbol",
    "event_type",
    "side",
    "quantity",
    "price",
    "notional",
    "weight_before",
    "weight_after",
    "turnover_notional",
    "turnover_pct_of_equity",
    "source_file",
    "confidence_level",
    "reason_codes",
]


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def numeric(series: pd.Series | float | int | str | None) -> pd.Series | float:
    if isinstance(series, pd.Series):
        return pd.to_numeric(series, errors="coerce")
    try:
        return float(series) if series not in (None, "") else float("nan")
    except (TypeError, ValueError):
        return float("nan")


def as_date(value: object) -> str:
    if pd.isna(value):
        return "UNKNOWN"
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return str(value)
    return parsed.strftime("%Y-%m-%d")


def first_present(row: pd.Series, names: Iterable[str]) -> object:
    for name in names:
        if name in row.index and not pd.isna(row[name]):
            return row[name]
    return None


def make_row(
    date: object,
    engine: str,
    sleeve: str,
    symbol: object,
    event_type: str,
    side: object,
    quantity: object,
    price: object,
    notional: object,
    weight_before: object,
    weight_after: object,
    turnover_notional: object,
    turnover_pct_of_equity: object,
    source_file: Path,
    confidence_level: str,
    reason_codes: str,
) -> dict:
    return {
        "date": as_date(date),
        "engine": engine,
        "sleeve": sleeve,
        "symbol": "" if symbol is None or pd.isna(symbol) else str(symbol),
        "event_type": event_type,
        "side": "" if side is None or pd.isna(side) else str(side),
        "quantity": quantity,
        "price": price,
        "notional": notional,
        "weight_before": weight_before,
        "weight_after": weight_after,
        "turnover_notional": turnover_notional,
        "turnover_pct_of_equity": turnover_pct_of_equity,
        "source_file": rel(source_file),
        "confidence_level": confidence_level,
        "reason_codes": reason_codes,
    }


def build_pool_a_rows() -> list[dict]:
    df = read_csv(POOL_A_TRADES)
    rows: list[dict] = []
    if df.empty:
        return rows

    for _, row in df.iterrows():
        ticker = row.get("ticker", "")
        shares = numeric(row.get("shares"))
        entry_price = numeric(row.get("entry_price"))
        exit_price = numeric(row.get("exit_price"))
        entry_value = numeric(row.get("entry_value"))
        exit_value = numeric(row.get("exit_value"))
        friction = numeric(row.get("friction_cost"))
        reason = "TRADE_LEVEL_ENTRY_NOTIONAL"
        if pd.notna(friction) and friction > 0:
            reason += "|EMBEDDED_FRICTION_PRESENT"

        rows.append(
            make_row(
                row.get("entry_date"),
                "OLD_POOL_A_CHAMPION",
                "POOL_A",
                ticker,
                "COMPONENT_TRADE",
                "BUY",
                shares,
                entry_price,
                entry_value,
                "",
                "",
                abs(entry_value) if pd.notna(entry_value) else "",
                "",
                POOL_A_TRADES,
                "HIGH",
                reason,
            )
        )
        rows.append(
            make_row(
                row.get("exit_date"),
                "OLD_POOL_A_CHAMPION",
                "POOL_A",
                ticker,
                "COMPONENT_TRADE",
                "SELL",
                shares,
                exit_price,
                exit_value,
                "",
                "",
                abs(exit_value) if pd.notna(exit_value) else "",
                "",
                POOL_A_TRADES,
                "HIGH",
                "TRADE_LEVEL_EXIT_NOTIONAL|EMBEDDED_FRICTION_PRESENT",
            )
        )
    return rows


def build_pool_b_rows() -> list[dict]:
    df = read_csv(POOL_B_TRADES)
    rows: list[dict] = []
    if df.empty:
        return rows

    for _, row in df.iterrows():
        action = str(row.get("action", "")).upper()
        ticker = row.get("ticker", "")
        shares = numeric(row.get("shares"))
        entry_price = numeric(row.get("entry_price"))
        exit_price = numeric(row.get("exit_price"))
        signal_close = numeric(row.get("signal_close"))
        trade_value = numeric(row.get("trade_value"))
        proceeds = numeric(row.get("proceeds"))
        cost_incl_comm = numeric(row.get("cost_incl_comm"))

        if "SELL" in action or "EXIT" in action:
            price = exit_price if pd.notna(exit_price) else signal_close
            notional = proceeds if pd.notna(proceeds) else trade_value
        else:
            price = entry_price if pd.notna(entry_price) else signal_close
            notional = trade_value if pd.notna(trade_value) else cost_incl_comm

        turnover = abs(notional) if pd.notna(notional) else ""
        reason_codes = "TRADE_LEVEL_NOTIONAL"
        if pd.notna(cost_incl_comm) and cost_incl_comm > 0:
            reason_codes += "|BUY_SIDE_COMMISSION_OR_COST_FIELD_PRESENT"
        if "SKIP" in action:
            turnover = 0.0
            reason_codes += "|NON_EXECUTED_SKIP_ROW"

        rows.append(
            make_row(
                row.get("date"),
                "POOL_B_RECOVERY",
                "POOL_B",
                ticker,
                "COMPONENT_TRADE",
                action,
                shares,
                price,
                notional if pd.notna(notional) else "",
                "",
                "",
                turnover,
                "",
                POOL_B_TRADES,
                "HIGH",
                reason_codes,
            )
        )
    return rows


def build_low_vol_rows() -> list[dict]:
    summary = read_csv(LOW_VOL_SUMMARY)
    turnover = read_csv(LOW_VOL_TURNOVER)
    rows: list[dict] = []

    if not summary.empty:
        for _, row in summary.iterrows():
            variant = row.get("variant", "")
            turnover_estimate = numeric(row.get("turnover_estimate"))
            rows.append(
                make_row(
                    "COMMON_PERIOD",
                    "LOW_VOL_SECTOR_ROTATION",
                    "LOW_VOL",
                    variant,
                    "REBALANCE_TURNOVER_ESTIMATE",
                    "REBALANCE",
                    row.get("rebalance_count", ""),
                    "",
                    "",
                    "",
                    "",
                    "",
                    turnover_estimate if pd.notna(turnover_estimate) else "",
                    LOW_VOL_SUMMARY,
                    "MEDIUM",
                    "REBALANCE_LEVEL_TURNOVER_ESTIMATE|NO_TRADE_LEVEL_LEDGER|PIT_SECTOR_WARNINGS",
                )
            )

    if turnover.empty and not summary.empty:
        return rows

    for _, row in turnover.iterrows():
        variant = row.get("variant", "")
        rows.append(
            make_row(
                "COMMON_PERIOD",
                "LOW_VOL_SECTOR_ROTATION",
                "LOW_VOL",
                variant,
                "REBALANCE_COST_DRAG_ESTIMATE",
                "REBALANCE",
                row.get("rebalance_count", ""),
                "",
                "",
                "",
                "",
                "",
                "",
                LOW_VOL_TURNOVER,
                "MEDIUM",
                f"COST_DRAG_ESTIMATE_PCT={row.get('cost_drag_estimate_pct', '')}|SECTOR_SWITCHES={row.get('sector_switches', '')}",
            )
        )
    return rows


def build_v08_shadow_rows() -> list[dict]:
    df = read_csv(V08_SHADOW_LEDGER)
    rows: list[dict] = []
    if df.empty:
        return rows

    for _, row in df.iterrows():
        action = str(row.get("shadow_action", ""))
        turnover = 0.0
        reason = "SHADOW_STATE_NOT_EXECUTION|NO_REAL_ORDER|NO_PAPER_MUTATION"
        if "BUY" in action.upper() or "SELL" in action.upper():
            turnover = numeric(row.get("target_notional"))
            reason = "SHADOW_ORDER_TARGET_NOT_EXECUTED|NO_REAL_ORDER|NO_PAPER_MUTATION"

        rows.append(
            make_row(
                row.get("run_date"),
                "V0_8_SIMPLE_CORE",
                row.get("sleeve", ""),
                row.get("symbol", ""),
                "SHADOW_BASELINE_ALLOCATION",
                action,
                row.get("shadow_quantity", ""),
                row.get("reference_price", ""),
                row.get("target_notional", ""),
                "",
                row.get("target_allocation_pct", ""),
                turnover if pd.notna(turnover) else "",
                "",
                V08_SHADOW_LEDGER,
                "MEDIUM",
                reason,
            )
        )
    return rows


def build_v08_router_rows() -> list[dict]:
    df = read_csv(V08_COST_SUMMARY)
    rows: list[dict] = []
    if df.empty:
        return rows

    target_variants = {"V0_8_SIMPLE_CORE", "V0_8_CORE_PLUS_LOWVOL_5"}
    for _, row in df[df["variant"].isin(target_variants)].iterrows():
        rows.append(
            make_row(
                "COMMON_PERIOD",
                row.get("variant"),
                "FULL_SYSTEM_ROUTER",
                row.get("variant"),
                "ROUTER_TURNOVER_ESTIMATE",
                "ALLOCATION_CHURN_ESTIMATE",
                "",
                "",
                "",
                "",
                "",
                "",
                row.get("estimated_conservative_turnover_total", ""),
                V08_COST_SUMMARY,
                "LOW",
                "APPROX_COMPONENT_PLUS_ALLOCATION|ROUTER_AND_COMPONENT_NOT_SEPARABLE|DOUBLE_COUNT_REVIEW_REQUIRED",
            )
        )
    return rows


def build_ledger() -> pd.DataFrame:
    rows: list[dict] = []
    rows.extend(build_pool_a_rows())
    rows.extend(build_pool_b_rows())
    rows.extend(build_low_vol_rows())
    rows.extend(build_v08_shadow_rows())
    rows.extend(build_v08_router_rows())
    ledger = pd.DataFrame(rows, columns=LEDGER_COLUMNS)
    if ledger.empty:
        return ledger
    for col in ["quantity", "price", "notional", "weight_before", "weight_after", "turnover_notional", "turnover_pct_of_equity"]:
        ledger[col] = pd.to_numeric(ledger[col], errors="coerce")
    return ledger


def summarize_engine(ledger: pd.DataFrame) -> pd.DataFrame:
    records: list[dict] = []
    if ledger.empty:
        return pd.DataFrame(records)

    for engine, group in ledger.groupby("engine", dropna=False):
        turnover_notional = pd.to_numeric(group["turnover_notional"], errors="coerce").fillna(0.0)
        turnover_pct = pd.to_numeric(group["turnover_pct_of_equity"], errors="coerce")
        daily = group.assign(_turnover=turnover_notional).groupby("date")["_turnover"].sum()
        confidence_values = set(group["confidence_level"].dropna().astype(str))
        if "HIGH" in confidence_values and len(confidence_values) == 1:
            cost_confidence = "HIGH"
        elif "LOW" in confidence_values:
            cost_confidence = "LOW"
        else:
            cost_confidence = "MEDIUM"
        trade_level = bool((group["event_type"] == "COMPONENT_TRADE").any() and turnover_notional.sum() > 0)
        reconstructed = bool((group["event_type"].str.contains("ESTIMATE|SHADOW", regex=True)).any())
        records.append(
            {
                "engine": engine,
                "total_turnover_notional": round(float(turnover_notional.sum()), 2),
                "total_turnover_pct_estimate": round(float(turnover_pct.dropna().sum()), 3) if turnover_pct.notna().any() else "",
                "estimated_one_way_turnover": round(float(turnover_notional.sum() / 2.0), 2) if turnover_notional.sum() > 0 else "",
                "number_of_events": int(len(group)),
                "average_turnover_per_event": round(float(turnover_notional.mean()), 2) if len(group) else "",
                "max_daily_turnover": round(float(daily.max()), 2) if len(daily) else "",
                "cost_confidence": cost_confidence,
                "trade_level_data_exists": trade_level,
                "turnover_reconstructed": reconstructed,
                "source_files": "; ".join(sorted(set(group["source_file"].dropna().astype(str)))),
                "reason_codes": "|".join(sorted(set("|".join(group["reason_codes"].fillna("").astype(str)).split("|")))),
            }
        )
    return pd.DataFrame(records)


def build_router_summary() -> pd.DataFrame:
    cost = read_csv(V08_COST_SUMMARY)
    alloc = read_csv(V08_ALLOCATION_SUMMARY)
    records: list[dict] = []
    if cost.empty:
        return pd.DataFrame(records)

    for variant in ["V0_8_SIMPLE_CORE", "V0_8_CORE_PLUS_LOWVOL_5"]:
        row = cost[cost["variant"] == variant]
        arow = alloc[alloc["variant"] == variant] if not alloc.empty and "variant" in alloc else pd.DataFrame()
        if row.empty:
            continue
        r = row.iloc[0]
        ar = arow.iloc[0] if not arow.empty else pd.Series(dtype=object)
        low_vol = float(ar.get("average_low_vol_allocation_pct", 0) or 0)
        records.append(
            {
                "router_variant": variant,
                "allocation_churn_source": rel(V08_COST_SUMMARY),
                "estimated_conservative_turnover_total": r.get("estimated_conservative_turnover_total", ""),
                "hmm_posture_switch_count": ar.get("hmm_posture_switch_count", ""),
                "average_old_pool_a_allocation_pct": ar.get("average_old_pool_a_allocation_pct", ""),
                "average_defensive_allocation_pct": ar.get("average_defensive_allocation_pct", ""),
                "average_low_vol_allocation_pct": ar.get("average_low_vol_allocation_pct", ""),
                "component_turnover_present": True,
                "router_turnover_present": True,
                "router_turnover_separable_from_component": False,
                "double_count_risk": "HIGH" if low_vol > 0 else "MEDIUM",
                "recommended_handling": "REPORT_SEPARATELY_DO_NOT_STACK_BLINDLY",
                "confidence_level": "LOW",
            }
        )
    return pd.DataFrame(records)


def build_double_count_audit() -> pd.DataFrame:
    rows = [
        {
            "variant": "OLD_POOL_A_CHAMPION",
            "component_turnover_present": True,
            "router_turnover_present": False,
            "existing_curve_already_cost_adjusted": "yes_embedded_friction_field",
            "double_count_risk": "MEDIUM",
            "recommended_default_cost_scenario": "TRADE_LEVEL_INCREMENTAL_25BPS_WITH_EMBEDDED_COST_WARNING",
            "reason_codes": "TRADE_LEVEL_AVAILABLE|FRICTION_COST_FIELD_PRESENT",
        },
        {
            "variant": "POOL_B_RECOVERY",
            "component_turnover_present": True,
            "router_turnover_present": False,
            "existing_curve_already_cost_adjusted": "yes_buy_side_cost_field_partial",
            "double_count_risk": "MEDIUM",
            "recommended_default_cost_scenario": "TRADE_LEVEL_INCREMENTAL_25BPS_WITH_EMBEDDED_COST_WARNING",
            "reason_codes": "TRADE_LEVEL_AVAILABLE|COST_INCL_COMM_FIELD_PRESENT|RESEARCH_GRADE",
        },
        {
            "variant": "LOW_VOL_SECTOR_ROTATION",
            "component_turnover_present": False,
            "router_turnover_present": False,
            "existing_curve_already_cost_adjusted": "unknown_or_scenario_dependent",
            "double_count_risk": "MEDIUM",
            "recommended_default_cost_scenario": "REBALANCE_LEVEL_25BPS_APPROX",
            "reason_codes": "REBALANCE_LEVEL_ONLY|PIT_SECTOR_WARNINGS",
        },
        {
            "variant": "V0_8_SIMPLE_CORE",
            "component_turnover_present": True,
            "router_turnover_present": True,
            "existing_curve_already_cost_adjusted": "cost_adjusted_summary_exists",
            "double_count_risk": "MEDIUM",
            "recommended_default_cost_scenario": "CONSERVATIVE_HALF_TURNOVER_25BPS_SEPARATED_REVIEW",
            "reason_codes": "POOL_A_COMPONENT_PLUS_DEFENSIVE_ROUTER|APPROX_NOT_TRADE_LEVEL",
        },
        {
            "variant": "V0_8_CORE_PLUS_LOWVOL_5",
            "component_turnover_present": True,
            "router_turnover_present": True,
            "existing_curve_already_cost_adjusted": "cost_adjusted_summary_exists",
            "double_count_risk": "HIGH",
            "recommended_default_cost_scenario": "CONSERVATIVE_HALF_TURNOVER_25BPS_SEPARATED_REVIEW",
            "reason_codes": "POOL_A_COMPONENT_PLUS_LOW_VOL_REBALANCE_PLUS_ROUTER|APPROX_NOT_TRADE_LEVEL",
        },
        {
            "variant": "DEFENSIVE_SLEEVE",
            "component_turnover_present": False,
            "router_turnover_present": False,
            "existing_curve_already_cost_adjusted": "unknown",
            "double_count_risk": "LOW",
            "recommended_default_cost_scenario": "LOW_TURNOVER_25BPS_REFERENCE",
            "reason_codes": "BENCHMARK_REFERENCE|LOW_TURNOVER_EXPECTED",
        },
    ]
    return pd.DataFrame(rows)


def build_scenario_matrix() -> pd.DataFrame:
    cost = read_csv(V08_COST_SUMMARY)
    rows: list[dict] = []
    scenarios = [
        ("10bps", 10, 1.0),
        ("25bps", 25, 1.0),
        ("50bps", 50, 1.0),
        ("100bps", 100, 1.0),
        ("conservative_half_turnover_25bps", 25, 0.5),
        ("aggressive_full_turnover_50bps", 50, 1.0),
    ]
    if cost.empty:
        return pd.DataFrame(rows)

    for _, row in cost.iterrows():
        raw = numeric(row.get("raw_return_pct"))
        existing_loss = abs(numeric(row.get("return_loss_pct_points")))
        base_bps = numeric(row.get("cost_bps"))
        base_multiplier = 0.5 if "HALF" in str(row.get("cost_model", "")).upper() else 1.0
        if pd.isna(base_bps) or base_bps == 0 or pd.isna(existing_loss):
            continue
        for scenario, bps, turnover_multiplier in scenarios:
            scale = (bps / base_bps) * (turnover_multiplier / base_multiplier)
            drag = existing_loss * scale
            adjusted = raw - drag if pd.notna(raw) else ""
            if scenario == "conservative_half_turnover_25bps":
                adjusted = row.get("cost_adjusted_return_pct", adjusted)
                drag = existing_loss
            rows.append(
                {
                    "variant": row.get("variant", ""),
                    "scenario": scenario,
                    "cost_bps": bps,
                    "turnover_multiplier": turnover_multiplier,
                    "broker_cost_model": "ASSUMPTION_ONLY",
                    "raw_return_pct": row.get("raw_return_pct", ""),
                    "estimated_cost_drag_pct_points": round(float(drag), 2) if pd.notna(drag) else "",
                    "scenario_adjusted_return_pct": round(float(adjusted), 2) if pd.notna(numeric(adjusted)) else adjusted,
                    "data_quality": "APPROX_LINEAR_FROM_EXISTING_COST_REPORT",
                }
            )
    return pd.DataFrame(rows)


def lookup_variant(cost: pd.DataFrame, summary: pd.DataFrame, variant: str) -> dict:
    out: dict = {"raw_return_pct": "", "raw_max_drawdown_pct": "", "current_cost_adjusted_return_pct": "", "current_cost_adjusted_max_drawdown_pct": ""}
    if not cost.empty and "variant" in cost:
        c = cost[cost["variant"] == variant]
        if not c.empty:
            r = c.iloc[0]
            out.update(
                {
                    "raw_return_pct": r.get("raw_return_pct", ""),
                    "raw_max_drawdown_pct": r.get("raw_max_drawdown_pct", ""),
                    "current_cost_adjusted_return_pct": r.get("cost_adjusted_return_pct", ""),
                    "current_cost_adjusted_max_drawdown_pct": r.get("cost_adjusted_max_drawdown_pct", ""),
                    "current_cost_drag_pct_points": abs(numeric(r.get("return_loss_pct_points"))),
                }
            )
    if not summary.empty and "variant" in summary:
        s = summary[summary["variant"] == variant]
        if not s.empty:
            r = s.iloc[0]
            out["raw_return_pct"] = out["raw_return_pct"] if out["raw_return_pct"] != "" else r.get("total_return_pct", "")
            out["raw_max_drawdown_pct"] = out["raw_max_drawdown_pct"] if out["raw_max_drawdown_pct"] != "" else r.get("max_drawdown_pct", "")
    return out


def build_promotion_impact(engine_summary: pd.DataFrame) -> pd.DataFrame:
    cost = read_csv(V08_COST_SUMMARY)
    summary = read_csv(V08_SUMMARY)
    old_sens = read_csv(ROOT / "reports" / "turnover_cost" / "turnover_cost_sensitivity_matrix.csv")
    pool_b_scope = read_csv(ROOT / "reports" / "pool_b_certification" / "pool_b_current_universe_scope_summary.csv")
    rows: list[dict] = []

    mapping = {
        "V0_8_SIMPLE_CORE": "V0_8_SIMPLE_CORE",
        "V0_8_CORE_PLUS_LOWVOL_5": "V0_8_CORE_PLUS_LOWVOL_5",
        "OLD_POOL_A_CHAMPION": "OLD_POOL_A_FREE_RUN",
        "POOL_B_RECOVERY": "POOL_B_RECOVERY",
    }
    for engine, variant in mapping.items():
        data = lookup_variant(cost, summary, variant)
        if engine == "POOL_B_RECOVERY" and not pool_b_scope.empty:
            pb = pool_b_scope.iloc[0]
            data["raw_return_pct"] = pb.get("return_pct", data["raw_return_pct"])
            data["raw_max_drawdown_pct"] = pb.get("max_drawdown_pct", data["raw_max_drawdown_pct"])
            data["current_cost_adjusted_return_pct"] = "NOT_RECOMPUTED_FOR_CANONICAL_2026_05_29"
            data["current_cost_adjusted_max_drawdown_pct"] = "NOT_RECOMPUTED_FOR_CANONICAL_2026_05_29"
            data["current_cost_drag_pct_points"] = "NOT_AVAILABLE"
        elif engine == "POOL_B_RECOVERY" and not old_sens.empty:
            base = old_sens[(old_sens["engine"] == engine) & (old_sens["cost_bps"] == 0)]
            bps25 = old_sens[(old_sens["engine"] == engine) & (old_sens["cost_bps"] == 25)]
            if not base.empty:
                data["raw_return_pct"] = base.iloc[0].get("total_return_pct", data["raw_return_pct"])
                data["raw_max_drawdown_pct"] = base.iloc[0].get("max_drawdown_pct", data["raw_max_drawdown_pct"])
            if not bps25.empty:
                data["current_cost_adjusted_return_pct"] = bps25.iloc[0].get("total_return_pct", "")
                data["current_cost_adjusted_max_drawdown_pct"] = bps25.iloc[0].get("max_drawdown_pct", "")
                data["current_cost_drag_pct_points"] = abs(numeric(bps25.iloc[0].get("return_loss_vs_base_pct")))

        confidence = ""
        if not engine_summary.empty:
            e = engine_summary[engine_summary["engine"] == engine]
            if not e.empty:
                confidence = e.iloc[0].get("cost_confidence", "")
        if engine == "V0_8_SIMPLE_CORE":
            status = "SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS_UNCHANGED"
            eligibility = "SHADOW_BASELINE_ONLY"
        elif engine == "V0_8_CORE_PLUS_LOWVOL_5":
            status = "CURRENT_RESEARCH_BASELINE_RESEARCH_ONLY_UNCHANGED"
            eligibility = "RESEARCH_ONLY"
        elif engine == "POOL_B_RECOVERY":
            status = "WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS_UNCHANGED"
            eligibility = "SHADOW_OR_TINY_PAPER_ONLY_LABEL_REMAINS_BUT_TINY_PAPER_NOT_APPROVED"
        else:
            status = "REFERENCE_ENGINE_STATUS_UNCHANGED"
            eligibility = "NO_PROMOTION_CHANGE"

        rows.append(
            {
                "engine": engine,
                "raw_return_pct": data.get("raw_return_pct", ""),
                "raw_max_drawdown_pct": data.get("raw_max_drawdown_pct", ""),
                "current_cost_adjusted_return_pct": data.get("current_cost_adjusted_return_pct", ""),
                "current_cost_adjusted_max_drawdown_pct": data.get("current_cost_adjusted_max_drawdown_pct", ""),
                "consolidated_estimated_cost_drag_pct_points": round(float(data.get("current_cost_drag_pct_points", 0)), 2)
                if pd.notna(numeric(data.get("current_cost_drag_pct_points", 0)))
                else data.get("current_cost_drag_pct_points", "NOT_AVAILABLE"),
                "adjusted_return_under_recommended_scenario": data.get("current_cost_adjusted_return_pct", ""),
                "cost_confidence": confidence or ("LOW" if engine.startswith("V0_8") else "MEDIUM"),
                "recommended_scenario": "CONSERVATIVE_HALF_TURNOVER_25BPS_SEPARATED_REVIEW",
                "promotion_status_change": "NO_CHANGE",
                "recommended_promotion_scope": eligibility,
                "tiny_paper_approved": False,
                "final_status": status,
            }
        )
    return pd.DataFrame(rows)


def md_table(df: pd.DataFrame, columns: list[str] | None = None, max_rows: int = 20) -> str:
    if df.empty:
        return "_No rows._"
    view = df[columns] if columns else df
    view = view.head(max_rows).fillna("")
    headers = [str(col) for col in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in view.iterrows():
        values = [str(row[col]).replace("|", "/") for col in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(
    engine_summary: pd.DataFrame,
    router_summary: pd.DataFrame,
    double_count: pd.DataFrame,
    promotion: pd.DataFrame,
) -> str:
    high_risk = double_count[double_count["double_count_risk"] == "HIGH"]["variant"].tolist()
    report = f"""# Consolidated Execution-Style Cost Ledger

Research/cost-ledger audit only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify runtime JSON state, modify live Pool A/Pool B/Low-Vol/router/scanner/executor logic, or change `approved_universe.json`.

## Executive Verdict
Verdict: **CONSOLIDATED_LEDGER_CREATED_WITH_SEPARATED_COST_LAYERS**.

The old v0.8 cost model remains useful as a conservative stress test, but it is not a trade-level execution truth. This ledger separates component trade turnover, Low-Vol rebalance estimates, v0.8 router/allocation estimates, and shadow ledger state. The recommended default remains **CONSERVATIVE_HALF_TURNOVER_25BPS**, but it should be read as **ASSUMPTION_ONLY** until a broker/statutory fee model and a true consolidated order ledger exist.

## What Improved Versus The Old Cost Model
- Component turnover is now separated from router allocation churn.
- Shadow baseline state is marked as shadow allocation, not real execution.
- Low-Vol remains rebalance-level, not trade-level.
- v0.8 router cost is flagged where component and allocation turnover cannot be separated.
- Promotion impact keeps governance statuses unchanged and does not approve tiny paper.

## Where The Old Model May Double-Count
High double-count risk variants: {", ".join(high_risk) if high_risk else "None"}.

The main risk is stacking component turnover and router allocation churn when sleeve curves may already contain embedded friction or when router reallocations would be netted in real execution.

## Cost Confidence By Engine
{md_table(engine_summary, ["engine", "total_turnover_notional", "total_turnover_pct_estimate", "number_of_events", "cost_confidence", "trade_level_data_exists", "turnover_reconstructed"])}

## Router/Allocation Churn
{md_table(router_summary)}

## Double-Count Audit
{md_table(double_count)}

## Promotion Impact
{md_table(promotion)}

## Current Recommended Cost Scenario
Use **CONSERVATIVE_HALF_TURNOVER_25BPS_SEPARATED_REVIEW** as the reporting default. Keep 50 bps and full-turnover scenarios as adverse stress tests, not promotion truth. Broker-specific statutory fees remain **ASSUMPTION_ONLY** because no verified broker cost model was found in this audit.

## Remaining Gaps
- v0.8 Simple Core and Core+LowVol still use approximate component-plus-allocation cost summaries, not a true execution ledger.
- Low-Vol turnover is rebalance-level and remains affected by PIT sector warnings.
- Pool B trade-level cost confidence is high, but Pool B remains research-grade due survivorship/PIT and close-based replay assumptions.
- Embedded friction fields in Pool A and Pool B mean incremental bps stress can still overstate all-in cost.
- No verified broker/statutory fee model was applied.

## Exact Next Task
Build a broker/statutory fee model config and a netted order-intent ledger that can reconcile sleeve-level orders into one portfolio-level execution tape before applying costs.

## No-Production-Mutation Disclaimer
No live trading was enabled. No orders were placed. No broker/execution router was called. No production JSON state, `paper_trades.json`, `master_regime.json`, live strategy logic, or `approved_universe.json` was modified.

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    return report


def write_doc() -> None:
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(
        """# Consolidated Execution Cost Ledger

This dossier records the governance scope for `research/consolidated_execution_cost_ledger.py`.

## Purpose
Create one research-only ledger that separates component turnover, router allocation churn, rebalance turnover, incremental friction, and double-count risk.

## Safety Scope
- No live trading.
- No broker or execution-router calls.
- No mutation of `paper_trades.json`, `master_regime.json`, production JSON state, live strategy logic, or `approved_universe.json`.
- Outputs are research/reporting artifacts only.

## Default Cost Stance
The current recommended scenario is `CONSERVATIVE_HALF_TURNOVER_25BPS_SEPARATED_REVIEW`. It is a conservative reporting assumption, not broker-verified cost truth.

## Governance
- `V0_8_SIMPLE_CORE` remains `SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS`.
- `V0_8_CORE_PLUS_LOWVOL_5` remains research-only because Low-Vol has PIT sector warnings.
- `POOL_B_RECOVERY` remains `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS`.
- Tiny paper is not approved by this ledger.

## Next Step
Build a verified broker/statutory fee configuration and a netted portfolio-level order-intent ledger.
""",
        encoding="utf-8",
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    ledger = build_ledger()
    engine_summary = summarize_engine(ledger)
    router_summary = build_router_summary()
    double_count = build_double_count_audit()
    scenario_matrix = build_scenario_matrix()
    promotion = build_promotion_impact(engine_summary)

    ledger.to_csv(OUT_DIR / "consolidated_execution_cost_ledger.csv", index=False)
    engine_summary.to_csv(OUT_DIR / "consolidated_execution_cost_engine_summary.csv", index=False)
    router_summary.to_csv(OUT_DIR / "consolidated_execution_cost_router_summary.csv", index=False)
    double_count.to_csv(OUT_DIR / "consolidated_execution_cost_double_count_audit.csv", index=False)
    scenario_matrix.to_csv(OUT_DIR / "consolidated_execution_cost_scenario_matrix.csv", index=False)
    promotion.to_csv(OUT_DIR / "consolidated_execution_cost_promotion_impact.csv", index=False)

    report = write_report(engine_summary, router_summary, double_count, promotion)
    (OUT_DIR / "consolidated_execution_cost_report.md").write_text(report, encoding="utf-8")
    write_doc()

    print(f"Wrote consolidated execution cost outputs to {rel(OUT_DIR)}")


if __name__ == "__main__":
    main()
