"""Create a research-only broker fee config and netted order-intent ledger.

The script does not import broker/execution modules, does not place orders, and
does not mutate runtime trading state. It converts historical/shadow research
rows into order-intent rows, nets same-date/same-symbol intents, and applies an
explicitly unverified fee assumption table.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "turnover_cost"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "BROKER_FEE_CONFIG_ORDER_INTENT_LEDGER.md"

CONSOLIDATED_LEDGER = OUT_DIR / "consolidated_execution_cost_ledger.csv"
ENGINE_SUMMARY = OUT_DIR / "consolidated_execution_cost_engine_summary.csv"
DOUBLE_COUNT_AUDIT = OUT_DIR / "consolidated_execution_cost_double_count_audit.csv"
PROMOTION_IMPACT = OUT_DIR / "consolidated_execution_cost_promotion_impact.csv"
POOL_A_TRADES = ROOT / "reports" / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
POOL_B_TRADES = ROOT / "reports" / "pool_b_production_replay" / "pool_b_production_trades.csv"
LOW_VOL_TURNOVER = ROOT / "reports" / "sector_rotation_rebalance" / "low_vol_rebalance_turnover.csv"
V08_SHADOW_LEDGER = ROOT / "reports" / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_ledger.csv"
V08_SHADOW_HISTORY = ROOT / "reports" / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_history.csv"
V08_ALLOCATION_SUMMARY = ROOT / "reports" / "full_system_replay" / "full_system_v0_8_allocation_summary.csv"
V08_COST_SUMMARY = ROOT / "reports" / "full_system_replay" / "full_system_v0_8_cost_adjusted_summary.csv"
V08_SUMMARY = ROOT / "reports" / "full_system_replay" / "full_system_v0_8_summary.csv"


ORDER_COLUMNS = [
    "date",
    "source_engine",
    "strategy_variant",
    "symbol",
    "intent_type",
    "side",
    "quantity",
    "price",
    "gross_notional",
    "target_weight_before",
    "target_weight_after",
    "reason_code",
    "source_file",
    "confidence_level",
]


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def read_csv(path: Path) -> pd.DataFrame:
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame()


def to_num(value: object) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def date_str(value: object) -> str:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return "UNKNOWN" if value is None or pd.isna(value) else str(value)
    return parsed.strftime("%Y-%m-%d")


def clean_symbol(value: object) -> str:
    if value is None or pd.isna(value):
        return "UNKNOWN"
    return str(value).strip() or "UNKNOWN"


def order_row(
    date: object,
    source_engine: str,
    strategy_variant: str,
    symbol: object,
    intent_type: str,
    side: object,
    quantity: object,
    price: object,
    gross_notional: object,
    target_weight_before: object,
    target_weight_after: object,
    reason_code: str,
    source_file: Path,
    confidence_level: str,
) -> dict:
    return {
        "date": date_str(date),
        "source_engine": source_engine,
        "strategy_variant": strategy_variant,
        "symbol": clean_symbol(symbol),
        "intent_type": intent_type,
        "side": "" if side is None or pd.isna(side) else str(side).upper(),
        "quantity": quantity,
        "price": price,
        "gross_notional": gross_notional,
        "target_weight_before": target_weight_before,
        "target_weight_after": target_weight_after,
        "reason_code": reason_code,
        "source_file": rel(source_file),
        "confidence_level": confidence_level,
    }


def build_fee_config() -> pd.DataFrame:
    rows = [
        ("brokerage", "USER_CONFIG_REQUIRED", "currency_or_bps", "all_trades", "VERIFY_WITH_BROKER", "No verified broker-specific brokerage schedule found in this audit."),
        ("STT", "USER_CONFIG_REQUIRED", "bps_or_rule", "equity_delivery/sell_or_buy_sell_by_segment", "VERIFY_WITH_BROKER", "Statutory tax treatment varies by segment and side; not asserted here."),
        ("exchange_transaction_charges", "USER_CONFIG_REQUIRED", "bps_or_rule", "exchange_trades", "VERIFY_WITH_BROKER", "Needs broker/exchange schedule."),
        ("GST", "USER_CONFIG_REQUIRED", "percent_on_charges", "brokerage_and_exchange_charges", "VERIFY_WITH_BROKER", "Requires taxable fee components first."),
        ("SEBI_charges", "USER_CONFIG_REQUIRED", "bps_or_rule", "exchange_trades", "VERIFY_WITH_BROKER", "No verified config found."),
        ("stamp_duty", "USER_CONFIG_REQUIRED", "bps_or_rule", "buy_side_by_state/segment", "VERIFY_WITH_BROKER", "No verified config found."),
        ("slippage", 10.0, "bps_per_side", "all_order_intents", "ASSUMPTION_ONLY", "Research placeholder observed in Pool B simulator defaults; not broker verified."),
        ("impact_cost", 0.0, "bps_per_side", "all_order_intents", "ASSUMPTION_ONLY", "Placeholder only; real impact model requires liquidity/order-book data."),
    ]
    return pd.DataFrame(rows, columns=["fee_component", "value", "unit", "applies_to", "source_status", "notes"])


def build_fee_validation(fee_config: pd.DataFrame) -> pd.DataFrame:
    verified = fee_config["source_status"].astype(str).str.contains("VERIFIED", case=False, na=False).any()
    user_required = fee_config["source_status"].astype(str).str.contains("USER_CONFIG_REQUIRED|VERIFY_WITH_BROKER", case=False, na=False).any()
    return pd.DataFrame(
        [
            {
                "check_name": "verified_broker_fee_schedule_found",
                "status": "FAIL",
                "evidence": "No repo-level verified broker/statutory fee schedule was found.",
            },
            {
                "check_name": "statutory_fees_configured",
                "status": "FAIL_USER_CONFIG_REQUIRED" if user_required else "PASS",
                "evidence": "STT, exchange charges, GST, SEBI charges, and stamp duty are placeholders.",
            },
            {
                "check_name": "research_slippage_assumption_available",
                "status": "PASS_ASSUMPTION_ONLY",
                "evidence": "10 bps per side placeholder retained from research simulator convention.",
            },
            {
                "check_name": "final_cost_estimate_confidence",
                "status": "LOW_ASSUMPTION_ONLY" if not verified else "MEDIUM",
                "evidence": "Final result is an assumption-only cost estimate until broker config is supplied.",
            },
        ]
    )


def orders_from_consolidated() -> list[dict]:
    df = read_csv(CONSOLIDATED_LEDGER)
    rows: list[dict] = []
    if df.empty:
        return rows

    for _, r in df.iterrows():
        side = str(r.get("side", "")).upper()
        event_type = str(r.get("event_type", ""))
        notional = to_num(r.get("notional"))
        turnover = to_num(r.get("turnover_notional"))
        gross = notional if pd.notna(notional) and notional > 0 else turnover
        if pd.isna(gross):
            gross = 0.0
        if side in {"BUY", "SELL"}:
            intent_type = "COMPONENT_ORDER_INTENT"
        elif "HOLD_SHADOW" in side:
            intent_type = "SHADOW_HOLD_INTENT"
        elif "REBALANCE" in side or "ESTIMATE" in event_type:
            intent_type = "REBALANCE_OR_ROUTER_ESTIMATE"
        else:
            intent_type = "NON_EXECUTABLE_RESEARCH_INTENT"

        rows.append(
            order_row(
                r.get("date"),
                r.get("engine", "UNKNOWN"),
                r.get("engine", "UNKNOWN"),
                r.get("symbol", "UNKNOWN"),
                intent_type,
                side,
                r.get("quantity", ""),
                r.get("price", ""),
                gross,
                r.get("weight_before", ""),
                r.get("weight_after", ""),
                str(r.get("reason_codes", "")),
                ROOT / str(r.get("source_file", "")),
                r.get("confidence_level", "LOW"),
            )
        )
    return rows


def orders_from_v08_shadow() -> list[dict]:
    df = read_csv(V08_SHADOW_LEDGER)
    rows: list[dict] = []
    if df.empty:
        return rows
    for _, r in df.iterrows():
        rows.append(
            order_row(
                r.get("run_date"),
                "V0_8_SIMPLE_CORE",
                "V0_8_SIMPLE_CORE_SHADOW_BASELINE",
                r.get("symbol", ""),
                "SHADOW_BASELINE_TARGET_INTENT",
                r.get("shadow_action", ""),
                r.get("shadow_quantity", ""),
                r.get("reference_price", ""),
                r.get("target_notional", ""),
                "",
                r.get("target_allocation_pct", ""),
                f"SHADOW_ONLY|{r.get('reason_codes', '')}",
                V08_SHADOW_LEDGER,
                "MEDIUM",
            )
        )
    return rows


def build_order_intent_ledger() -> pd.DataFrame:
    rows = orders_from_consolidated()
    has_v08_shadow = any(
        row.get("source_engine") == "V0_8_SIMPLE_CORE" and "SHADOW" in str(row.get("intent_type", ""))
        for row in rows
    )
    if not has_v08_shadow:
        rows.extend(orders_from_v08_shadow())
    out = pd.DataFrame(rows, columns=ORDER_COLUMNS)
    for col in ["quantity", "price", "gross_notional", "target_weight_before", "target_weight_after"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def side_amounts(group: pd.DataFrame) -> dict:
    side = group["side"].fillna("").astype(str).str.upper()
    notional = pd.to_numeric(group["gross_notional"], errors="coerce").fillna(0.0).abs()
    buys = notional[side.str.contains("BUY")].sum()
    sells = notional[side.str.contains("SELL|EXIT")].sum()
    executable = notional[side.str.contains("BUY|SELL|EXIT")].sum()
    net_signed = buys - sells
    gross_turnover = buys + sells
    net_turnover = abs(net_signed)
    reduction = ((gross_turnover - net_turnover) / gross_turnover * 100.0) if gross_turnover > 0 else 0.0
    if net_signed > 0:
        net_side = "BUY"
    elif net_signed < 0:
        net_side = "SELL"
    else:
        net_side = "FLAT_OR_NON_EXECUTABLE"
    return {
        "gross_buy_notional": buys,
        "gross_sell_notional": sells,
        "gross_turnover": gross_turnover,
        "net_notional": net_signed,
        "net_side": net_side,
        "net_turnover": net_turnover,
        "executable_gross_turnover": executable,
        "netting_reduction_pct": reduction,
    }


def build_netted_ledger(order_intents: pd.DataFrame) -> pd.DataFrame:
    records: list[dict] = []
    if order_intents.empty:
        return pd.DataFrame(records)
    grouped = order_intents.groupby(["date", "symbol"], dropna=False)
    for (date, symbol), group in grouped:
        amounts = side_amounts(group)
        records.append(
            {
                "date": date,
                "symbol": symbol,
                **{k: round(float(v), 2) if isinstance(v, (int, float)) else v for k, v in amounts.items()},
                "engines_contributing": ";".join(sorted(set(group["source_engine"].dropna().astype(str)))),
                "intent_count": int(len(group)),
                "confidence_level": "LOW" if (group["confidence_level"].astype(str) == "LOW").any() else "MEDIUM_OR_HIGH",
                "reason_codes": "|".join(sorted(set("|".join(group["reason_code"].fillna("").astype(str)).split("|")))),
            }
        )
    return pd.DataFrame(records).sort_values(["date", "symbol"]).reset_index(drop=True)


def config_bps(fee_config: pd.DataFrame, component: str) -> float:
    row = fee_config[fee_config["fee_component"] == component]
    if row.empty:
        return 0.0
    return to_num(row.iloc[0].get("value"))


def build_cost_estimate(netted: pd.DataFrame, fee_config: pd.DataFrame) -> pd.DataFrame:
    if netted.empty:
        return pd.DataFrame()
    slippage_bps = config_bps(fee_config, "slippage")
    impact_bps = config_bps(fee_config, "impact_cost")
    if pd.isna(slippage_bps):
        slippage_bps = 0.0
    if pd.isna(impact_bps):
        impact_bps = 0.0

    turnover = pd.to_numeric(netted["net_turnover"], errors="coerce").fillna(0.0)
    gross_turnover = pd.to_numeric(netted["gross_turnover"], errors="coerce").fillna(0.0)
    total_net = float(turnover.sum())
    total_gross = float(gross_turnover.sum())
    slippage = total_net * slippage_bps / 10_000.0
    impact = total_net * impact_bps / 10_000.0
    total_cost = slippage + impact
    reduction = ((total_gross - total_net) / total_gross * 100.0) if total_gross > 0 else 0.0
    bps = (total_cost / total_net * 10_000.0) if total_net > 0 else 0.0

    by_engine = []
    for engine in sorted(set(";".join(netted["engines_contributing"].fillna("").astype(str)).split(";"))):
        if not engine:
            continue
        mask = netted["engines_contributing"].fillna("").astype(str).str.contains(engine, regex=False)
        eng_net = float(turnover[mask].sum())
        eng_cost = eng_net * (slippage_bps + impact_bps) / 10_000.0
        by_engine.append(f"{engine}:{eng_cost:.2f}")

    return pd.DataFrame(
        [
            {
                "estimate_scope": "NETTED_ORDER_INTENT_LEDGER",
                "gross_turnover_notional": round(total_gross, 2),
                "net_turnover_notional": round(total_net, 2),
                "netting_reduction_pct": round(reduction, 2),
                "estimated_brokerage": "USER_CONFIG_REQUIRED",
                "estimated_statutory_fees": "USER_CONFIG_REQUIRED",
                "estimated_slippage": round(slippage, 2),
                "estimated_impact_cost": round(impact, 2),
                "total_estimated_cost": round(total_cost, 2),
                "total_estimated_cost_bps": round(bps, 2),
                "engine_cost_breakdown_assumption_only": "|".join(by_engine),
                "confidence_level": "LOW",
                "final_label": "ASSUMPTION_ONLY_COST_ESTIMATE",
            }
        ]
    )


def build_reconciliation(netted: pd.DataFrame, cost_estimate: pd.DataFrame) -> pd.DataFrame:
    double_count = read_csv(DOUBLE_COUNT_AUDIT)
    promotion = read_csv(PROMOTION_IMPACT)
    rows: list[dict] = []
    engine_map = {
        "OLD_POOL_A_CHAMPION": "OLD_POOL_A_CHAMPION",
        "POOL_B_RECOVERY": "POOL_B_RECOVERY",
        "LOW_VOL_SECTOR_ROTATION": "LOW_VOL_SECTOR_ROTATION",
        "V0_8_SIMPLE_CORE": "V0_8_SIMPLE_CORE",
        "V0_8_CORE_PLUS_LOWVOL_5": "V0_8_CORE_PLUS_LOWVOL_5",
    }
    for variant, engine in engine_map.items():
        variant_audit = double_count[double_count["variant"] == variant] if not double_count.empty else pd.DataFrame()
        promo = promotion[promotion["engine"] == variant] if not promotion.empty and "engine" in promotion else pd.DataFrame()
        engine_rows = netted[netted["engines_contributing"].fillna("").astype(str).str.contains(engine, regex=False)] if not netted.empty else pd.DataFrame()
        net_turnover = pd.to_numeric(engine_rows.get("net_turnover", pd.Series(dtype=float)), errors="coerce").fillna(0.0).sum()
        gross_turnover = pd.to_numeric(engine_rows.get("gross_turnover", pd.Series(dtype=float)), errors="coerce").fillna(0.0).sum()
        old_risk = variant_audit.iloc[0].get("double_count_risk", "UNKNOWN") if not variant_audit.empty else "UNKNOWN"
        if variant.startswith("V0_8"):
            overcount = "HIGH" if old_risk == "HIGH" else "MEDIUM"
            undercount = "MEDIUM"
            confidence = "LOW"
            scenario = "NETTED_LEDGER_PLUS_VERIFIED_BROKER_CONFIG_REQUIRED"
        elif variant == "LOW_VOL_SECTOR_ROTATION":
            overcount = "MEDIUM"
            undercount = "HIGH"
            confidence = "LOW_TO_MEDIUM"
            scenario = "REBALANCE_LEVEL_ONLY_UNTIL_TRADE_LEDGER_EXISTS"
        else:
            overcount = "MEDIUM"
            undercount = "LOW"
            confidence = "MEDIUM_HIGH_COMPONENT_LEDGER_BUT_FEES_UNVERIFIED"
            scenario = "TRADE_LEVEL_NETTED_INTENTS_PLUS_USER_BROKER_CONFIG"

        rows.append(
            {
                "system_or_engine": variant,
                "old_bps_method_status": variant_audit.iloc[0].get("recommended_default_cost_scenario", "UNKNOWN") if not variant_audit.empty else "UNKNOWN",
                "consolidated_ledger_status": old_risk,
                "netted_order_intent_net_turnover": round(float(net_turnover), 2),
                "netted_order_intent_gross_turnover": round(float(gross_turnover), 2),
                "likely_overcount": overcount,
                "likely_undercount": undercount,
                "confidence": confidence,
                "recommended_promotion_use_scenario": scenario,
                "promotion_status_change": "NO_CHANGE",
                "current_governance_status": promo.iloc[0].get("final_status", "UNCHANGED") if not promo.empty else "UNCHANGED",
            }
        )
    return pd.DataFrame(rows)


def md_table(df: pd.DataFrame, max_rows: int = 20) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).fillna("")
    headers = [str(c) for c in view.columns]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for _, row in view.iterrows():
        vals = [str(row[c]).replace("|", "/") for c in view.columns]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def write_report(
    fee_config: pd.DataFrame,
    validation: pd.DataFrame,
    orders: pd.DataFrame,
    netted: pd.DataFrame,
    estimate: pd.DataFrame,
    reconciliation: pd.DataFrame,
) -> None:
    total_orders = len(orders)
    executable_orders = int(orders["side"].fillna("").astype(str).str.contains("BUY|SELL|EXIT").sum()) if not orders.empty else 0
    netting = estimate.iloc[0].to_dict() if not estimate.empty else {}
    report = f"""# Broker Fee Config and Order-Intent Ledger

Research/cost-model audit only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify runtime JSON state, modify live Pool A/Pool B/Low-Vol/router/scanner/executor logic, or change `approved_universe.json`.

## Executive Verdict
Verdict: **ORDER_INTENT_LEDGER_CREATED_BROKER_CONFIG_UNVERIFIED**.

The task improves cost-model structure by converting component trades and shadow/rebalance records into a nettable order-intent ledger. It does **not** create verified broker-cost truth because statutory and broker-specific fee values remain user-configurable placeholders.

## Broker Fee Config Status
{md_table(fee_config)}

## Fee Validation
{md_table(validation)}

## Order-Intent Ledger Summary
- Total intent rows: {total_orders}
- Executable buy/sell/exit intent rows: {executable_orders}
- Non-executable research/shadow/rebalance rows are preserved but not treated as live execution.

## Netting Effect
- Gross turnover notional: {netting.get("gross_turnover_notional", "UNKNOWN")}
- Net turnover notional: {netting.get("net_turnover_notional", "UNKNOWN")}
- Netting reduction: {netting.get("netting_reduction_pct", "UNKNOWN")}%
- Total estimated cost: {netting.get("total_estimated_cost", "UNKNOWN")}
- Final label: {netting.get("final_label", "UNKNOWN")}

## Cost Estimate Caveats
Only slippage and impact-cost placeholders are numerically applied. Brokerage, STT, exchange transaction charges, GST, SEBI charges, and stamp duty remain `USER_CONFIG_REQUIRED`. Therefore the cost estimate is labeled `ASSUMPTION_ONLY_COST_ESTIMATE`.

## Double-Count Reconciliation
{md_table(reconciliation)}

## Promotion Impact
No promotion status changed. `V0_8_SIMPLE_CORE` remains `SHADOW_BASELINE_CANDIDATE_WITH_RESTRICTIONS`; `V0_8_CORE_PLUSLOWVOL_5` remains research-only; `POOL_B_RECOVERY` remains `WATCH_WITH_SURVIVORSHIP_STRESS_WARNINGS`; and Low-Vol remains `WATCH_WITH_PIT_SECTOR_WARNINGS`. Tiny paper is not approved.

## Remaining Gaps
- Verified broker/statutory fee values are still missing.
- V0.8 router allocation churn still cannot be fully decomposed into netted component orders.
- Low-Vol remains rebalance-level, not trade-level.
- Pool B canonical 2026-05-29 cost-adjusted return remains not recomputed with verified costs.

## Exact Next Task
Fill `broker_fee_config_assumptions.csv` with verified broker/statutory fee values from the actual broker contract note or official broker fee schedule, then rerun this ledger and recompute Pool B 2026-05-29 cost-adjusted return.

## No-Production-Mutation Disclaimer
No live trading was enabled. No orders were placed. No broker/execution router was called. No production JSON state, `paper_trades.json`, `master_regime.json`, live strategy logic, or `approved_universe.json` was modified.

Generated: {datetime.now().isoformat(timespec="seconds")}
"""
    (OUT_DIR / "broker_fee_order_intent_report.md").write_text(report, encoding="utf-8")


def write_doc() -> None:
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(
        """# Broker Fee Config and Order-Intent Ledger

This dossier documents the research-only broker fee configuration and netted order-intent ledger.

## Scope
The ledger transforms historical and shadow research records into order-intent rows and nets same-date/same-symbol buy/sell intents before applying fee assumptions.

## Safety
- No live trading.
- No order placement.
- No broker or execution-router calls.
- No mutation of runtime JSON state, `paper_trades.json`, `master_regime.json`, strategy live logic, or `approved_universe.json`.

## Fee Status
Brokerage, STT, exchange transaction charges, GST, SEBI charges, and stamp duty are `USER_CONFIG_REQUIRED`. Slippage and impact cost are assumption-only placeholders until verified.

## Governance
This audit does not promote any strategy, approve tiny paper, or change router permissions.

## Next Step
Replace assumption-only fee placeholders with verified broker/statutory fee values from an official schedule or contract note.
""",
        encoding="utf-8",
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fee_config = build_fee_config()
    validation = build_fee_validation(fee_config)
    orders = build_order_intent_ledger()
    netted = build_netted_ledger(orders)
    estimate = build_cost_estimate(netted, fee_config)
    reconciliation = build_reconciliation(netted, estimate)

    fee_config.to_csv(OUT_DIR / "broker_fee_config_assumptions.csv", index=False)
    validation.to_csv(OUT_DIR / "broker_fee_config_validation.csv", index=False)
    orders.to_csv(OUT_DIR / "order_intent_ledger.csv", index=False)
    netted.to_csv(OUT_DIR / "netted_order_intent_ledger.csv", index=False)
    estimate.to_csv(OUT_DIR / "order_intent_cost_estimate.csv", index=False)
    reconciliation.to_csv(OUT_DIR / "order_intent_double_count_reconciliation.csv", index=False)
    write_report(fee_config, validation, orders, netted, estimate, reconciliation)
    write_doc()
    print(f"Wrote broker fee/order-intent outputs to {rel(OUT_DIR)}")


if __name__ == "__main__":
    main()
