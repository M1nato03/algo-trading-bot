"""Build symbol-level child-order adapters for the execution-cost ledger.

Research/reporting only. Reads certified/research trade ledgers and runtime
Pool B files read-only, writes local reports, and does not call broker or
execution modules or mutate production/runtime state.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "execution_cost_ledger"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "SYMBOL_LEVEL_CHILD_ORDER_ADAPTERS.md"

OLD_POOL_A_TRADES = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
OLD_POOL_A_CERT_GOV = REPORTS / "governance" / "old_pool_a_shadow_baseline_certification_summary.csv"
OLD_POOL_A_CERT_DOC = ROOT / "docs" / "strategy_dossiers" / "OLD_POOL_A_PIT_CLEAN_SHADOW_BASELINE_CERTIFICATION.md"
DIP_BUYER_TRADES = ROOT / "dip_buyer_trades.json"
POOL_B_HISTORY = ROOT / "pool_b_history.json"
POOL_B_PRODUCTION_TRADES = REPORTS / "pool_b_production_replay" / "pool_b_production_trades.csv"
V08_SIMPLE_LEDGER = REPORTS / "governance" / "v0_8_snapshot_simple_core_replay_order_intent_ledger.csv"
V08_FULL_LEDGER = REPORTS / "governance" / "v0_8_snapshot_full_system_replay_order_intent_ledger.csv"
UNIVERSAL_SCHEMA = OUT_DIR / "child_order_schema_contract.csv"
V08_COMPONENT_LEDGER = OUT_DIR / "v0_8_child_order_execution_ledger.csv"
FEE_CONFIG = REPORTS / "turnover_cost" / "broker_fee_config_assumptions.csv"
FEE_VALIDATION = REPORTS / "turnover_cost" / "broker_fee_config_validation.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "symbol_level_adapter_source_inventory.csv"
SCHEMA_MAPPING_OUT = OUT_DIR / "symbol_level_adapter_schema_mapping.csv"
OLD_POOL_A_LEDGER_OUT = OUT_DIR / "old_pool_a_symbol_child_order_ledger.csv"
POOL_B_LEDGER_OUT = OUT_DIR / "pool_b_symbol_child_order_ledger.csv"
COMBINED_LEDGER_OUT = OUT_DIR / "combined_symbol_level_child_order_ledger.csv"
COST_SUMMARY_OUT = OUT_DIR / "symbol_level_child_order_cost_summary.csv"
READINESS_OUT = OUT_DIR / "symbol_level_child_order_governance_readiness.csv"
REPORT_OUT = OUT_DIR / "symbol_level_child_order_adapters_report.md"

SCENARIOS = {"VERIFIED_FEES_ONLY": 0.0, "VERIFIED_FEES_PLUS_10BPS_SLIPPAGE": 10.0}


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


def read_json(path: Path) -> Any:
    if not path.exists() or path.stat().st_size == 0:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def num(value: Any, default: float = 0.0) -> float:
    parsed = pd.to_numeric(value, errors="coerce")
    return float(parsed) if pd.notna(parsed) else default


def date_text(value: Any) -> str:
    parsed = pd.to_datetime(value, errors="coerce")
    return "" if pd.isna(parsed) else parsed.date().isoformat()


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
    return num(rows.iloc[0].get("value"), fallback)


def fee_contract_available() -> bool:
    config = read_csv(FEE_CONFIG)
    validation = read_csv(FEE_VALIDATION)
    required = {
        "brokerage",
        "STT",
        "transaction_charges_NSE",
        "SEBI_charges",
        "GST",
        "stamp_duty",
        "DP_charges",
        "slippage",
    }
    if config.empty or not required.issubset(set(config.get("fee_component", pd.Series(dtype=str)).astype(str))):
        return False
    return not validation.empty and validation.get("status", pd.Series(dtype=str)).astype(str).str.contains("PASS").any()


def fee_rates() -> dict[str, float]:
    config = read_csv(FEE_CONFIG)
    return {
        "brokerage": fee_value(config, "brokerage", 0.0),
        "stt_bps": fee_value(config, "STT", 10.0),
        "txn_nse_bps": fee_value(config, "transaction_charges_NSE", 0.307),
        "sebi_per_crore": fee_value(config, "SEBI_charges", 10.0),
        "stamp_bps": fee_value(config, "stamp_duty", 1.5),
        "gst_pct": fee_value(config, "GST", 18.0),
        "dp_per_sell_symbol_day": fee_value(config, "DP_charges", 15.34),
    }


def source_info_for_csv(path: Path, label: str) -> dict[str, Any]:
    df = read_csv(path)
    cols = set(df.columns.astype(str)) if not df.empty else set()
    return {
        "source_name": label,
        "path": rel(path),
        "exists": path.exists(),
        "row_count": int(len(df)),
        "columns": ",".join(df.columns.astype(str)) if not df.empty else "",
        "has_symbol": bool({"ticker", "symbol"}.intersection(cols)),
        "has_entry_date": "entry_date" in cols,
        "has_exit_date": "exit_date" in cols,
        "has_entry_price": "entry_price" in cols,
        "has_exit_price": "exit_price" in cols,
        "has_quantity_or_shares": bool({"shares", "quantity", "total_shares"}.intersection(cols)),
        "supports_symbol_level_child_orders": bool(
            {"entry_date", "ticker", "shares", "entry_price"}.issubset(cols)
            and ("exit_price" in cols or "exit_date" in cols)
        ),
        "caveat_blocker": "",
    }


def source_info_for_json(path: Path, label: str, key: str | None = None) -> dict[str, Any]:
    obj = read_json(path)
    rows: list[dict[str, Any]] = []
    if isinstance(obj, dict) and key and isinstance(obj.get(key), list):
        rows = obj.get(key, [])
    elif isinstance(obj, dict) and isinstance(obj.get("trades"), list):
        rows = obj.get("trades", [])
    elif isinstance(obj, list):
        rows = obj
    cols = set().union(*(row.keys() for row in rows[:50])) if rows else set()
    supports = {"entry_date", "entry_price", "shares"}.issubset(cols) and bool({"ticker", "symbol"}.intersection(cols))
    return {
        "source_name": label,
        "path": rel(path),
        "exists": path.exists(),
        "row_count": int(len(rows)),
        "columns": ",".join(sorted(cols)),
        "has_symbol": bool({"ticker", "symbol"}.intersection(cols)),
        "has_entry_date": "entry_date" in cols,
        "has_exit_date": "exit_date" in cols,
        "has_entry_price": "entry_price" in cols,
        "has_exit_price": "exit_price" in cols,
        "has_quantity_or_shares": bool({"shares", "quantity", "total_shares"}.intersection(cols)),
        "supports_symbol_level_child_orders": bool(supports),
        "caveat_blocker": "" if supports else "Missing symbol/date/price/share fields for true child orders.",
    }


def source_inventory() -> pd.DataFrame:
    rows = [
        source_info_for_csv(OLD_POOL_A_TRADES, "Old Pool A certified replay trades"),
        source_info_for_json(DIP_BUYER_TRADES, "Pool B dip_buyer_trades trade_history", "trade_history"),
        source_info_for_json(POOL_B_HISTORY, "Pool B history trades", "trades"),
        source_info_for_csv(POOL_B_PRODUCTION_TRADES, "Pool B production replay trades"),
        source_info_for_csv(V08_SIMPLE_LEDGER, "V0.8 Simple Core component order-intent ledger"),
        source_info_for_csv(V08_FULL_LEDGER, "V0.8 full-system component order-intent ledger"),
        source_info_for_csv(UNIVERSAL_SCHEMA, "Universal child-order schema contract"),
        source_info_for_csv(V08_COMPONENT_LEDGER, "V0.8 component-level child-order ledger"),
    ]
    for row in rows:
        if "V0.8" in row["source_name"]:
            row["supports_symbol_level_child_orders"] = False
            row["caveat_blocker"] = "V0.8 remains component-level derived, not symbol execution."
        if row["source_name"] == "Old Pool A certified replay trades" and row["supports_symbol_level_child_orders"]:
            row["caveat_blocker"] = "Certified archive reference only; symbol-level cost proof does not authorize execution."
        if row["source_name"] == "Pool B history trades" and row["supports_symbol_level_child_orders"]:
            row["caveat_blocker"] = "Runtime-derived Pool B history read-only; Pool B remains WATCH."
    return pd.DataFrame(rows)


def schema_mapping() -> pd.DataFrame:
    rows = [
        ("Old Pool A", "strategy_id", "OLD_POOL_A", "constant"),
        ("Old Pool A", "component", "OLD_POOL_A_REFERENCE", "constant"),
        ("Old Pool A", "source_variant", "OLD_POOL_A_SYMBOL_LEVEL_FROM_CERTIFIED_TRADE_LEDGER", "constant"),
        ("Old Pool A", "trade_id", "row index / ticker dates", "derived"),
        ("Old Pool A", "date", "entry_date for BUY; exit_date for SELL", "source"),
        ("Old Pool A", "symbol_or_asset", "ticker", "source"),
        ("Old Pool A", "quantity_or_units", "shares", "source"),
        ("Old Pool A", "price", "entry_price or exit_price", "source"),
        ("Pool B", "strategy_id", "POOL_B", "constant"),
        ("Pool B", "component", "POOL_B_RECOVERY", "constant"),
        ("Pool B", "source_variant", "POOL_B_SYMBOL_LEVEL_FROM_HISTORY_LEDGER", "constant"),
        ("Pool B", "trade_id", "trade_id", "source"),
        ("Pool B", "date", "entry_date for BUY; exit_date for SELL", "source"),
        ("Pool B", "symbol_or_asset", "ticker or symbol", "source"),
        ("Pool B", "quantity_or_units", "shares", "source"),
        ("Pool B", "price", "entry_price or exit_price", "source"),
    ]
    return pd.DataFrame(rows, columns=["adapter", "universal_field", "source_field_or_value", "mapping_type"])


def base_order(
    strategy_id: str,
    component: str,
    source_variant: str,
    trade_id: str,
    order_id: str,
    date: str,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    source_file: Path,
    caveat: str,
) -> dict[str, Any]:
    turnover = abs(quantity * price)
    return {
        "strategy_id": strategy_id,
        "component": component,
        "source_variant": source_variant,
        "trade_id": trade_id,
        "order_id": order_id,
        "date": date,
        "symbol_or_asset": symbol,
        "side": side,
        "quantity_or_units": quantity,
        "price": price,
        "gross_turnover": turnover,
        "gross_notional_before": "",
        "gross_notional_after": "",
        "data_source_mode": "CERTIFIED_RESEARCH_LEDGER",
        "source_file": rel(source_file),
        "child_order_level": "SYMBOL_LEVEL",
        "caveat": caveat,
    }


def old_pool_a_orders() -> pd.DataFrame:
    df = read_csv(OLD_POOL_A_TRADES)
    required = {"entry_date", "exit_date", "ticker", "shares", "entry_price", "exit_price"}
    if df.empty or not required.issubset(set(df.columns.astype(str))):
        return pd.DataFrame()
    rows: list[dict[str, Any]] = []
    for idx, row in df.iterrows():
        ticker = str(row.get("ticker", "")).strip()
        shares = num(row.get("shares"))
        entry_price = num(row.get("entry_price"))
        exit_price = num(row.get("exit_price"))
        entry_date = date_text(row.get("entry_date"))
        exit_date = date_text(row.get("exit_date"))
        if not ticker or shares <= 0 or entry_price <= 0 or not entry_date:
            continue
        trade_id = f"OLD_POOL_A:{idx}:{ticker}:{entry_date}"
        caveat = "Old Pool A is certified archive reference only; not execution authority."
        rows.append(base_order("OLD_POOL_A", "OLD_POOL_A_REFERENCE", "OLD_POOL_A_SYMBOL_LEVEL_FROM_CERTIFIED_TRADE_LEDGER", trade_id, f"{trade_id}:BUY", entry_date, ticker, "BUY", shares, entry_price, OLD_POOL_A_TRADES, caveat))
        if exit_price > 0 and exit_date:
            rows.append(base_order("OLD_POOL_A", "OLD_POOL_A_REFERENCE", "OLD_POOL_A_SYMBOL_LEVEL_FROM_CERTIFIED_TRADE_LEDGER", trade_id, f"{trade_id}:SELL", exit_date, ticker, "SELL", shares, exit_price, OLD_POOL_A_TRADES, caveat))
    return pd.DataFrame(rows)


def pool_b_history_rows() -> list[dict[str, Any]]:
    obj = read_json(POOL_B_HISTORY)
    if isinstance(obj, dict) and isinstance(obj.get("trades"), list):
        return obj["trades"]
    obj = read_json(DIP_BUYER_TRADES)
    if isinstance(obj, dict) and isinstance(obj.get("trade_history"), list):
        return obj["trade_history"]
    return []


def pool_b_orders() -> pd.DataFrame:
    rows_in = pool_b_history_rows()
    rows: list[dict[str, Any]] = []
    for idx, row in enumerate(rows_in):
        symbol = str(row.get("ticker") or row.get("symbol") or "").strip()
        if symbol.endswith(".NS"):
            symbol = symbol[:-3]
        shares = num(row.get("shares"))
        entry_price = num(row.get("entry_price"))
        exit_price = num(row.get("exit_price"))
        entry_date = date_text(row.get("entry_date"))
        exit_date = date_text(row.get("exit_date"))
        trade_id = str(row.get("trade_id") or f"POOL_B:{idx}:{symbol}:{entry_date}")
        if not symbol or shares <= 0 or entry_price <= 0 or not entry_date:
            continue
        caveat = "Pool B history is read-only runtime/research evidence; Pool B remains WATCH."
        rows.append(base_order("POOL_B", "POOL_B_RECOVERY", "POOL_B_SYMBOL_LEVEL_FROM_HISTORY_LEDGER", trade_id, f"{trade_id}:BUY", entry_date, symbol, "BUY", shares, entry_price, POOL_B_HISTORY, caveat))
        if exit_price > 0 and exit_date:
            rows.append(base_order("POOL_B", "POOL_B_RECOVERY", "POOL_B_SYMBOL_LEVEL_FROM_HISTORY_LEDGER", trade_id, f"{trade_id}:SELL", exit_date, symbol, "SELL", shares, exit_price, POOL_B_HISTORY, caveat))
    return pd.DataFrame(rows)


def apply_costs(base: pd.DataFrame) -> pd.DataFrame:
    if base.empty or not fee_contract_available():
        return pd.DataFrame()
    rates = fee_rates()
    outputs: list[pd.DataFrame] = []
    for scenario, slippage_bps in SCENARIOS.items():
        df = base.copy()
        df["scenario"] = scenario
        gross = pd.to_numeric(df["gross_turnover"], errors="coerce").fillna(0.0).abs()
        side = df["side"].astype(str).str.upper()
        is_buy = side.str.contains("BUY")
        is_sell = side.str.contains("SELL")
        df["brokerage"] = 0.0
        df["stt"] = gross * rates["stt_bps"] / 10_000.0
        df["exchange_transaction_charges"] = gross * rates["txn_nse_bps"] / 10_000.0
        df["sebi_charges"] = gross * (rates["sebi_per_crore"] / 10_000_000.0)
        df["stamp_duty"] = gross.where(is_buy, 0.0) * rates["stamp_bps"] / 10_000.0
        sell_key = df["scenario"].astype(str) + "|" + df["source_variant"].astype(str) + "|" + df["date"].astype(str) + "|" + df["symbol_or_asset"].astype(str)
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
        outputs.append(df)
    out = pd.concat(outputs, ignore_index=True) if outputs else pd.DataFrame()
    money_cols = [
        "gross_turnover",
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
    if not out.empty:
        out[money_cols] = out[money_cols].round(4)
    return out


def cost_summary(ledger: pd.DataFrame) -> pd.DataFrame:
    if ledger.empty:
        return pd.DataFrame()
    rows = []
    for (source_variant, component, scenario), group in ledger.groupby(["source_variant", "component", "scenario"]):
        gross = float(group["gross_turnover"].sum())
        fees = float(group["total_fees"].sum())
        slip = float(group["slippage_cost"].sum())
        total = float(group["total_execution_cost"].sum())
        rows.append(
            {
                "source_variant": source_variant,
                "component": component,
                "scenario": scenario,
                "order_rows": int(len(group)),
                "gross_turnover": round(gross, 2),
                "total_verified_fees": round(fees, 2),
                "total_slippage": round(slip, 2),
                "total_execution_cost": round(total, 2),
                "effective_cost_bps": round(total / gross * 10_000.0, 4) if gross else 0.0,
                "child_order_level": "SYMBOL_LEVEL",
            }
        )
    return pd.DataFrame(rows)


def readiness(old_ledger: pd.DataFrame, pool_b_ledger: pd.DataFrame, combined: pd.DataFrame) -> pd.DataFrame:
    old_ready = not old_ledger.empty
    pool_b_ready = not pool_b_ledger.empty
    created = old_ready or pool_b_ready
    if not created:
        proof = "SYMBOL_LEVEL_PROOF_BLOCKED"
        v08 = "NOT_CLEARED_SYMBOL_LEVEL_MISSING"
        next_task = "STOP_AT_COMPONENT_LEVEL_FOR_V0_8"
    else:
        proof = "SYMBOL_LEVEL_PROOF_AVAILABLE_FOR_SOME_COMPONENTS"
        v08 = "NOT_CLEARED_SYMBOL_LEVEL_MISSING"
        next_task = "RECERTIFY_COST_BLOCKER_WITH_SYMBOL_LEVEL_COMPONENTS"
    return pd.DataFrame(
        [
            {
                "symbol_level_adapters_created": created,
                "old_pool_a_symbol_level_ready": old_ready,
                "pool_b_symbol_level_ready": pool_b_ready,
                "combined_symbol_level_ledger_created": not combined.empty,
                "verified_fee_model_applied": bool(not combined.empty and fee_contract_available()),
                "child_order_execution_cost_proof_status": proof,
                "v0_8_blocker_status": v08,
                "v0_8_child_order_level": "COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION",
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "exact_next_task": next_task,
                "hard_warning": "This does not authorize live trading, broker execution, tiny paper, or production routing.",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )


def build_report(inventory: pd.DataFrame, mapping: pd.DataFrame, old_ledger: pd.DataFrame, pool_b_ledger: pd.DataFrame, combined: pd.DataFrame, summary: pd.DataFrame, ready: pd.DataFrame) -> str:
    row = ready.iloc[0].to_dict() if not ready.empty else {}
    blocked = inventory[~inventory["supports_symbol_level_child_orders"].astype(bool)]
    return f"""# Symbol-Level Child-Order Adapters

Research-only symbol-level child-order adapter work. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Symbol-level adapters created: `{row.get('symbol_level_adapters_created', False)}`
- Old Pool A symbol-level ready: `{row.get('old_pool_a_symbol_level_ready', False)}`
- Pool B symbol-level ready: `{row.get('pool_b_symbol_level_ready', False)}`
- Combined symbol-level ledger created: `{row.get('combined_symbol_level_ledger_created', False)}`
- Verified fee model applied: `{row.get('verified_fee_model_applied', False)}`
- Child-order execution-cost proof status: `{row.get('child_order_execution_cost_proof_status', '')}`
- V0.8 blocker status: `{row.get('v0_8_blocker_status', '')}`
- V0.8 child-order level remains: `{row.get('v0_8_child_order_level', '')}`
- Tiny paper allowed: `{row.get('tiny_paper_allowed', False)}`
- Production allowed: `{row.get('production_allowed', False)}`
- Live router allowed: `{row.get('live_router_allowed', False)}`
- Exact next task: `{row.get('exact_next_task', '')}`

## Sources
{markdown_table(inventory)}

## Schema Mapping
{markdown_table(mapping)}

## True Symbol-Level Ledgers Created
- Old Pool A rows: `{len(old_ledger)}`
- Pool B rows: `{len(pool_b_ledger)}`
- Combined rows: `{len(combined)}`

## Blocked Or Non-Symbol Sources
{markdown_table(blocked)}

## Cost Summary
{markdown_table(summary)}

## Governance Readiness
{markdown_table(ready)}

## V0.8 Interpretation
V0.8 remains `COMPONENT_LEVEL_DERIVED_NOT_SYMBOL_EXECUTION`. The symbol-level adapters prove that some component source ledgers can emit true symbol-level orders, but they do not make V0.8 itself symbol-level because V0.8 still consumes component proxy transitions.

## Arena Readiness
Future strategy arena candidates can now be required to export symbol-level child-order rows in the universal contract. Component-level rows remain acceptable for rough research comparison, but they cannot clear execution-cost proof.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    inventory = source_inventory()
    mapping = schema_mapping()
    old_base = old_pool_a_orders()
    pool_b_base = pool_b_orders()
    old_ledger = apply_costs(old_base)
    pool_b_ledger = apply_costs(pool_b_base)
    combined = pd.concat([old_ledger, pool_b_ledger], ignore_index=True) if not old_ledger.empty or not pool_b_ledger.empty else pd.DataFrame()
    summary = cost_summary(combined)
    ready = readiness(old_ledger, pool_b_ledger, combined)
    report = build_report(inventory, mapping, old_ledger, pool_b_ledger, combined, summary, ready)

    inventory.to_csv(SOURCE_INVENTORY_OUT, index=False)
    mapping.to_csv(SCHEMA_MAPPING_OUT, index=False)
    if not old_ledger.empty:
        old_ledger.to_csv(OLD_POOL_A_LEDGER_OUT, index=False)
    if not pool_b_ledger.empty:
        pool_b_ledger.to_csv(POOL_B_LEDGER_OUT, index=False)
    combined.to_csv(COMBINED_LEDGER_OUT, index=False)
    summary.to_csv(COST_SUMMARY_OUT, index=False)
    ready.to_csv(READINESS_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    for path in [
        SOURCE_INVENTORY_OUT,
        SCHEMA_MAPPING_OUT,
        OLD_POOL_A_LEDGER_OUT,
        POOL_B_LEDGER_OUT,
        COMBINED_LEDGER_OUT,
        COST_SUMMARY_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_PATH,
    ]:
        if path.exists():
            print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
