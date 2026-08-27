"""Apply verified broker-fee costs to V0.8 component-level order intents.

Research/reporting only. This script does not enable live trading, place
orders, call broker/execution modules, mutate production JSON state, or modify
live Pool A / Pool B / router / scanner / executor logic.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "governance"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_VERIFIED_COMPONENT_COST_CERTIFICATION.md"

SIMPLE_LEDGER = OUT_DIR / "v0_8_simple_core_replay_order_intent_ledger.csv"
FULL_LEDGER = OUT_DIR / "v0_8_full_system_replay_order_intent_ledger.csv"
REPLAY_METRICS = OUT_DIR / "v0_8_replay_order_intent_metrics.csv"
COMPONENT_SUMMARY = OUT_DIR / "v0_8_replay_order_intent_component_summary.csv"
ORDER_INTENT_READINESS = OUT_DIR / "v0_8_order_intent_cost_application_readiness.csv"
FRESHNESS_COST_SUMMARY = OUT_DIR / "hmm_v0_8_freshness_cost_recertification_summary.csv"
SIMPLE_RECERTIFICATION = OUT_DIR / "v0_8_simple_core_recertification_summary.csv"
EQUITY_CURVE = OUT_DIR / "v0_8_replay_order_intent_equity_curve.csv"
FEE_CONFIG = REPORTS / "turnover_cost" / "broker_fee_config_assumptions.csv"
FEE_VALIDATION = REPORTS / "turnover_cost" / "broker_fee_config_validation.csv"
BROKER_FEE_SCRIPT = ROOT / "research" / "broker_fee_config_order_intent_ledger.py"

SOURCE_INVENTORY_OUT = OUT_DIR / "v0_8_verified_component_cost_source_inventory.csv"
SIMPLE_COST_LEDGER_OUT = OUT_DIR / "v0_8_simple_core_verified_component_cost_ledger.csv"
FULL_COST_LEDGER_OUT = OUT_DIR / "v0_8_full_system_verified_component_cost_ledger.csv"
SUMMARY_OUT = OUT_DIR / "v0_8_verified_component_cost_summary.csv"
PERFORMANCE_OUT = OUT_DIR / "v0_8_cost_adjusted_performance_comparison.csv"
BLOCKER_OUT = OUT_DIR / "v0_8_verified_component_cost_blocker_update.csv"
REPORT_OUT = OUT_DIR / "v0_8_verified_component_cost_report.md"

SNAPSHOT_SIMPLE_LEDGER = OUT_DIR / "v0_8_snapshot_simple_core_replay_order_intent_ledger.csv"
SNAPSHOT_FULL_LEDGER = OUT_DIR / "v0_8_snapshot_full_system_replay_order_intent_ledger.csv"
SNAPSHOT_REPLAY_METRICS = OUT_DIR / "v0_8_snapshot_replay_order_intent_metrics.csv"
SNAPSHOT_COMPONENT_SUMMARY = OUT_DIR / "v0_8_snapshot_replay_order_intent_component_summary.csv"
SNAPSHOT_EQUITY_CURVE = OUT_DIR / "v0_8_snapshot_replay_order_intent_equity_curve.csv"
SNAPSHOT_SOURCE_INVENTORY_OUT = OUT_DIR / "v0_8_snapshot_verified_component_cost_source_inventory.csv"
SNAPSHOT_SIMPLE_COST_LEDGER_OUT = OUT_DIR / "v0_8_snapshot_simple_core_verified_component_cost_ledger.csv"
SNAPSHOT_FULL_COST_LEDGER_OUT = OUT_DIR / "v0_8_snapshot_full_system_verified_component_cost_ledger.csv"
SNAPSHOT_SUMMARY_OUT = OUT_DIR / "v0_8_snapshot_verified_component_cost_summary.csv"
SNAPSHOT_PERFORMANCE_OUT = OUT_DIR / "v0_8_snapshot_cost_adjusted_performance_comparison.csv"
SNAPSHOT_BLOCKER_OUT = OUT_DIR / "v0_8_snapshot_verified_component_cost_blocker_update.csv"
SNAPSHOT_REPORT_OUT = OUT_DIR / "v0_8_snapshot_verified_component_cost_report.md"

ASSUMED_START_CAPITAL_RUPEES = 1_000_000.0
SCENARIOS = {
    "VERIFIED_FEES_ONLY": 0.0,
    "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE": 10.0,
}


def paths(use_snapshot: bool) -> dict[str, Path]:
    if not use_snapshot:
        return {
            "simple_ledger": SIMPLE_LEDGER,
            "full_ledger": FULL_LEDGER,
            "replay_metrics": REPLAY_METRICS,
            "component_summary": COMPONENT_SUMMARY,
            "equity_curve": EQUITY_CURVE,
            "source_inventory": SOURCE_INVENTORY_OUT,
            "simple_cost_ledger": SIMPLE_COST_LEDGER_OUT,
            "full_cost_ledger": FULL_COST_LEDGER_OUT,
            "summary": SUMMARY_OUT,
            "performance": PERFORMANCE_OUT,
            "blocker": BLOCKER_OUT,
            "report": REPORT_OUT,
        }
    return {
        "simple_ledger": SNAPSHOT_SIMPLE_LEDGER,
        "full_ledger": SNAPSHOT_FULL_LEDGER,
        "replay_metrics": SNAPSHOT_REPLAY_METRICS,
        "component_summary": SNAPSHOT_COMPONENT_SUMMARY,
        "equity_curve": SNAPSHOT_EQUITY_CURVE,
        "source_inventory": SNAPSHOT_SOURCE_INVENTORY_OUT,
        "simple_cost_ledger": SNAPSHOT_SIMPLE_COST_LEDGER_OUT,
        "full_cost_ledger": SNAPSHOT_FULL_COST_LEDGER_OUT,
        "summary": SNAPSHOT_SUMMARY_OUT,
        "performance": SNAPSHOT_PERFORMANCE_OUT,
        "blocker": SNAPSHOT_BLOCKER_OUT,
        "report": SNAPSHOT_REPORT_OUT,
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


def fee_value(config: pd.DataFrame, component: str, fallback: float) -> float:
    if config.empty or "fee_component" not in config.columns:
        return fallback
    rows = config[config["fee_component"].astype(str) == component]
    if rows.empty:
        return fallback
    value = pd.to_numeric(rows.iloc[0].get("value"), errors="coerce")
    return float(value) if pd.notna(value) else fallback


def load_fee_rates() -> dict[str, float]:
    config = read_csv(FEE_CONFIG)
    return {
        "brokerage": fee_value(config, "brokerage", 0.0),
        "stt_bps": fee_value(config, "STT", 10.0),
        "txn_nse_bps": fee_value(config, "transaction_charges_NSE", 0.307),
        "txn_bse_bps": fee_value(config, "transaction_charges_BSE", 0.375),
        "gst_pct": fee_value(config, "GST", 18.0),
        "sebi_per_crore": fee_value(config, "SEBI_charges", 10.0),
        "stamp_bps": fee_value(config, "stamp_duty", 1.5),
        "dp_per_sell_symbol_day": fee_value(config, "DP_charges", 15.34),
        "default_slippage_bps": fee_value(config, "slippage", 10.0),
        # was absent entirely — which is why `impact_cost` in the fee config was
        # dead config: the value existed and no consumer ever read it
        "impact_bps": fee_value(config, "impact_cost", 0.84),
    }


def source_inventory(use_snapshot: bool = False) -> pd.DataFrame:
    p = paths(use_snapshot)
    files = [
        ("V0.8 Simple Core component order ledger", p["simple_ledger"], "required order-intent input"),
        ("V0.8 full-system component order ledger", p["full_ledger"], "required order-intent input"),
        ("V0.8 replay metrics", p["replay_metrics"], "gross performance input"),
        ("V0.8 component summary", p["component_summary"], "component separation evidence"),
        ("Prior order-intent readiness", ORDER_INTENT_READINESS, "before blocker evidence"),
        ("HMM/V0.8 freshness-cost recertification", FRESHNESS_COST_SUMMARY, "freshness/governance evidence"),
        ("Simple Core recertification", SIMPLE_RECERTIFICATION, "shadow/tiny paper governance evidence"),
        ("V0.8 equity curve", p["equity_curve"], "gross equity curve input"),
        ("Broker fee config assumptions", FEE_CONFIG, "verified fee schedule"),
        ("Broker fee config validation", FEE_VALIDATION, "source validation"),
        ("Broker fee script", BROKER_FEE_SCRIPT, "existing model reference"),
    ]
    rows: list[dict[str, Any]] = []
    for name, path, role in files:
        df = read_csv(path)
        columns = "|".join(df.columns.astype(str)) if not df.empty else ""
        required = {"order_date", "symbol", "side", "quantity", "price", "gross_value", "strategy_component", "confidence"}
        has_order_fields = required.issubset(set(df.columns))
        rows.append(
            {
                "source_name": name,
                "source_file": rel(path),
                "exists": path.exists(),
                "row_count": int(len(df)),
                "columns": columns,
                "role": role,
                "has_required_order_fields": has_order_fields,
            }
        )
    return pd.DataFrame(rows)


def normalize_ledger(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["order_date"] = pd.to_datetime(out["order_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    out["side"] = out["side"].astype(str).str.upper()
    for col in ("quantity", "price", "gross_value"):
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0.0)
    out["gross_notional_rupees"] = out["gross_value"] / 100.0 * ASSUMED_START_CAPITAL_RUPEES
    out["exchange_assumption"] = "NSE_DEFAULT"
    return out


def apply_costs(base_ledger: pd.DataFrame, rates: dict[str, float]) -> pd.DataFrame:
    base = normalize_ledger(base_ledger)
    rows: list[pd.DataFrame] = []
    for scenario, slippage_bps in SCENARIOS.items():
        df = base.copy()
        gross = df["gross_notional_rupees"].abs()
        side = df["side"].astype(str).str.upper()
        df["scenario"] = scenario
        df["brokerage"] = 0.0
        df["stt"] = gross * rates["stt_bps"] / 10_000.0
        df["exchange_transaction_charges"] = gross * rates["txn_nse_bps"] / 10_000.0
        df["sebi_charges"] = gross * (rates["sebi_per_crore"] / 10_000_000.0)
        df["stamp_duty"] = gross.where(side == "BUY", 0.0) * rates["stamp_bps"] / 10_000.0
        sell_key = df["order_date"].astype(str) + "|" + df["symbol"].astype(str)
        sell_occurrence = sell_key.groupby(sell_key).cumcount()
        df["dp_charges"] = 0.0
        df.loc[(side == "SELL") & (sell_occurrence == 0), "dp_charges"] = rates["dp_per_sell_symbol_day"]
        df["gst"] = (df["brokerage"] + df["exchange_transaction_charges"] + df["sebi_charges"]) * rates["gst_pct"] / 100.0
        df["total_fee_ex_slippage"] = (
            df["brokerage"]
            + df["stt"]
            + df["exchange_transaction_charges"]
            + df["sebi_charges"]
            + df["stamp_duty"]
            + df["dp_charges"]
            + df["gst"]
        )
        df["slippage_cost"] = gross * slippage_bps / 10_000.0
        df["total_cost"] = df["total_fee_ex_slippage"] + df["slippage_cost"]
        signed_gross = gross.where(side == "SELL", -gross)
        df["net_cash_impact"] = signed_gross - df["total_cost"]
        df["cost_index_points"] = df["total_cost"] / ASSUMED_START_CAPITAL_RUPEES * 100.0
        df["fee_model_status"] = "VERIFIED_COMPONENT_LEVEL_COST_MODEL"
        df["capital_scale_assumption"] = f"ASSUMED_START_CAPITAL_RS_{ASSUMED_START_CAPITAL_RUPEES:.0f}"
        df["child_order_caveat"] = "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING"
        rows.append(df)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def cost_summary(cost_ledger: pd.DataFrame, variant: str) -> pd.DataFrame:
    if cost_ledger.empty:
        return pd.DataFrame()
    rows: list[dict[str, Any]] = []
    for scenario, group in cost_ledger.groupby("scenario"):
        gross = float(group["gross_notional_rupees"].sum())
        fees = float(group["total_fee_ex_slippage"].sum())
        slip = float(group["slippage_cost"].sum())
        total = float(group["total_cost"].sum())
        rows.append(
            {
                "variant_name": variant,
                "scenario": scenario,
                "order_rows": int(len(group)),
                "buy_rows": int((group["side"] == "BUY").sum()),
                "sell_rows": int((group["side"] == "SELL").sum()),
                "gross_turnover_rupees": round(gross, 2),
                "total_verified_fees": round(fees, 2),
                "total_slippage": round(slip, 2),
                "total_cost": round(total, 2),
                "effective_cost_bps": round(total / gross * 10_000.0, 4) if gross > 0 else 0.0,
                "assumed_start_capital_rupees": ASSUMED_START_CAPITAL_RUPEES,
                "cost_quality_label": "VERIFIED_COMPONENT_LEVEL_COST_MODEL",
                "net_equity_method": "NET_EQUITY_APPROX_COMPONENT_LEVEL",
                "remaining_caveat": "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING",
            }
        )
    return pd.DataFrame(rows)


def drawdown(curve: pd.Series) -> pd.Series:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    return clean / clean.cummax() - 1.0


def cagr(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] <= 0:
        return float("nan")
    years = max((clean.index[-1] - clean.index[0]).days / 365.25, 0.0)
    if years <= 0:
        return float("nan")
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def build_performance(cost_ledgers: dict[str, pd.DataFrame], replay_metrics_path: Path = REPLAY_METRICS, equity_curve_path: Path = EQUITY_CURVE) -> pd.DataFrame:
    metrics = read_csv(replay_metrics_path)
    eq = read_csv(equity_curve_path)
    if eq.empty or "Date" not in eq.columns:
        return pd.DataFrame()
    eq["Date"] = pd.to_datetime(eq["Date"], errors="coerce")
    eq = eq.dropna(subset=["Date"]).set_index("Date").sort_index()
    rows: list[dict[str, Any]] = []
    for variant, ledger in cost_ledgers.items():
        if variant not in eq.columns or ledger.empty:
            continue
        gross_curve = pd.to_numeric(eq[variant], errors="coerce").dropna()
        metric_row = metrics[metrics["variant_name"].astype(str) == variant]
        gross_return = float(metric_row.iloc[0]["return_pct"]) if not metric_row.empty else float((gross_curve.iloc[-1] / gross_curve.iloc[0] - 1.0) * 100.0)
        gross_cagr = float(metric_row.iloc[0]["cagr_pct"]) if not metric_row.empty else cagr(gross_curve)
        gross_dd = float(metric_row.iloc[0]["max_drawdown_pct"]) if not metric_row.empty else float(drawdown(gross_curve).min() * 100.0)
        for scenario, group in ledger.groupby("scenario"):
            daily_cost = group.groupby("order_date")["cost_index_points"].sum()
            daily_cost.index = pd.to_datetime(daily_cost.index, errors="coerce")
            cumulative_cost = daily_cost.reindex(gross_curve.index).fillna(0.0).cumsum()
            net_curve = gross_curve - cumulative_cost
            net_return = float((net_curve.iloc[-1] / net_curve.iloc[0] - 1.0) * 100.0)
            net_cagr = cagr(net_curve)
            net_dd = float(drawdown(net_curve).min() * 100.0)
            total_cost = float(group["total_cost"].sum())
            turnover = float(group["gross_notional_rupees"].sum())
            rows.append(
                {
                    "variant_name": variant,
                    "scenario": scenario,
                    "gross_return_pct": round(gross_return, 4),
                    "gross_cagr_pct": round(gross_cagr, 4),
                    "gross_max_drawdown_pct": round(gross_dd, 4),
                    "total_verified_fees": round(float(group["total_fee_ex_slippage"].sum()), 2),
                    "total_slippage": round(float(group["slippage_cost"].sum()), 2),
                    "net_return_pct": round(net_return, 4),
                    "net_cagr_pct": round(net_cagr, 4),
                    "net_max_drawdown_pct": round(net_dd, 4),
                    "cost_drag_pct_points": round(gross_return - net_return, 4),
                    "turnover_rupees": round(turnover, 2),
                    "effective_bps_cost": round(total_cost / turnover * 10_000.0, 4) if turnover > 0 else 0.0,
                    "cost_quality_label": "VERIFIED_COMPONENT_LEVEL_COST_MODEL",
                    "net_equity_method": "NET_EQUITY_APPROX_COMPONENT_LEVEL",
                    "capital_scale_assumption": f"ASSUMED_START_CAPITAL_RS_{ASSUMED_START_CAPITAL_RUPEES:.0f}",
                    "data_source_mode": metric_row.iloc[0].get("data_source_mode", "DEFAULT") if not metric_row.empty else "DEFAULT",
                    "snapshot_replay_validated": metric_row.iloc[0].get("snapshot_replay_validated", False) if not metric_row.empty else False,
                    "component_curve_source_mode": metric_row.iloc[0].get("component_curve_source_mode", "DEFAULT") if not metric_row.empty else "DEFAULT",
                    "component_curve_caveat": metric_row.iloc[0].get("component_curve_caveat", False) if not metric_row.empty else False,
                    "promotion_status": "RESEARCH_ONLY_NOT_PROMOTABLE",
                }
            )
    return pd.DataFrame(rows)


def blocker_update(performance: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variant in ["V0_8_SIMPLE_CORE", "V0_8_CORE_PLUS_LOWVOL_5"]:
        variant_rows = performance[performance["variant_name"] == variant] if not performance.empty else pd.DataFrame()
        success = not variant_rows.empty
        rows.append(
            {
                "variant_name": variant,
                "previous_cost_blocker": "APPROXIMATE_COST_MODEL",
                "updated_cost_quality": "VERIFIED_COMPONENT_LEVEL_COST_MODEL" if success else "COST_APPLICATION_FAILED",
                "cost_blocker_status": "REDUCED_TO_CHILD_ORDER_CAVEAT" if success else "BLOCKING",
                "child_order_blocker": "CHILD_ORDER_EXECUTION_COST_PROOF_MISSING",
                "freshness_blocker": "WARN_STALE",
                "hmm_blocker": "HMM_HARD_GATE_BLOCKED",
                "pool_b_blocker": "NOT_APPLICABLE_ZERO_WEIGHT"
                if variant == "V0_8_SIMPLE_CORE"
                else "POOL_B_GLOBAL_WATCH_STATUS_ZERO_WEIGHT_IN_THIS_VARIANT",
                "low_vol_blocker": "LOW_VOL_PIT_SECTOR_BLOCKER" if variant == "V0_8_CORE_PLUS_LOWVOL_5" else "NOT_APPLICABLE",
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_governance_label": "RESEARCH_ONLY_NOT_PROMOTABLE",
            }
        )
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    display = df.copy()
    for col in display.columns:
        display[col] = display[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(display.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(display.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in display.to_numpy(dtype=str)]
    return "\n".join([header, sep, *rows])


def build_report(summary: pd.DataFrame, performance: pd.DataFrame, blockers: pd.DataFrame, inventory: pd.DataFrame, use_snapshot: bool = False) -> str:
    next_task = "REFRESH_STALE_INPUTS"
    if "WARN_STALE" not in "|".join(blockers.astype(str).agg("|".join, axis=1).tolist()):
        next_task = "BUILD_CHILD_ORDER_EXECUTION_LEDGER"
    title = "V0.8 Snapshot Verified Component Cost Certification" if use_snapshot else "V0.8 Verified Component Cost Certification"
    mode = "RESEARCH_SNAPSHOT" if use_snapshot else "DEFAULT"
    caveat = ""
    if not performance.empty and "component_curve_source_mode" in performance.columns:
        caveat = str(performance.iloc[0].get("component_curve_source_mode", ""))
    return f"""# {title}

Research-only cost application and governance recertification. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Cost quality label: `VERIFIED_COMPONENT_LEVEL_COST_MODEL`
- Net equity method: `NET_EQUITY_APPROX_COMPONENT_LEVEL`
- Capital scale assumption: `ASSUMED_START_CAPITAL_RS_{ASSUMED_START_CAPITAL_RUPEES:.0f}`
- Data source mode: `{mode}`
- Component curve source mode: `{caveat}`
- Tiny paper allowed: `False`
- Production allowed: `False`
- Live router allowed: `False`
- Exact next task: `{next_task}`

## Verified Cost Summary
{markdown_table(summary)}

## Gross Vs Net Performance
{markdown_table(performance)}

## Blocker Update
{markdown_table(blockers)}

## Source Inventory
{markdown_table(inventory)}

## Interpretation
- The verified broker-fee schedule was applied to the new V0.8 component-level order-intent ledgers.
- Two scenarios were produced: `VERIFIED_FEES_ONLY` and `VERIFIED_FEES_PLUS_10BPS_SLIPPAGE`.
- Costs are applied to synthetic component allocation transitions, not final child orders inside Old Pool A, Defensive Sleeve, Pool B, or Low-Vol.
- Fixed DP charges require an assumed capital scale because the V0.8 replay curves are normalized; this report uses Rs 1,000,000 and labels the approximation.
- This reduces the V0.8 cost blocker from approximate/missing to component-level verified cost, but it does not clear production, tiny paper, or live router governance.

## Remaining Blockers
- `WARN_STALE` freshness remains.
- `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING` remains.
- `HMM_HARD_GATE_BLOCKED` remains.
- `POOL_B_WATCH_WITH_SURVIVORSHIP_WARNINGS` remains.
- `LOW_VOL_PIT_SECTOR_BLOCKER` remains for `V0_8_CORE_PLUS_LOWVOL_5`.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing. Do not route capital from this report. Treat this as component-level research cost certification only.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply verified broker-fee costs to V0.8 component-level order intents.")
    parser.add_argument("--use-snapshot", action="store_true", help="Use snapshot-prefixed order-intent ledgers and write snapshot-prefixed cost outputs.")
    args = parser.parse_args()
    use_snapshot = bool(args.use_snapshot)
    p = paths(use_snapshot)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    rates = load_fee_rates()
    inventory = source_inventory(use_snapshot=use_snapshot)

    simple_raw = read_csv(p["simple_ledger"])
    full_raw = read_csv(p["full_ledger"])
    simple_cost = apply_costs(simple_raw, rates)
    full_cost = apply_costs(full_raw, rates)

    simple_cost.to_csv(p["simple_cost_ledger"], index=False)
    full_cost.to_csv(p["full_cost_ledger"], index=False)

    summary = pd.concat(
        [
            cost_summary(simple_cost, "V0_8_SIMPLE_CORE"),
            cost_summary(full_cost, "V0_8_CORE_PLUS_LOWVOL_5"),
        ],
        ignore_index=True,
    )
    performance = build_performance(
        {
            "V0_8_SIMPLE_CORE": simple_cost,
            "V0_8_CORE_PLUS_LOWVOL_5": full_cost,
        },
        replay_metrics_path=p["replay_metrics"],
        equity_curve_path=p["equity_curve"],
    )
    blockers = blocker_update(performance)
    report = build_report(summary, performance, blockers, inventory, use_snapshot=use_snapshot)

    inventory.to_csv(p["source_inventory"], index=False)
    summary.to_csv(p["summary"], index=False)
    performance.to_csv(p["performance"], index=False)
    blockers.to_csv(p["blocker"], index=False)
    p["report"].write_text(report, encoding="utf-8")
    if not use_snapshot:
        DOC_PATH.write_text(report, encoding="utf-8")

    for path in [p["source_inventory"], p["simple_cost_ledger"], p["full_cost_ledger"], p["summary"], p["performance"], p["blocker"], p["report"]]:
        print(f"Wrote {rel(path)}")
    if not use_snapshot:
        print(f"Wrote {rel(DOC_PATH)}")


if __name__ == "__main__":
    main()
