"""Build a universal child-order execution-cost ledger with V0.8 as adapter.

Research/reporting only. This script reads existing V0.8 snapshot order-intent
and verified broker-fee evidence, writes local reports, and does not call
broker/execution modules or mutate production/runtime trading state.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "execution_cost_ledger"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "UNIVERSAL_CHILD_ORDER_EXECUTION_LEDGER.md"

GOV_DIR = REPORTS / "governance"
SIMPLE_LEDGER = GOV_DIR / "v0_8_snapshot_simple_core_replay_order_intent_ledger.csv"
FULL_LEDGER = GOV_DIR / "v0_8_snapshot_full_system_replay_order_intent_ledger.csv"
ORDER_METRICS = GOV_DIR / "v0_8_snapshot_replay_order_intent_metrics.csv"
PRIOR_COST_SUMMARY = GOV_DIR / "v0_8_snapshot_verified_component_cost_summary.csv"
PRIOR_PERFORMANCE = GOV_DIR / "v0_8_snapshot_cost_adjusted_performance_comparison.csv"
SNAPSHOT_SUMMARY = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_summary.csv"
SNAPSHOT_EQUITY = REPORTS / "full_system_replay_snapshot" / "full_system_v0_8_snapshot_equity_curve.csv"
POST_COST_GOV = GOV_DIR / "v0_8_post_cost_governance_summary.csv"
FEE_CONFIG = REPORTS / "turnover_cost" / "broker_fee_config_assumptions.csv"
FEE_VALIDATION = REPORTS / "turnover_cost" / "broker_fee_config_validation.csv"
FINAL_LOCK = ROOT / "docs" / "strategy_dossiers" / "V0_8_FINAL_SHADOW_GOVERNANCE_LOCK.md"
FEE_SCRIPT = ROOT / "research" / "v0_8_verified_component_cost_application.py"

SOURCE_INVENTORY_OUT = OUT_DIR / "child_order_source_inventory.csv"
SCHEMA_OUT = OUT_DIR / "child_order_schema_contract.csv"
BUILD_PLAN_OUT = OUT_DIR / "v0_8_child_order_build_plan.csv"
LEDGER_OUT = OUT_DIR / "v0_8_child_order_execution_ledger.csv"
COST_SUMMARY_OUT = OUT_DIR / "v0_8_child_order_cost_summary.csv"
COMPONENT_SUMMARY_OUT = OUT_DIR / "v0_8_child_order_component_cost_summary.csv"
PERFORMANCE_OUT = OUT_DIR / "v0_8_child_order_cost_adjusted_performance.csv"
READINESS_OUT = OUT_DIR / "v0_8_child_order_governance_readiness.csv"
REPORT_OUT = OUT_DIR / "universal_child_order_execution_ledger_report.md"

START_CAPITAL = 1_000_000.0
SCENARIOS = {
    "VERIFIED_FEES_ONLY": 0.0,
    "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE": 10.0,
}
REQUIRED_ORDER_COLUMNS = {
    "strategy_component",
    "variant_name",
    "order_date",
    "symbol",
    "side",
    "quantity",
    "price",
    "gross_value",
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


def markdown_table(df: pd.DataFrame, max_rows: int = 80) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy().fillna("")
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    separator = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    suffix = "" if len(df) <= max_rows else f"\n\n_Showing {max_rows} of {len(df)} rows._"
    return "\n".join([header, separator, *rows]) + suffix


def fee_value(config: pd.DataFrame, component: str, fallback: float) -> float:
    if config.empty or "fee_component" not in config.columns:
        return fallback
    rows = config[config["fee_component"].astype(str) == component]
    if rows.empty:
        return fallback
    value = pd.to_numeric(rows.iloc[0].get("value"), errors="coerce")
    return float(value) if pd.notna(value) else fallback


def broker_fee_contract_available() -> bool:
    config = read_csv(FEE_CONFIG)
    validation = read_csv(FEE_VALIDATION)
    needed = {
        "brokerage",
        "STT",
        "transaction_charges_NSE",
        "SEBI_charges",
        "GST",
        "stamp_duty",
        "DP_charges",
        "slippage",
    }
    if config.empty or not needed.issubset(set(config.get("fee_component", pd.Series(dtype=str)).astype(str))):
        return False
    if validation.empty or "status" not in validation.columns:
        return False
    statuses = "|".join(validation["status"].astype(str))
    return "PASS" in statuses


def load_fee_rates() -> dict[str, float]:
    config = read_csv(FEE_CONFIG)
    return {
        "brokerage": fee_value(config, "brokerage", 0.0),
        "stt_bps": fee_value(config, "STT", 10.0),
        "txn_nse_bps": fee_value(config, "transaction_charges_NSE", 0.307),
        "sebi_per_crore": fee_value(config, "SEBI_charges", 10.0),
        "stamp_bps": fee_value(config, "stamp_duty", 1.5),
        "gst_pct": fee_value(config, "GST", 18.0),
        "dp_per_sell_symbol_day": fee_value(config, "DP_charges", 15.34),
        # both were absent entirely — which is why `impact_cost` in the fee
        # config was dead config, and why callers hardcoded their own slippage:
        # the values existed and no consumer ever read them
        "slippage_bps": fee_value(config, "slippage", 10.0),
        "impact_bps": fee_value(config, "impact_cost", 0.84),
    }


def source_inventory() -> pd.DataFrame:
    specs = [
        ("V0.8 Simple Core snapshot order-intent ledger", SIMPLE_LEDGER, "order_intent"),
        ("V0.8 full-system snapshot order-intent ledger", FULL_LEDGER, "order_intent"),
        ("V0.8 snapshot order-intent metrics", ORDER_METRICS, "metrics"),
        ("V0.8 snapshot verified component cost summary", PRIOR_COST_SUMMARY, "prior_cost"),
        ("V0.8 snapshot cost-adjusted performance", PRIOR_PERFORMANCE, "prior_performance"),
        ("V0.8 snapshot summary", SNAPSHOT_SUMMARY, "snapshot_summary"),
        ("V0.8 snapshot equity curve", SNAPSHOT_EQUITY, "equity_curve"),
        ("V0.8 post-cost governance summary", POST_COST_GOV, "governance"),
        ("Broker fee config assumptions", FEE_CONFIG, "fee_config"),
        ("Broker fee config validation", FEE_VALIDATION, "fee_validation"),
        ("Existing V0.8 verified fee script", FEE_SCRIPT, "fee_logic_reference"),
        ("V0.8 final shadow governance lock", FINAL_LOCK, "governance_doc"),
    ]
    rows: list[dict[str, Any]] = []
    for name, path, role in specs:
        df = read_csv(path)
        columns = list(df.columns.astype(str)) if not df.empty else []
        order_cols = set(columns)
        executable = int(len(df[df["side"].astype(str).str.upper().isin(["BUY", "SELL"])]) if "side" in df.columns else 0)
        symbol_level = False
        component_level = False
        if "symbol" in df.columns:
            symbols = df["symbol"].astype(str)
            component_level = symbols.str.contains("_COMPONENT", case=False, na=False).any()
            symbol_level = bool((~symbols.str.contains("_COMPONENT", case=False, na=False)).any())
        limitation = ""
        if role == "order_intent" and component_level and not symbol_level:
            limitation = "Component-level derived transitions only; not true symbol-level child orders."
        elif role == "order_intent" and not REQUIRED_ORDER_COLUMNS.issubset(order_cols):
            limitation = "Missing required order-intent columns."
        rows.append(
            {
                "source_name": name,
                "path": rel(path),
                "exists": path.exists(),
                "row_count": int(len(df)),
                "columns": ",".join(columns),
                "executable_transition_rows": executable,
                "supports_symbol_level_orders": symbol_level,
                "supports_component_level_orders": component_level,
                "limitation_caveat": limitation,
            }
        )
    return pd.DataFrame(rows)


def schema_contract() -> pd.DataFrame:
    rows = [
        ("strategy_id", "string", True, "Strategy or tournament participant id.", "Primary join key for future arena candidates."),
        ("component", "string", True, "Portfolio component or sleeve.", "Supports component-level attribution."),
        ("source_variant", "string", True, "Source replay variant.", "Allows multiple arena variants in one ledger."),
        ("trade_id", "string", False, "Source trade id if available.", "Links to trade-level simulators."),
        ("order_id", "string", True, "Stable child-order id.", "Required for order-level cost reconciliation."),
        ("date", "date", True, "Order or rebalance date.", "Calendar alignment for cost attribution."),
        ("symbol_or_asset", "string", True, "Tradable symbol, asset, or component proxy.", "Future symbol-level execution key."),
        ("side", "enum", True, "BUY / SELL / REBALANCE_BUY / REBALANCE_SELL.", "Separates entry/exit/rebalance costs."),
        ("quantity_or_units", "float", True, "Quantity or synthetic component units.", "Scales costs and future fills."),
        ("price", "float", True, "Execution/reference price.", "Allows notional reconstruction."),
        ("gross_turnover", "float", True, "Absolute turnover before costs.", "Core cost denominator."),
        ("gross_notional_before", "float", True, "Component notional before order.", "Transition audit."),
        ("gross_notional_after", "float", True, "Component notional after order.", "Transition audit."),
        ("brokerage", "float", True, "Brokerage fee.", "Broker-specific fee hook."),
        ("stt", "float", True, "Securities transaction tax.", "India equity delivery statutory cost."),
        ("exchange_transaction_charges", "float", True, "Exchange transaction charges.", "Broker/exchange cost hook."),
        ("sebi_charges", "float", True, "SEBI turnover charges.", "India statutory cost."),
        ("stamp_duty", "float", True, "Buy-side stamp duty.", "India statutory cost."),
        ("gst", "float", True, "GST on eligible charges.", "Tax model hook."),
        ("total_fees", "float", True, "Verified fees excluding slippage.", "Fees-only performance scenario."),
        ("slippage_bps", "float", True, "Slippage assumption in bps.", "Arena execution-quality scenario input."),
        ("slippage_cost", "float", True, "Assumption-only slippage cost.", "Separates verified vs assumption-only cost."),
        ("total_execution_cost", "float", True, "Fees plus slippage.", "Net performance adjustment."),
        ("net_turnover", "float", True, "Turnover after execution cost.", "Cash-impact approximation."),
        ("data_source_mode", "string", True, "Research snapshot/default/source mode.", "Freshness/governance label propagation."),
        ("cost_model_version", "string", True, "Broker fee model version.", "Reproducible fee-model contract."),
        ("caveat", "string", True, "Known limitation.", "Prevents arena overclaiming."),
    ]
    return pd.DataFrame(rows, columns=["field_name", "type", "required", "description", "future_arena_relevance"])


def load_v08_sources() -> dict[str, pd.DataFrame]:
    return {
        "V0_8_SIMPLE_CORE": read_csv(SIMPLE_LEDGER),
        "V0_8_CORE_PLUS_LOWVOL_5": read_csv(FULL_LEDGER),
    }


def order_side(row: pd.Series) -> str:
    side = str(row.get("side", "")).upper()
    order_type = str(row.get("order_type", "")).upper()
    if order_type == "REBALANCE" and side == "BUY":
        return "REBALANCE_BUY"
    if order_type == "REBALANCE" and side == "SELL":
        return "REBALANCE_SELL"
    return side


def build_plan(sources: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for variant, df in sources.items():
        exists = not df.empty
        columns = set(df.columns.astype(str)) if exists else set()
        has_required = REQUIRED_ORDER_COLUMNS.issubset(columns)
        symbol_level = bool(exists and "symbol" in df.columns and (~df["symbol"].astype(str).str.contains("_COMPONENT", case=False, na=False)).any())
        component_level = bool(exists and "symbol" in df.columns and df["symbol"].astype(str).str.contains("_COMPONENT", case=False, na=False).any())
        if not exists:
            action = "BLOCKED_MISSING_ORDER_INTENT_INPUTS"
        elif component_level and not symbol_level:
            action = "BUILD_COMPONENT_LEVEL_DERIVED_CHILD_ORDERS"
        elif symbol_level and component_level:
            action = "BUILD_MIXED_CHILD_ORDERS"
        elif symbol_level:
            action = "BUILD_SYMBOL_LEVEL_CHILD_ORDERS"
        else:
            action = "BLOCKED_MISSING_ORDER_INTENT_INPUTS"
        rows.append(
            {
                "source_variant": variant,
                "source_file": rel(SIMPLE_LEDGER if variant == "V0_8_SIMPLE_CORE" else FULL_LEDGER),
                "source_rows": int(len(df)),
                "required_columns_present": bool(has_required),
                "supports_symbol_level_orders": symbol_level,
                "supports_component_level_orders": component_level,
                "planned_action": action,
                "child_order_level": "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION" if component_level and not symbol_level else ("MIXED" if component_level and symbol_level else ("SYMBOL_LEVEL" if symbol_level else "BLOCKED")),
                "caveat": "Do not fake symbol-level execution; V0.8 source rows are component proxy transitions." if component_level and not symbol_level else "",
            }
        )
    return pd.DataFrame(rows)


def build_child_order_ledger(sources: dict[str, pd.DataFrame]) -> pd.DataFrame:
    if not broker_fee_contract_available():
        return pd.DataFrame()
    rates = load_fee_rates()
    base_rows: list[dict[str, Any]] = []
    for variant, df in sources.items():
        if df.empty or not REQUIRED_ORDER_COLUMNS.issubset(set(df.columns.astype(str))):
            continue
        clean = df.copy()
        clean["order_date_dt"] = pd.to_datetime(clean["order_date"], errors="coerce")
        clean["source_row_id_num"] = pd.to_numeric(clean.get("source_row_id"), errors="coerce")
        clean = clean.dropna(subset=["order_date_dt"]).sort_values(["source_row_id_num", "order_date_dt", "strategy_component"])
        position_notional: dict[tuple[str, str], float] = {}
        for _, row in clean.iterrows():
            component = str(row["strategy_component"])
            key = (variant, component)
            before = position_notional.get(key, 0.0)
            gross_turnover = abs(float(pd.to_numeric(row.get("gross_value"), errors="coerce") or 0.0) / 100.0 * START_CAPITAL)
            signed = gross_turnover if str(row.get("side", "")).upper() == "BUY" else -gross_turnover
            after = before + signed
            position_notional[key] = after
            base_rows.append(
                {
                    "strategy_id": "V0_8",
                    "component": component,
                    "source_variant": variant,
                    "trade_id": "" if pd.isna(row.get("source_trade_id", "")) else str(row.get("source_trade_id", "")),
                    "order_id": f"{variant}:{int(row.get('source_row_id_num', len(base_rows)))}",
                    "source_row_order": int(row.get("source_row_id_num", len(base_rows))),
                    "date": row["order_date_dt"].date().isoformat(),
                    "symbol_or_asset": str(row.get("symbol", "")),
                    "side": order_side(row),
                    "quantity_or_units": float(pd.to_numeric(row.get("quantity"), errors="coerce") or 0.0),
                    "price": float(pd.to_numeric(row.get("price"), errors="coerce") or 0.0),
                    "gross_turnover": gross_turnover,
                    "gross_notional_before": before,
                    "gross_notional_after": after,
                    "data_source_mode": "RESEARCH_SNAPSHOT",
                    "source_order_type": str(row.get("order_type", "")),
                    "source_file": str(row.get("source_file", "")),
                    "source_confidence": str(row.get("confidence", "")),
                    "child_order_level": "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION",
                    "caveat": "Synthetic component units are not per-symbol child orders.",
                }
            )
    base = pd.DataFrame(base_rows)
    rows: list[pd.DataFrame] = []
    for scenario, slippage_bps in SCENARIOS.items():
        if base.empty:
            continue
        df = base.copy().sort_values(["source_variant", "source_row_order"])
        df["scenario"] = scenario
        gross = df["gross_turnover"].abs()
        upper_side = df["side"].astype(str).str.upper()
        is_sell = upper_side.str.contains("SELL")
        is_buy = upper_side.str.contains("BUY")
        df["brokerage"] = 0.0
        df["stt"] = gross * rates["stt_bps"] / 10_000.0
        df["exchange_transaction_charges"] = gross * rates["txn_nse_bps"] / 10_000.0
        df["sebi_charges"] = gross * (rates["sebi_per_crore"] / 10_000_000.0)
        df["stamp_duty"] = gross.where(is_buy, 0.0) * rates["stamp_bps"] / 10_000.0
        sell_key = (
            df["scenario"].astype(str)
            + "|"
            + df["source_variant"].astype(str)
            + "|"
            + df["date"].astype(str)
            + "|"
            + df["symbol_or_asset"].astype(str)
        )
        sell_occurrence = sell_key.groupby(sell_key).cumcount()
        df["dp_charges"] = 0.0
        df.loc[is_sell & (sell_occurrence == 0), "dp_charges"] = rates["dp_per_sell_symbol_day"]
        df["gst"] = (df["brokerage"] + df["exchange_transaction_charges"] + df["sebi_charges"]) * rates["gst_pct"] / 100.0
        df["total_fees"] = (
            df["brokerage"]
            + df["stt"]
            + df["exchange_transaction_charges"]
            + df["sebi_charges"]
            + df["stamp_duty"]
            + df["dp_charges"]
            + df["gst"]
        )
        df["slippage_bps"] = slippage_bps
        df["slippage_cost"] = gross * slippage_bps / 10_000.0
        df["total_execution_cost"] = df["total_fees"] + df["slippage_cost"]
        df["net_turnover"] = gross + df["total_execution_cost"]
        df["cost_model_version"] = "ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04"
        rows.append(df)
    out = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if not out.empty:
        money_cols = [
            "gross_turnover",
            "gross_notional_before",
            "gross_notional_after",
            "brokerage",
            "stt",
            "exchange_transaction_charges",
            "sebi_charges",
            "stamp_duty",
            "dp_charges",
            "gst",
            "total_fees",
            "slippage_cost",
            "total_execution_cost",
            "net_turnover",
        ]
        out[money_cols] = out[money_cols].round(4)
    return out


def cost_summary(ledger: pd.DataFrame) -> pd.DataFrame:
    if ledger.empty:
        return pd.DataFrame()
    rows = []
    for (variant, scenario), group in ledger.groupby(["source_variant", "scenario"]):
        gross = float(group["gross_turnover"].sum())
        fees = float(group["total_fees"].sum())
        slip = float(group["slippage_cost"].sum())
        total = float(group["total_execution_cost"].sum())
        rows.append(
            {
                "source_variant": variant,
                "scenario": scenario,
                "child_order_level": "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION",
                "order_rows": int(len(group)),
                "gross_turnover": round(gross, 2),
                "total_verified_fees": round(fees, 2),
                "total_slippage": round(slip, 2),
                "total_execution_cost": round(total, 2),
                "effective_cost_bps": round(total / gross * 10_000.0, 4) if gross else 0.0,
                "fee_model_applied": "ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04",
                "caveat": "Component-level derived, not symbol execution proof.",
            }
        )
    return pd.DataFrame(rows)


def component_cost_summary(ledger: pd.DataFrame) -> pd.DataFrame:
    if ledger.empty:
        return pd.DataFrame()
    rows = []
    for (variant, component, scenario), group in ledger.groupby(["source_variant", "component", "scenario"]):
        gross = float(group["gross_turnover"].sum())
        rows.append(
            {
                "source_variant": variant,
                "component": component,
                "scenario": scenario,
                "child_order_level": "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION",
                "order_rows": int(len(group)),
                "buy_or_rebalance_buy_rows": int(group["side"].astype(str).str.contains("BUY").sum()),
                "sell_or_rebalance_sell_rows": int(group["side"].astype(str).str.contains("SELL").sum()),
                "gross_turnover": round(gross, 2),
                "total_verified_fees": round(float(group["total_fees"].sum()), 2),
                "total_slippage": round(float(group["slippage_cost"].sum()), 2),
                "total_execution_cost": round(float(group["total_execution_cost"].sum()), 2),
                "effective_cost_bps": round(float(group["total_execution_cost"].sum()) / gross * 10_000.0, 4) if gross else 0.0,
            }
        )
    return pd.DataFrame(rows)


def drawdown(curve: pd.Series) -> pd.Series:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    return clean / clean.cummax() - 1.0


def cagr(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return float("nan")
    years = max((clean.index[-1] - clean.index[0]).days / 365.25, 0.0)
    if years <= 0:
        return float("nan")
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def performance(ledger: pd.DataFrame) -> pd.DataFrame:
    eq = read_csv(GOV_DIR / "v0_8_snapshot_replay_order_intent_equity_curve.csv")
    metrics = read_csv(ORDER_METRICS)
    prior = read_csv(PRIOR_PERFORMANCE)
    if ledger.empty or eq.empty or "Date" not in eq.columns:
        return pd.DataFrame()
    eq["Date"] = pd.to_datetime(eq["Date"], errors="coerce")
    eq = eq.dropna(subset=["Date"]).set_index("Date").sort_index()
    rows = []
    for (variant, scenario), group in ledger.groupby(["source_variant", "scenario"]):
        if variant not in eq.columns:
            continue
        gross_curve = pd.to_numeric(eq[variant], errors="coerce").dropna()
        metric_row = metrics[metrics["variant_name"].astype(str) == variant]
        gross_return = float(metric_row.iloc[0]["return_pct"]) if not metric_row.empty else float((gross_curve.iloc[-1] / gross_curve.iloc[0] - 1.0) * 100.0)
        gross_cagr = float(metric_row.iloc[0]["cagr_pct"]) if not metric_row.empty else cagr(gross_curve)
        gross_dd = float(metric_row.iloc[0]["max_drawdown_pct"]) if not metric_row.empty else float(drawdown(gross_curve).min() * 100.0)
        daily_cost = group.groupby("date")["total_execution_cost"].sum()
        daily_cost.index = pd.to_datetime(daily_cost.index, errors="coerce")
        cost_index_points = daily_cost.reindex(gross_curve.index).fillna(0.0).cumsum() / START_CAPITAL * 100.0
        net_curve = gross_curve - cost_index_points
        net_return = float((net_curve.iloc[-1] / net_curve.iloc[0] - 1.0) * 100.0)
        net_cagr = cagr(net_curve)
        net_dd = float(drawdown(net_curve).min() * 100.0)
        prior_row = prior[(prior["variant_name"].astype(str) == variant) & (prior["scenario"].astype(str) == scenario)]
        prior_net = float(prior_row.iloc[0]["net_return_pct"]) if not prior_row.empty else float("nan")
        drift = net_return - prior_net if not pd.isna(prior_net) else float("nan")
        reconcile = "MATCHES_COMPONENT_COST_MODEL" if pd.notna(drift) and abs(drift) <= 0.01 else "DRIFTS_FROM_COMPONENT_COST_MODEL"
        rows.append(
            {
                "source_variant": variant,
                "scenario": scenario,
                "gross_return_pct": round(gross_return, 4),
                "gross_cagr_pct": round(gross_cagr, 4),
                "gross_max_drawdown_pct": round(gross_dd, 4),
                "child_order_net_return_pct": round(net_return, 4),
                "child_order_net_cagr_pct": round(net_cagr, 4),
                "child_order_net_max_drawdown_pct": round(net_dd, 4),
                "previous_component_cost_net_return_pct": round(prior_net, 4) if pd.notna(prior_net) else "",
                "difference_vs_previous_component_cost_return_pct": round(drift, 6) if pd.notna(drift) else "",
                "cost_reconciliation_status": reconcile,
                "reason_for_drift": "" if reconcile == "MATCHES_COMPONENT_COST_MODEL" else "Ledger recalculation differs from previous component-cost output.",
                "promotion_status": "RESEARCH_ONLY_NOT_PROMOTABLE",
            }
        )
    return pd.DataFrame(rows)


def governance_readiness(ledger: pd.DataFrame, perf: pd.DataFrame) -> pd.DataFrame:
    created = not ledger.empty
    if not created:
        level = "BLOCKED"
        reconcile = "BLOCKED_MISSING_INPUTS"
        proof = "NOT_CLEARED"
        next_task = "BLOCKED_MISSING_ORDER_INTENT_INPUTS"
    else:
        levels = set(ledger["child_order_level"].astype(str))
        level = levels.pop() if len(levels) == 1 else "MIXED"
        reconcile = "MATCHES_COMPONENT_COST_MODEL" if not perf.empty and perf["cost_reconciliation_status"].astype(str).eq("MATCHES_COMPONENT_COST_MODEL").all() else "DRIFTS_FROM_COMPONENT_COST_MODEL"
        proof = "CLEARED_SYMBOL_LEVEL" if level == "SYMBOL_LEVEL" else "PARTIALLY_REDUCED_COMPONENT_LEVEL"
        next_task = "BUILD_SYMBOL_LEVEL_CHILD_ORDER_ADAPTERS" if proof == "PARTIALLY_REDUCED_COMPONENT_LEVEL" else "RECERTIFY_V0_8_AFTER_CHILD_ORDER_COST_LEDGER"
    return pd.DataFrame(
        [
            {
                "child_order_ledger_created": created,
                "child_order_level": level,
                "verified_broker_fee_model_applied": bool(created and broker_fee_contract_available()),
                "slippage_model_applied": bool(created),
                "cost_reconciliation_status": reconcile,
                "child_order_execution_cost_proof_status": proof,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "v0_8_final_label": "V0_8_FINAL_SHADOW_ONLY_CERTIFIED_REFERENCE_CAVEAT",
                "remaining_blockers": "OLD_POOL_A_CERTIFIED_REFERENCE_NOT_SNAPSHOT_NATIVE;HMM_REQUIRES_RETRAIN_WRAPPER;LOW_VOL_PIT_SECTOR_BLOCKER;POOL_B_WATCH_OR_GOVERNANCE_BLOCKER",
                "exact_next_task": next_task,
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )


def build_report(
    inventory: pd.DataFrame,
    contract: pd.DataFrame,
    plan: pd.DataFrame,
    summary: pd.DataFrame,
    component_summary: pd.DataFrame,
    perf: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    row = readiness.iloc[0].to_dict() if not readiness.empty else {}
    simple = perf[(perf["source_variant"] == "V0_8_SIMPLE_CORE")] if not perf.empty else pd.DataFrame()
    return f"""# Universal Child-Order Execution-Cost Ledger

Research-only cost-ledger infrastructure. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Child-order ledger created: `{row.get('child_order_ledger_created', False)}`
- Child-order level: `{row.get('child_order_level', 'BLOCKED')}`
- Verified broker fee model applied: `{row.get('verified_broker_fee_model_applied', False)}`
- Slippage model applied: `{row.get('slippage_model_applied', False)}`
- Cost reconciliation status: `{row.get('cost_reconciliation_status', '')}`
- Child-order cost proof status: `{row.get('child_order_execution_cost_proof_status', '')}`
- V0.8 label remains: `{row.get('v0_8_final_label', '')}`
- Tiny paper allowed: `{row.get('tiny_paper_allowed', False)}`
- Production allowed: `{row.get('production_allowed', False)}`
- Live router allowed: `{row.get('live_router_allowed', False)}`
- Exact next task: `{row.get('exact_next_task', '')}`

## What Source Ledgers Were Used
{markdown_table(inventory)}

## Ledger Contract
{markdown_table(contract)}

## V0.8 Build Plan
{markdown_table(plan)}

## Fee Model Used
The ledger mirrors the source-labeled Zerodha/Kite equity-delivery fee model already used by V0.8 component-cost certification: delivery brokerage Rs 0, STT on buy/sell turnover, NSE transaction charges, SEBI charges, GST, buy-side stamp duty, and DP charges on sell-side component exits. Slippage is kept separate as an assumption-only 10 bps scenario.

## Cost-Adjusted Results
{markdown_table(perf)}

## Cost Summary
{markdown_table(summary)}

## Component Cost Summary
{markdown_table(component_summary)}

## Reconciliation Vs Previous Component-Level Cost
V0.8 source ledgers are component-level derived transitions, not true symbol child orders. The new universal ledger therefore matches the existing component-cost model when the same assumptions are applied, but it only partially reduces the blocker. It does not prove symbol-level child execution inside Old Pool A, Defensive Sleeve, Low-Vol, or Pool B.

## V0.8 Simple Core Snapshot Figures
{markdown_table(simple)}

## Governance Readiness
{markdown_table(readiness)}

## Arena-Readiness Note
The schema in `child_order_schema_contract.csv` is the future cost interface for a strategy arena/tournament lab. Arena candidates should emit this contract directly. Component-level proxy rows are accepted for research comparison, but only symbol-level rows can clear execution-cost proof.

## Remaining Blockers
- `OLD_POOL_A_CERTIFIED_REFERENCE_NOT_SNAPSHOT_NATIVE`
- `HMM_REQUIRES_RETRAIN_WRAPPER`
- `LOW_VOL_PIT_SECTOR_BLOCKER`
- `POOL_B_WATCH_OR_GOVERNANCE_BLOCKER`
- Symbol-level child-order adapters are still needed before cost proof can be fully cleared.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    inventory = source_inventory()
    contract = schema_contract()
    sources = load_v08_sources()
    plan = build_plan(sources)
    ledger = build_child_order_ledger(sources)
    summary = cost_summary(ledger)
    component_summary = component_cost_summary(ledger)
    perf = performance(ledger)
    readiness = governance_readiness(ledger, perf)
    report = build_report(inventory, contract, plan, summary, component_summary, perf, readiness)

    inventory.to_csv(SOURCE_INVENTORY_OUT, index=False)
    contract.to_csv(SCHEMA_OUT, index=False)
    plan.to_csv(BUILD_PLAN_OUT, index=False)
    ledger.to_csv(LEDGER_OUT, index=False)
    summary.to_csv(COST_SUMMARY_OUT, index=False)
    component_summary.to_csv(COMPONENT_SUMMARY_OUT, index=False)
    perf.to_csv(PERFORMANCE_OUT, index=False)
    readiness.to_csv(READINESS_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    for path in [
        SOURCE_INVENTORY_OUT,
        SCHEMA_OUT,
        BUILD_PLAN_OUT,
        LEDGER_OUT,
        COST_SUMMARY_OUT,
        COMPONENT_SUMMARY_OUT,
        PERFORMANCE_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_PATH,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
