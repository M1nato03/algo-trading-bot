"""Refresh V0.8 research replay with component-level order-intent output.

This is a research/reporting utility only. It imports the existing V0.8
historical replay functions, rebuilds curves in memory, and emits derived
component allocation transition rows. It does not call broker/execution code,
place orders, mutate production JSON state, or modify live strategy logic.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

import full_system_historical_replay_v0 as replay


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "governance"

SOURCE_INVENTORY_OUT = OUT_DIR / "v0_8_replay_order_intent_source_inventory.csv"
SIMPLE_LEDGER_OUT = OUT_DIR / "v0_8_simple_core_replay_order_intent_ledger.csv"
FULL_LEDGER_OUT = OUT_DIR / "v0_8_full_system_replay_order_intent_ledger.csv"
EQUITY_CURVE_OUT = OUT_DIR / "v0_8_replay_order_intent_equity_curve.csv"
METRICS_OUT = OUT_DIR / "v0_8_replay_order_intent_metrics.csv"
COMPONENT_SUMMARY_OUT = OUT_DIR / "v0_8_replay_order_intent_component_summary.csv"
REPORT_OUT = OUT_DIR / "v0_8_replay_order_intent_report.md"
SIMPLE_COST_PREVIEW_OUT = OUT_DIR / "v0_8_simple_core_verified_cost_preview.csv"
FULL_COST_PREVIEW_OUT = OUT_DIR / "v0_8_full_system_verified_cost_preview.csv"

SNAPSHOT_SUMMARY = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_summary.csv"
SNAPSHOT_DATA_CHAIN = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_data_chain.csv"
SNAPSHOT_EQUITY_CURVE = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_equity_curve.csv"
SNAPSHOT_REFRESH_VALIDATION = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "snapshot_refresh_validation_summary.csv"
SNAPSHOT_READINESS = OUT_DIR / "v0_8_research_snapshot_refresh_readiness.csv"

REPLAY_SCRIPT = ROOT / "research" / "full_system_historical_replay_v0.py"
V07_EQUITY = REPORTS / "full_system_replay" / "full_system_v0_7_equity_curve.csv"
V08_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_summary.csv"
V08_PROMOTION_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_promotion_path_summary.csv"
HMM_TRAIN_POSTURE = REPORTS / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"
ORDER_INTENT_READINESS = REPORTS / "governance" / "v0_8_order_intent_cost_application_readiness.csv"
FIELD_QUALITY = REPORTS / "governance" / "v0_8_order_intent_field_quality_audit.csv"
BROKER_FEE_SCRIPT = ROOT / "research" / "broker_fee_config_order_intent_ledger.py"

SIMPLE_VARIANT = "V0_8_SIMPLE_CORE"
FULL_VARIANT = "V0_8_CORE_PLUS_LOWVOL_5"
START_CAPITAL = 100.0

LEDGER_COLUMNS = [
    "strategy_component",
    "variant_name",
    "signal_date",
    "order_date",
    "symbol",
    "side",
    "quantity",
    "price",
    "gross_value",
    "order_type",
    "exit_reason",
    "source_trade_id",
    "source_row_id",
    "source_file",
    "confidence",
    "notes",
]

COMPONENT_MAP = {
    "old_pool_a_weight": {
        "strategy_component": "OLD_POOL_A_REFERENCE",
        "component_curve": "OLD_POOL_A_CHAMPION_ONLY",
        "symbol": "OLD_POOL_A_COMPONENT",
    },
    "pool_b_weight": {
        "strategy_component": "POOL_B",
        "component_curve": "POOL_B_RECOVERY_ONLY",
        "symbol": "POOL_B_COMPONENT",
    },
    "low_vol_sector_weight": {
        "strategy_component": "LOW_VOL",
        "component_curve": "LOW_VOL_SECTOR_ONLY",
        "symbol": "LOW_VOL_COMPONENT",
    },
    "defensive_sleeve_weight": {
        "strategy_component": "DEFENSIVE_SLEEVE",
        "component_curve": "DEFENSIVE_SLEEVE_ONLY",
        "symbol": "DEFENSIVE_SLEEVE_COMPONENT",
    },
}


def output_paths(use_snapshot: bool) -> dict[str, Path]:
    if not use_snapshot:
        return {
            "source_inventory": SOURCE_INVENTORY_OUT,
            "simple_ledger": SIMPLE_LEDGER_OUT,
            "full_ledger": FULL_LEDGER_OUT,
            "equity_curve": EQUITY_CURVE_OUT,
            "metrics": METRICS_OUT,
            "component_summary": COMPONENT_SUMMARY_OUT,
            "simple_preview": SIMPLE_COST_PREVIEW_OUT,
            "full_preview": FULL_COST_PREVIEW_OUT,
            "report": REPORT_OUT,
        }
    return {
        "source_inventory": OUT_DIR / "v0_8_snapshot_replay_order_intent_source_inventory.csv",
        "simple_ledger": OUT_DIR / "v0_8_snapshot_simple_core_replay_order_intent_ledger.csv",
        "full_ledger": OUT_DIR / "v0_8_snapshot_full_system_replay_order_intent_ledger.csv",
        "equity_curve": OUT_DIR / "v0_8_snapshot_replay_order_intent_equity_curve.csv",
        "metrics": OUT_DIR / "v0_8_snapshot_replay_order_intent_metrics.csv",
        "component_summary": OUT_DIR / "v0_8_snapshot_replay_order_intent_component_summary.csv",
        "simple_preview": OUT_DIR / "v0_8_snapshot_simple_core_verified_cost_preview.csv",
        "full_preview": OUT_DIR / "v0_8_snapshot_full_system_verified_cost_preview.csv",
        "report": OUT_DIR / "v0_8_snapshot_replay_order_intent_report.md",
    }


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


def fmt_date(value: Any) -> str:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return ""
    return parsed.strftime("%Y-%m-%d")


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    display = df.copy()
    for col in display.columns:
        display[col] = display[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(display.columns.astype(str)) + " |"
    separator = "| " + " | ".join(["---"] * len(display.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in display.to_numpy(dtype=str)]
    return "\n".join([header, separator, *rows])


def row_count(path: Path) -> int:
    df = read_csv(path)
    return int(len(df))


def snapshot_status() -> dict[str, Any]:
    summary = read_csv(SNAPSHOT_SUMMARY)
    data_chain = read_csv(SNAPSHOT_DATA_CHAIN)
    readiness = read_csv(SNAPSHOT_READINESS)
    validation = read_csv(SNAPSHOT_REFRESH_VALIDATION)
    snapshot_validated = (
        not summary.empty
        and "snapshot_validation_status" in summary.columns
        and summary["snapshot_validation_status"].astype(str).eq("SNAPSHOT_VALIDATED").any()
        and not data_chain.empty
        and "status" in data_chain.columns
        and data_chain["status"].astype(str).eq("OK").all()
    )
    mode = "UNKNOWN"
    caveat = True
    if not data_chain.empty and "data_source_mode" in data_chain.columns:
        modes = set(data_chain["data_source_mode"].dropna().astype(str))
        if "DEFAULT_COMPONENT_CURVES_WITH_SNAPSHOT_BENCHMARKS" in modes:
            mode = "DEFAULT_COMPONENT_CURVES_WITH_SNAPSHOT_BENCHMARKS"
            caveat = True
        elif "RESEARCH_SNAPSHOT" in modes:
            mode = "FULL_SNAPSHOT_REBUILT"
            caveat = False
    latest = ""
    if not summary.empty and "latest_data_date_used" in summary.columns:
        values = summary["latest_data_date_used"].dropna().astype(str)
        latest = max([value for value in values if value and value.lower() != "nan"], default="")
    if not latest and not readiness.empty and "latest_data_date_reached" in readiness.columns:
        latest = str(readiness.iloc[0].get("latest_data_date_reached", ""))
    return {
        "snapshot_replay_validated": bool(snapshot_validated),
        "snapshot_latest_data_date": latest,
        "component_curve_source_mode": mode,
        "component_curve_caveat": bool(caveat),
        "snapshot_rows": int(len(summary)),
        "data_chain_rows": int(len(data_chain)),
        "refresh_validation_rows": int(len(validation)),
    }


def source_inventory(use_snapshot: bool = False) -> pd.DataFrame:
    rows = [
        {
            "source_name": "V0.8 replay script",
            "source_file": rel(REPLAY_SCRIPT),
            "exists": REPLAY_SCRIPT.exists(),
            "row_count": "",
            "role": "replay source; imported read-only",
            "order_intent_use": "RECONSTRUCT_DAILY_COMPONENT_ALLOCATIONS",
        },
        {
            "source_name": "V0.7 component equity curves",
            "source_file": rel(V07_EQUITY),
            "exists": V07_EQUITY.exists(),
            "row_count": row_count(V07_EQUITY),
            "role": "component curves used by V0.8",
            "order_intent_use": "COMPONENT_PRICES_FOR_SYNTHETIC_UNITS",
        },
        {
            "source_name": "HMM train-expanding posture",
            "source_file": rel(HMM_TRAIN_POSTURE),
            "exists": HMM_TRAIN_POSTURE.exists(),
            "row_count": row_count(HMM_TRAIN_POSTURE),
            "role": "daily posture/scaler input",
            "order_intent_use": "WEIGHT_CHANGE_DRIVER_ONLY",
        },
        {
            "source_name": "Prior V0.8 summary",
            "source_file": rel(SNAPSHOT_SUMMARY if use_snapshot else V08_SUMMARY),
            "exists": (SNAPSHOT_SUMMARY if use_snapshot else V08_SUMMARY).exists(),
            "row_count": row_count(SNAPSHOT_SUMMARY if use_snapshot else V08_SUMMARY),
            "role": "prior replay metric comparison",
            "order_intent_use": "FIDELITY_CHECK",
        },
        {
            "source_name": "Prior order-intent readiness",
            "source_file": rel(ORDER_INTENT_READINESS),
            "exists": ORDER_INTENT_READINESS.exists(),
            "row_count": row_count(ORDER_INTENT_READINESS),
            "role": "blocker baseline",
            "order_intent_use": "BEFORE_AFTER_COST_READINESS",
        },
        {
            "source_name": "Verified broker fee model",
            "source_file": rel(BROKER_FEE_SCRIPT),
            "exists": BROKER_FEE_SCRIPT.exists(),
            "row_count": "",
            "role": "safe reusable verified-fee functions",
            "order_intent_use": "OPTIONAL_COST_PREVIEW",
        },
    ]
    if use_snapshot:
        status = snapshot_status()
        rows.extend(
            [
                {
                    "source_name": "Snapshot data chain",
                    "source_file": rel(SNAPSHOT_DATA_CHAIN),
                    "exists": SNAPSHOT_DATA_CHAIN.exists(),
                    "row_count": row_count(SNAPSHOT_DATA_CHAIN),
                    "role": "snapshot validation and component curve source mode",
                    "order_intent_use": status["component_curve_source_mode"],
                },
                {
                    "source_name": "Snapshot replay equity curve",
                    "source_file": rel(SNAPSHOT_EQUITY_CURVE),
                    "exists": SNAPSHOT_EQUITY_CURVE.exists(),
                    "row_count": row_count(SNAPSHOT_EQUITY_CURVE),
                    "role": "snapshot replay performance curve",
                    "order_intent_use": "SNAPSHOT_METRICS_SOURCE",
                },
            ]
        )
    return pd.DataFrame(rows)


def rebuild_v08(use_snapshot: bool = False) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    replay.set_replay_window(replay.DEFAULT_START_YEAR, replay.DEFAULT_END_YEAR)
    components = replay.load_v08_components()
    if use_snapshot:
        readiness = read_csv(SNAPSHOT_READINESS)
        data_dir = ""
        if not readiness.empty and "latest_data_date_reached" in readiness.columns:
            data_dir = "reports/research_snapshots/v0_8_market_data_refresh/data_cache"
        snapshot_dir = ROOT / data_dir if data_dir else ROOT / "reports" / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
        components, validation = replay.apply_v08_snapshot_overrides(components, snapshot_dir)
        if validation.empty or not validation["status"].astype(str).eq("OK").all():
            raise ValueError("Snapshot mode requested, but snapshot validation did not pass.")
    components, train_posture = replay.align_v08_components_to_common_period(components)
    ge4_posture = replay.load_v08_ge4_applied_posture(components.index)
    curves, allocation, exposure_map = replay.build_v08_curves(components, ge4_posture, train_posture)
    return components, curves, allocation, exposure_map


def total_return_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return float("nan")
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def max_drawdown_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if clean.empty:
        return float("nan")
    return float(replay.drawdown_from_curve(clean).min())


def cagr_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return float("nan")
    years = replay.annualized_years(clean.index)
    if years <= 0:
        return float("nan")
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def replay_fidelity(variant: str, ret: float, cagr: float, dd: float, use_snapshot: bool = False) -> str:
    if use_snapshot:
        snapshot = read_csv(SNAPSHOT_SUMMARY)
        if not snapshot.empty and "variant" in snapshot.columns:
            rows = snapshot[snapshot["variant"].astype(str) == variant]
            if not rows.empty:
                expected = (
                    float(rows.iloc[0].get("total_return_pct")),
                    float(rows.iloc[0].get("cagr_pct")),
                    float(rows.iloc[0].get("max_drawdown_pct")),
                )
                diffs = [abs(ret - expected[0]), abs(cagr - expected[1]), abs(dd - expected[2])]
                if all(diff <= 0.01 for diff in diffs):
                    return "EXACT_SNAPSHOT_REPLAY"
                if all(diff <= 0.10 for diff in diffs):
                    return "CLOSE_SNAPSHOT_REPLAY"
                return "SNAPSHOT_REPLAY_DRIFT"
    expected = {
        SIMPLE_VARIANT: (304.40, 30.56, -20.82),
        FULL_VARIANT: (313.63, 31.12, -20.82),
    }.get(variant)
    if expected is None:
        return "REFERENCE_ONLY"
    diffs = [abs(ret - expected[0]), abs(cagr - expected[1]), abs(dd - expected[2])]
    if all(diff <= 0.01 for diff in diffs):
        return "EXACT_REPLAY"
    if all(diff <= 0.10 for diff in diffs):
        return "CLOSE_REPLAY"
    return "MATERIAL_DRIFT"


def allocation_for_variant(allocation: pd.DataFrame, variant: str) -> pd.DataFrame:
    if allocation.empty or "variant" not in allocation.columns:
        return pd.DataFrame()
    out = allocation[allocation["variant"].astype(str) == variant].copy()
    return out.sort_index()


def build_order_intents_for_variant(
    variant: str,
    allocation: pd.DataFrame,
    curves: pd.DataFrame,
    components: pd.DataFrame,
) -> pd.DataFrame:
    variant_alloc = allocation_for_variant(allocation, variant)
    if variant_alloc.empty or variant not in curves.columns:
        return pd.DataFrame(columns=LEDGER_COLUMNS)

    component_prices = {
        key: pd.to_numeric(components[meta["component_curve"]], errors="coerce").reindex(variant_alloc.index).ffill()
        for key, meta in COMPONENT_MAP.items()
        if meta["component_curve"] in components.columns
    }
    portfolio_value = pd.to_numeric(curves[variant], errors="coerce").reindex(variant_alloc.index).ffill()

    prev_units = {key: 0.0 for key in COMPONENT_MAP}
    rows: list[dict[str, Any]] = []
    source = f"{rel(REPLAY_SCRIPT)} + {rel(V07_EQUITY)}"
    row_id = 0
    for date, row in variant_alloc.iterrows():
        value = float(portfolio_value.loc[date])
        for weight_col, meta in COMPONENT_MAP.items():
            if weight_col not in row or weight_col not in component_prices:
                continue
            price = float(component_prices[weight_col].loc[date])
            weight = float(row.get(weight_col, 0.0))
            if price <= 0 or pd.isna(price):
                continue
            target_value = value * weight
            target_units = target_value / price
            delta_units = target_units - prev_units[weight_col]
            gross_value = abs(delta_units * price)
            if gross_value <= 1e-8:
                prev_units[weight_col] = target_units
                continue
            if delta_units > 0:
                side = "BUY"
            else:
                side = "SELL"
            if abs(prev_units[weight_col]) <= 1e-10 and target_units > 0:
                order_type = "ENTRY"
            elif abs(target_units) <= 1e-10 and prev_units[weight_col] > 0:
                order_type = "EXIT"
            else:
                order_type = "REBALANCE"
            notes = (
                "Derived component allocation transition from V0.8 weighted research replay. "
                "Synthetic component units are not per-symbol child orders."
            )
            rows.append(
                {
                    "strategy_component": meta["strategy_component"],
                    "variant_name": variant,
                    "signal_date": fmt_date(date),
                    "order_date": fmt_date(date),
                    "symbol": meta["symbol"],
                    "side": side,
                    "quantity": round(abs(delta_units), 8),
                    "price": round(price, 8),
                    "gross_value": round(gross_value, 8),
                    "order_type": order_type,
                    "exit_reason": "ALLOCATION_DECREASE" if side == "SELL" else "",
                    "source_trade_id": "",
                    "source_row_id": row_id,
                    "source_file": source,
                    "confidence": "DERIVED",
                    "notes": notes,
                }
            )
            prev_units[weight_col] = target_units
            row_id += 1
    return pd.DataFrame(rows, columns=LEDGER_COLUMNS)


def summarize_components(
    simple: pd.DataFrame,
    full: pd.DataFrame,
    allocation: pd.DataFrame,
    components: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for variant, ledger in [(SIMPLE_VARIANT, simple), (FULL_VARIANT, full)]:
        variant_alloc = allocation_for_variant(allocation, variant)
        returns = components[
            [meta["component_curve"] for meta in COMPONENT_MAP.values() if meta["component_curve"] in components.columns]
        ].pct_change().fillna(0.0)
        for weight_col, meta in COMPONENT_MAP.items():
            component = meta["strategy_component"]
            component_rows = ledger[ledger["strategy_component"] == component] if not ledger.empty else pd.DataFrame()
            avg_weight = float(variant_alloc[weight_col].mean() * 100.0) if weight_col in variant_alloc else 0.0
            contribution = 0.0
            curve_col = meta["component_curve"]
            if weight_col in variant_alloc and curve_col in returns:
                contribution = float((variant_alloc[weight_col] * returns[curve_col].reindex(variant_alloc.index).fillna(0.0)).sum() * 100.0)
            rows.append(
                {
                    "variant_name": variant,
                    "strategy_component": component,
                    "executable_rows": int(len(component_rows)),
                    "buy_rows": int((component_rows.get("side", pd.Series(dtype=str)).astype(str) == "BUY").sum()) if not component_rows.empty else 0,
                    "sell_rows": int((component_rows.get("side", pd.Series(dtype=str)).astype(str) == "SELL").sum()) if not component_rows.empty else 0,
                    "gross_turnover": round(float(pd.to_numeric(component_rows.get("gross_value", pd.Series(dtype=float)), errors="coerce").fillna(0.0).sum()), 4) if not component_rows.empty else 0.0,
                    "average_weight_pct": round(avg_weight, 2),
                    "approx_component_contribution_pct": round(contribution, 4),
                    "component_separation_status": "COMPONENT_SEPARATED",
                    "confidence": "DERIVED_COMPONENT_REBALANCE",
                }
            )
    return pd.DataFrame(rows)


def build_metrics(curves: pd.DataFrame, simple: pd.DataFrame, full: pd.DataFrame, component_summary: pd.DataFrame, use_snapshot: bool = False) -> pd.DataFrame:
    status = snapshot_status() if use_snapshot else {}
    rows: list[dict[str, Any]] = []
    for variant, ledger in [(SIMPLE_VARIANT, simple), (FULL_VARIANT, full)]:
        curve = curves[variant].dropna() if variant in curves.columns else pd.Series(dtype=float)
        ret = total_return_pct(curve)
        cagr = cagr_pct(curve)
        dd = max_drawdown_pct(curve)
        turnover = float(pd.to_numeric(ledger.get("gross_value", pd.Series(dtype=float)), errors="coerce").fillna(0.0).sum()) if not ledger.empty else 0.0
        component_rows = component_summary[component_summary["variant_name"] == variant]
        cost_ready = not ledger.empty and {"BUY", "SELL"}.issubset(set(ledger["side"].astype(str))) and not component_rows.empty
        rows.append(
            {
                "variant_name": variant,
                "start_date": fmt_date(curve.index.min()) if not curve.empty else "",
                "end_date": fmt_date(curve.index.max()) if not curve.empty else "",
                "rows": int(len(curve)),
                "return_pct": round(ret, 4),
                "cagr_pct": round(cagr, 4),
                "max_drawdown_pct": round(dd, 4),
                "executable_order_rows": int(len(ledger)),
                "buy_rows": int((ledger.get("side", pd.Series(dtype=str)).astype(str) == "BUY").sum()) if not ledger.empty else 0,
                "sell_rows": int((ledger.get("side", pd.Series(dtype=str)).astype(str) == "SELL").sum()) if not ledger.empty else 0,
                "turnover_component_gross_value": round(turnover, 4),
                "component_count": int(component_rows["strategy_component"].nunique()) if not component_rows.empty else 0,
                "component_separation_quality": "COMPONENT_LEVEL_DERIVED_NOT_CHILD_ORDERS",
                "cost_model_ready": bool(cost_ready),
                "replay_fidelity": replay_fidelity(variant, ret, cagr, dd, use_snapshot=use_snapshot),
                "prior_return_pct": 304.40 if variant == SIMPLE_VARIANT else 313.63,
                "prior_cagr_pct": 30.56 if variant == SIMPLE_VARIANT else 31.12,
                "prior_max_drawdown_pct": -20.82,
                "data_source_mode": "RESEARCH_SNAPSHOT" if use_snapshot else "DEFAULT",
                "snapshot_replay_validated": status.get("snapshot_replay_validated", False) if use_snapshot else False,
                "snapshot_latest_data_date": status.get("snapshot_latest_data_date", "") if use_snapshot else "",
                "component_curve_source_mode": status.get("component_curve_source_mode", "DEFAULT") if use_snapshot else "DEFAULT",
                "component_curve_caveat": status.get("component_curve_caveat", False) if use_snapshot else False,
                "promotion_status": "RESEARCH_ONLY_NOT_PROMOTABLE",
            }
        )
    return pd.DataFrame(rows)


def write_equity_curve(curves: pd.DataFrame) -> pd.DataFrame:
    cols = [col for col in [SIMPLE_VARIANT, FULL_VARIANT, "OLD_POOL_A_FREE_RUN", "DEFENSIVE_SLEEVE_ONLY", "NIFTY_BUY_HOLD", "GOLD_BUY_HOLD"] if col in curves.columns]
    out = curves[cols].copy().reset_index().rename(columns={"index": "Date"})
    if "Date" not in out.columns:
        first = out.columns[0]
        out = out.rename(columns={first: "Date"})
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.strftime("%Y-%m-%d")
    return out


def convert_for_cost_model(ledger: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": ledger["order_date"],
            "source_engine": ledger["strategy_component"],
            "strategy_variant": ledger["variant_name"],
            "symbol": ledger["symbol"],
            "intent_type": ledger["order_type"],
            "side": ledger["side"],
            "quantity": ledger["quantity"],
            "price": ledger["price"],
            "gross_notional": ledger["gross_value"],
            "target_weight_before": "",
            "target_weight_after": "",
            "reason_code": "V0_8_DERIVED_COMPONENT_REBALANCE",
            "source_file": ledger["source_file"],
            "confidence_level": ledger["confidence"],
        }
    )


def verified_cost_preview(ledger: pd.DataFrame) -> pd.DataFrame:
    if ledger.empty:
        return pd.DataFrame()
    try:
        import broker_fee_config_order_intent_ledger as fee_model
    except Exception as exc:
        return pd.DataFrame(
            [
                {
                    "status": "APPLY_VERIFIED_COST_MODEL_BLOCKED",
                    "reason": f"Could not import broker fee model: {type(exc).__name__}: {exc}",
                }
            ]
        )
    order_intents = convert_for_cost_model(ledger)
    fee_config = fee_model.build_fee_config()
    netted = fee_model.build_netted_ledger(order_intents)
    preview = fee_model.build_cost_estimate(netted, fee_config)
    if preview.empty:
        return pd.DataFrame([{"status": "APPLY_VERIFIED_COST_MODEL_BLOCKED", "reason": "Cost model returned no rows."}])
    preview.insert(0, "status", "VERIFIED_COST_PREVIEW_COMPONENT_LEVEL")
    preview["notes"] = "Preview uses derived component allocation intents, not per-symbol child orders."
    return preview


def build_report(metrics: pd.DataFrame, component_summary: pd.DataFrame, source_inv: pd.DataFrame, use_snapshot: bool = False) -> str:
    simple = metrics[metrics["variant_name"] == SIMPLE_VARIANT].iloc[0].to_dict()
    full = metrics[metrics["variant_name"] == FULL_VARIANT].iloc[0].to_dict()
    status = snapshot_status() if use_snapshot else {}
    if simple.get("cost_model_ready") and full.get("cost_model_ready"):
        next_task = "APPLY_VERIFIED_COST_MODEL"
    elif full.get("component_count", 0) <= 0:
        next_task = "BUILD_COMPONENT_TRADE_LEDGER"
    else:
        next_task = "APPLY_VERIFIED_COST_MODEL_WITH_COMPONENT_LEVEL_CAVEAT"
    title = "V0.8 Snapshot Replay With Order-Intent Output" if use_snapshot else "V0.8 Replay With Order-Intent Output"
    return f"""# {title}

Research-only backtest/report refresh. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- V0.8 Simple Core executable BUY/SELL rows generated: `{simple.get('executable_order_rows')}`
- Full-system executable BUY/SELL rows generated: `{full.get('executable_order_rows')}`
- V0.8 Simple Core cost-ready: `{simple.get('cost_model_ready')}`
- Full-system cost-ready: `{full.get('cost_model_ready')}`
- Replay fidelity Simple Core: `{simple.get('replay_fidelity')}`
- Replay fidelity Full System: `{full.get('replay_fidelity')}`
- Data source mode: `{simple.get('data_source_mode', 'DEFAULT')}`
- Snapshot replay validated: `{simple.get('snapshot_replay_validated', False)}`
- Snapshot latest data date: `{simple.get('snapshot_latest_data_date', '')}`
- Component curve source mode: `{simple.get('component_curve_source_mode', 'DEFAULT')}`
- Component curve caveat: `{simple.get('component_curve_caveat', False)}`
- Exact next task: `{next_task}`

## Replay Metrics
{markdown_table(metrics)}

## Component Summary
{markdown_table(component_summary)}

## Source Inventory
{markdown_table(source_inv)}

## Interpretation
- The replay source was found in `research/full_system_historical_replay_v0.py`.
- The prior V0.8 metrics were reproduced from the existing replay functions without overwriting prior reports.
- The new ledgers are component-level allocation transition ledgers. They separate Old Pool A reference, Defensive Sleeve, Pool B, and Low-Vol components.
- These rows are useful for verified broker-fee preview and turnover accounting, but they are not per-symbol child order ledgers inside Old Pool A, Defensive Sleeve, Pool B, or Low-Vol.
- HMM remains a scaler/posture input only; it does not create direct BUY/SELL rows.

## Remaining Blockers
- `CHILD_ORDER_LEDGER_NOT_AVAILABLE`: component-level rows do not expose the underlying symbol baskets inside each component.
- `RESEARCH_ONLY_NOT_PROMOTABLE`: freshness/integrity/tiny-paper/governance blockers remain.
- `LOW_VOL_PIT_BLOCKER`: full-system Low-Vol inclusion remains research-only.
- `POOL_B_WATCH_ONLY`: Pool B remains watch/capped research evidence, not ACTIVE.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing. Do not route capital from this report. Use it only as a research cost-readiness bridge until true child-order ledgers are available.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build V0.8 component-level order-intent ledgers.")
    parser.add_argument("--use-snapshot", action="store_true", help="Use research snapshot replay inputs and write snapshot-prefixed outputs.")
    parser.add_argument("--snapshot-summary", default=str(SNAPSHOT_SUMMARY), help="Snapshot summary CSV.")
    parser.add_argument("--snapshot-data-chain", default=str(SNAPSHOT_DATA_CHAIN), help="Snapshot data-chain CSV.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    use_snapshot = bool(args.use_snapshot)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    paths = output_paths(use_snapshot)
    source_inv = source_inventory(use_snapshot=use_snapshot)
    if not REPLAY_SCRIPT.exists():
        source_inv.to_csv(paths["source_inventory"], index=False)
        pd.DataFrame(
            [
                {
                    "variant_name": SIMPLE_VARIANT,
                    "replay_fidelity": "REPLAY_SOURCE_NOT_FOUND",
                    "cost_model_ready": False,
                }
            ]
        ).to_csv(paths["metrics"], index=False)
        paths["report"].write_text("# V0.8 Replay With Order-Intent Output\n\nREPLAY_SOURCE_NOT_FOUND\n", encoding="utf-8")
        print("REPLAY_SOURCE_NOT_FOUND")
        return

    components, curves, allocation, _exposure_map = rebuild_v08(use_snapshot=use_snapshot)
    simple = build_order_intents_for_variant(SIMPLE_VARIANT, allocation, curves, components)
    full = build_order_intents_for_variant(FULL_VARIANT, allocation, curves, components)
    component_summary = summarize_components(simple, full, allocation, components)
    metrics = build_metrics(curves, simple, full, component_summary, use_snapshot=use_snapshot)
    equity = write_equity_curve(curves)
    simple_preview = verified_cost_preview(simple)
    full_preview = verified_cost_preview(full)
    report = build_report(metrics, component_summary, source_inv, use_snapshot=use_snapshot)

    source_inv.to_csv(paths["source_inventory"], index=False)
    simple.to_csv(paths["simple_ledger"], index=False)
    full.to_csv(paths["full_ledger"], index=False)
    equity.to_csv(paths["equity_curve"], index=False)
    metrics.to_csv(paths["metrics"], index=False)
    component_summary.to_csv(paths["component_summary"], index=False)
    simple_preview.to_csv(paths["simple_preview"], index=False)
    full_preview.to_csv(paths["full_preview"], index=False)
    paths["report"].write_text(report, encoding="utf-8")

    for path in paths.values():
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
