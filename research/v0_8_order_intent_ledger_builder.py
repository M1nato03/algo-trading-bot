"""Build research-only V0.8 order-intent ledgers and cost-readiness audits.

This script writes reports only. It does not import broker/execution modules,
place orders, mutate production JSON state, or change live scanner/router logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "governance"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_ORDER_INTENT_LEDGER.md"

SOURCE_INVENTORY_OUT = OUT_DIR / "v0_8_order_intent_source_inventory.csv"
SIMPLE_LEDGER_OUT = OUT_DIR / "v0_8_simple_core_order_intent_ledger.csv"
FULL_LEDGER_OUT = OUT_DIR / "v0_8_full_system_order_intent_ledger.csv"
FIELD_QUALITY_OUT = OUT_DIR / "v0_8_order_intent_field_quality_audit.csv"
READINESS_OUT = OUT_DIR / "v0_8_order_intent_cost_application_readiness.csv"
REPORT_OUT = OUT_DIR / "v0_8_order_intent_ledger_report.md"

V08_SHADOW_LEDGER = REPORTS / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_ledger.csv"
V08_SHADOW_POSITIONS = REPORTS / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_positions.csv"
V08_DAILY_MTM = REPORTS / "v0_8_simple_core_shadow" / "v0_8_simple_core_shadow_daily_mtm.csv"
V08_FULL_EQUITY = REPORTS / "full_system_replay" / "full_system_v0_8_equity_curve.csv"
V08_FULL_COMPONENTS = REPORTS / "full_system_replay" / "full_system_v0_8_component_contribution.csv"
V08_FULL_ALLOCATION = REPORTS / "full_system_replay" / "full_system_v0_8_allocation_summary.csv"
V08_FULL_COST_SUMMARY = REPORTS / "full_system_replay" / "full_system_v0_8_cost_adjusted_summary.csv"
OLD_POOL_A_TRADES = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
POOL_B_TRADES = REPORTS / "pool_b_production_replay" / "pool_b_production_trades.csv"
POOL_B_FEE_SUMMARY = REPORTS / "pool_b_certification" / "pool_b_fee_adjusted_canonical_summary.csv"
LOW_VOL_TURNOVER = REPORTS / "sector_rotation_rebalance" / "low_vol_rebalance_turnover.csv"
CONSOLIDATED_COST_LEDGER = REPORTS / "turnover_cost" / "order_intent_ledger.csv"
BROKER_FEE_VALIDATION = REPORTS / "turnover_cost" / "broker_fee_config_validation.csv"
BROKER_FEE_ASSUMPTIONS = REPORTS / "turnover_cost" / "broker_fee_config_assumptions.csv"
ORDER_INTENT_COST_ESTIMATE = REPORTS / "turnover_cost" / "order_intent_cost_estimate.csv"
HMM_COST_AUDIT = REPORTS / "governance" / "hmm_v0_8_verified_cost_application_audit.csv"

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

ORDER_REQUIRED_FIELDS = {"order_date", "symbol", "side", "quantity", "price", "gross_value"}
EXECUTABLE_SIDES = {"BUY", "SELL"}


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


def date_str(value: Any) -> str:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return ""
    return parsed.strftime("%Y-%m-%d")


def num(value: Any) -> float:
    parsed = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(parsed):
        return float("nan")
    return float(parsed)


def format_num(value: float) -> str:
    if pd.isna(value):
        return ""
    return f"{value:.2f}"


def latest_date(df: pd.DataFrame) -> str:
    if df.empty:
        return ""
    candidates = [
        "date",
        "Date",
        "run_date",
        "signal_date",
        "order_date",
        "entry_date",
        "exit_date",
        "reference_price_date",
        "max_date",
        "latest_data_date",
    ]
    values: list[pd.Timestamp] = []
    for col in candidates:
        if col in df.columns:
            parsed = pd.to_datetime(df[col], errors="coerce").dropna()
            if not parsed.empty:
                values.append(parsed.max())
    return max(values).strftime("%Y-%m-%d") if values else ""


def min_date(df: pd.DataFrame) -> str:
    if df.empty:
        return ""
    values: list[pd.Timestamp] = []
    for col in ("date", "Date", "run_date", "signal_date", "order_date", "entry_date", "reference_price_date"):
        if col in df.columns:
            parsed = pd.to_datetime(df[col], errors="coerce").dropna()
            if not parsed.empty:
                values.append(parsed.min())
    return min(values).strftime("%Y-%m-%d") if values else ""


def symbol_count(df: pd.DataFrame) -> int:
    for col in ("symbol", "ticker", "Symbol", "Ticker"):
        if col in df.columns:
            return int(df[col].dropna().astype(str).nunique())
    return 0


def safe_columns(df: pd.DataFrame) -> str:
    if df.empty:
        return ""
    return "|".join(str(c) for c in df.columns)


def required_order_field_status(df: pd.DataFrame) -> tuple[str, str]:
    if df.empty:
        return "NO_ROWS", "No readable rows."
    if {"entry_date", "exit_date", "ticker", "shares", "entry_price", "exit_price", "entry_value", "exit_value"}.issubset(df.columns):
        return "DERIVABLE_PAIRED_TRADE_FIELDS", "entry/exit trade replay can be expanded into buy/sell order intents."
    lower_cols = {str(c).lower(): c for c in df.columns}
    synonyms = {
        "order_date": {"order_date", "date", "entry_date", "run_date"},
        "symbol": {"symbol", "ticker"},
        "side": {"side", "action", "shadow_action"},
        "quantity": {"quantity", "shares", "shadow_quantity"},
        "price": {"price", "entry_price", "reference_price"},
        "gross_value": {"gross_value", "gross_notional", "trade_value", "entry_value", "target_notional"},
    }
    missing = []
    present = []
    for canonical, choices in synonyms.items():
        found = sorted(choices.intersection(lower_cols))
        if found:
            present.append(canonical)
        else:
            missing.append(canonical)
    if not missing and "shadow_action" in lower_cols and "side" not in lower_cols and "action" not in lower_cols:
        actions = df[lower_cols["shadow_action"]].fillna("").astype(str).str.upper()
        if not actions.str.contains("BUY|SELL|EXIT", regex=True).any():
            return "HAS_TARGET_FIELDS_NOT_EXECUTABLE", "shadow target rows have quantity/price/notional but no buy/sell transition."
    status = "HAS_ORDER_INTENT_FIELDS" if not missing else "MISSING_ORDER_INTENT_FIELDS"
    return status, "present=" + ",".join(present) + "; missing=" + ",".join(missing)


def build_source_inventory() -> pd.DataFrame:
    candidates = [
        ("V0.8 Simple Core", "shadow target ledger", V08_SHADOW_LEDGER, "target positions, not executable transitions"),
        ("V0.8 Simple Core", "shadow positions", V08_SHADOW_POSITIONS, "target positions, not executable transitions"),
        ("V0.8 Simple Core", "daily MTM", V08_DAILY_MTM, "valuation history, not order intent"),
        ("Current Full-System Baseline", "equity curve", V08_FULL_EQUITY, "aggregate equity curve"),
        ("Current Full-System Baseline", "component contribution", V08_FULL_COMPONENTS, "aggregate component contribution"),
        ("Current Full-System Baseline", "allocation summary", V08_FULL_ALLOCATION, "aggregate allocation summary"),
        ("Current Full-System Baseline", "approx cost summary", V08_FULL_COST_SUMMARY, "aggregate approximate costs"),
        ("Old Pool A Reference", "trade replay", OLD_POOL_A_TRADES, "trade-level entries/exits"),
        ("Pool B Canonical", "production replay trades", POOL_B_TRADES, "trade-level buys/sells"),
        ("Pool B Canonical", "fee-adjusted summary", POOL_B_FEE_SUMMARY, "already fee-adjusted summary"),
        ("Low-Vol Diagnostic", "rebalance turnover", LOW_VOL_TURNOVER, "summary-level turnover only"),
        ("Existing Cost Model", "order intent ledger", CONSOLIDATED_COST_LEDGER, "existing cross-engine cost ledger"),
        ("Existing Cost Model", "broker fee validation", BROKER_FEE_VALIDATION, "verified fee config audit"),
        ("Existing Cost Model", "broker fee assumptions", BROKER_FEE_ASSUMPTIONS, "fee assumption table"),
        ("Existing Cost Model", "cost estimate", ORDER_INTENT_COST_ESTIMATE, "verified-fee plus slippage estimate"),
        ("Governance", "HMM/V0.8 cost audit", HMM_COST_AUDIT, "prior readiness blocker audit"),
    ]
    rows: list[dict[str, Any]] = []
    for component, source_type, path, notes in candidates:
        df = read_csv(path)
        field_status, field_notes = required_order_field_status(df)
        rows.append(
            {
                "strategy_component": component,
                "source_type": source_type,
                "source_file": rel(path),
                "exists": path.exists(),
                "row_count": int(len(df)),
                "column_count": int(len(df.columns)) if not df.empty else 0,
                "columns": safe_columns(df),
                "min_date": min_date(df),
                "max_date": latest_date(df),
                "symbol_count": symbol_count(df),
                "field_status": field_status,
                "sufficient_for_order_intent_cost_model": field_status in {"HAS_ORDER_INTENT_FIELDS", "DERIVABLE_PAIRED_TRADE_FIELDS"},
                "notes": f"{notes}; {field_notes}",
            }
        )
    return pd.DataFrame(rows)


def normalize_shadow_side(action: Any) -> str:
    text = str(action or "").upper()
    if "BUY" in text:
        return "BUY"
    if "SELL" in text or "EXIT" in text:
        return "SELL"
    if "HOLD" in text:
        return "HOLD"
    return "UNKNOWN"


def build_simple_core_ledger() -> pd.DataFrame:
    df = read_csv(V08_SHADOW_LEDGER)
    rows: list[dict[str, Any]] = []
    for idx, row in df.iterrows():
        side = normalize_shadow_side(row.get("shadow_action"))
        qty = num(row.get("shadow_quantity"))
        price = num(row.get("reference_price"))
        gross = num(row.get("target_notional"))
        if pd.isna(gross) and pd.notna(qty) and pd.notna(price):
            gross = abs(qty * price)
        confidence = "MEDIUM_NON_EXECUTABLE_SHADOW_TARGET"
        notes = "Shadow target position row. It has quantity/price/notional but no executable transition from prior holdings."
        if side in EXECUTABLE_SIDES:
            confidence = "LOW_DERIVED_FROM_SHADOW_ACTION"
            notes = "Side derived from shadow_action; verify against component trade transition before cost application."
        rows.append(
            {
                "strategy_component": str(row.get("sleeve", "V0_8_SIMPLE_CORE")),
                "variant_name": "V0_8_SIMPLE_CORE_SHADOW_COMPARATOR",
                "signal_date": date_str(row.get("run_date")),
                "order_date": date_str(row.get("run_date")),
                "symbol": str(row.get("symbol", "")).strip(),
                "side": side,
                "quantity": format_num(qty),
                "price": format_num(price),
                "gross_value": format_num(gross),
                "order_type": "SHADOW_TARGET_HOLD_NON_EXECUTABLE" if side == "HOLD" else "SHADOW_ACTION_DERIVED_REQUIRES_REVIEW",
                "exit_reason": "",
                "source_trade_id": "",
                "source_row_id": idx,
                "source_file": rel(V08_SHADOW_LEDGER),
                "confidence": confidence,
                "notes": notes,
            }
        )
    return pd.DataFrame(rows, columns=LEDGER_COLUMNS)


def build_full_system_ledger() -> pd.DataFrame:
    # Current V0.8 full-system artifacts are aggregate equity/allocation/component
    # summaries. They do not expose component-level buy/sell order transitions.
    return pd.DataFrame(columns=LEDGER_COLUMNS)


def executable_ready(df: pd.DataFrame) -> tuple[bool, str]:
    if df.empty:
        return False, "NO_ORDER_INTENT_ROWS"
    missing_by_row = []
    for col in ["order_date", "symbol", "side", "quantity", "price", "gross_value"]:
        if col not in df.columns:
            return False, f"MISSING_COLUMN_{col.upper()}"
        values = df[col].fillna("").astype(str).str.strip()
        if (values == "").any():
            missing_by_row.append(col)
    side = df["side"].fillna("").astype(str).str.upper()
    executable = side.isin(EXECUTABLE_SIDES)
    if not executable.any():
        return False, "NO_EXECUTABLE_BUY_SELL_ROWS"
    if missing_by_row:
        return False, "MISSING_ROW_FIELDS_" + ",".join(missing_by_row)
    return True, "READY_FOR_VERIFIED_COST_MODEL"


def build_field_quality(simple: pd.DataFrame, full: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for ledger_name, df, blocker_if_empty in [
        ("V0_8_SIMPLE_CORE", simple, "COST_VERIFICATION_BLOCKED_MISSING_EXECUTABLE_TRANSITIONS"),
        ("V0_8_FULL_SYSTEM", full, "COST_VERIFICATION_BLOCKED_MISSING_COMPONENT_TRADES"),
    ]:
        ready, blocker = executable_ready(df)
        side = df["side"].fillna("").astype(str).str.upper() if "side" in df.columns else pd.Series(dtype=str)
        rows.append(
            {
                "ledger_name": ledger_name,
                "row_count": int(len(df)),
                "executable_buy_sell_rows": int(side.isin(EXECUTABLE_SIDES).sum()) if not side.empty else 0,
                "hold_or_non_executable_rows": int((~side.isin(EXECUTABLE_SIDES)).sum()) if not side.empty else 0,
                "rows_with_order_date": int((df.get("order_date", pd.Series(dtype=str)).fillna("").astype(str).str.strip() != "").sum()) if not df.empty else 0,
                "rows_with_symbol": int((df.get("symbol", pd.Series(dtype=str)).fillna("").astype(str).str.strip() != "").sum()) if not df.empty else 0,
                "rows_with_quantity": int((df.get("quantity", pd.Series(dtype=str)).fillna("").astype(str).str.strip() != "").sum()) if not df.empty else 0,
                "rows_with_price": int((df.get("price", pd.Series(dtype=str)).fillna("").astype(str).str.strip() != "").sum()) if not df.empty else 0,
                "rows_with_gross_value": int((df.get("gross_value", pd.Series(dtype=str)).fillna("").astype(str).str.strip() != "").sum()) if not df.empty else 0,
                "cost_model_ready": ready,
                "blocker": blocker if not ready else "",
                "fallback_blocker_if_empty": blocker_if_empty,
                "notes": "HOLD rows are preserved for audit but are not fee-chargeable order intents."
                if ledger_name == "V0_8_SIMPLE_CORE"
                else "Aggregate full-system artifacts do not expose component-level order transitions.",
            }
        )
    return pd.DataFrame(rows)


def verified_cost_model_available() -> tuple[bool, str]:
    validation = read_csv(BROKER_FEE_VALIDATION)
    assumptions = read_csv(BROKER_FEE_ASSUMPTIONS)
    if validation.empty or assumptions.empty:
        return False, "BROKER_FEE_CONFIG_MISSING"
    status_text = "|".join(validation.astype(str).agg("|".join, axis=1).tolist())
    has_pass = "PASS" in status_text
    has_verified = assumptions.astype(str).apply(lambda s: s.str.contains("VERIFIED_OFFICIAL_SOURCE", case=False, na=False)).any().any()
    if has_pass and has_verified:
        return True, "VERIFIED_ZERODHA_DELIVERY_FEE_CONFIG_AVAILABLE"
    return False, "BROKER_FEE_CONFIG_NOT_VERIFIED"


def existing_cost_reference() -> dict[str, Any]:
    df = read_csv(ORDER_INTENT_COST_ESTIMATE)
    if df.empty:
        return {
            "verified_fee_cost_reference": "",
            "assumption_only_slippage_reference": "",
            "total_estimated_cost_reference": "",
            "effective_cost_bps_reference": "",
        }
    row = df.iloc[0]
    return {
        "verified_fee_cost_reference": row.get("total_verified_fee_cost", ""),
        "assumption_only_slippage_reference": row.get("total_assumption_cost", ""),
        "total_estimated_cost_reference": row.get("total_estimated_cost", ""),
        "effective_cost_bps_reference": row.get("total_estimated_cost_bps", ""),
    }


def build_readiness(simple: pd.DataFrame, full: pd.DataFrame) -> pd.DataFrame:
    model_ok, model_status = verified_cost_model_available()
    ref = existing_cost_reference()
    simple_ready, simple_blocker = executable_ready(simple)
    full_ready, full_blocker = executable_ready(full)
    rows = [
        {
            "target": "V0.8 Simple Core",
            "variant_or_engine": "V0_8_SIMPLE_CORE_SHADOW_COMPARATOR",
            "verified_cost_model_available": model_ok,
            "verified_cost_model_status": model_status,
            "order_intent_ledger": rel(SIMPLE_LEDGER_OUT),
            "order_intent_ledger_available": not simple.empty,
            "executable_order_intent_rows": int(simple["side"].astype(str).str.upper().isin(EXECUTABLE_SIDES).sum()) if not simple.empty else 0,
            "can_apply_verified_costs": bool(model_ok and simple_ready),
            "cost_verification_status": "COST_VERIFICATION_BLOCKED_MISSING_EXECUTABLE_TRANSITIONS" if not simple_ready else "READY_TO_APPLY_VERIFIED_COST_MODEL",
            "missing_fields_or_blocker": simple_blocker,
            "next_required_input": "component-level buy/sell transition ledger with date, symbol, side, quantity, price, gross value",
            **ref,
        },
        {
            "target": "Current Full-System Baseline",
            "variant_or_engine": "FULL_SYSTEM_V0_8",
            "verified_cost_model_available": model_ok,
            "verified_cost_model_status": model_status,
            "order_intent_ledger": rel(FULL_LEDGER_OUT),
            "order_intent_ledger_available": not full.empty,
            "executable_order_intent_rows": int(full["side"].astype(str).str.upper().isin(EXECUTABLE_SIDES).sum()) if not full.empty else 0,
            "can_apply_verified_costs": bool(model_ok and full_ready),
            "cost_verification_status": "COST_VERIFICATION_BLOCKED_MISSING_COMPONENT_TRADES" if not full_ready else "READY_TO_APPLY_VERIFIED_COST_MODEL",
            "missing_fields_or_blocker": full_blocker,
            "next_required_input": "separated component trade ledger for Old Pool A, defensive sleeve, Pool B watch cap, Low-Vol diagnostics, and router reallocations",
            **ref,
        },
        {
            "target": "Old Pool A Reference",
            "variant_or_engine": "OLD_POOL_A_REFERENCE",
            "verified_cost_model_available": model_ok,
            "verified_cost_model_status": model_status,
            "order_intent_ledger": rel(OLD_POOL_A_TRADES),
            "order_intent_ledger_available": OLD_POOL_A_TRADES.exists(),
            "executable_order_intent_rows": "",
            "can_apply_verified_costs": bool(model_ok and OLD_POOL_A_TRADES.exists()),
            "cost_verification_status": "REFERENCE_LEDGER_AVAILABLE_NOT_REAPPLIED_HERE",
            "missing_fields_or_blocker": "",
            "next_required_input": "none for reference replay; keep reference-only governance label",
            **ref,
        },
        {
            "target": "Pool B Canonical",
            "variant_or_engine": "B_RECOVERY_TREND",
            "verified_cost_model_available": model_ok,
            "verified_cost_model_status": model_status,
            "order_intent_ledger": rel(POOL_B_TRADES),
            "order_intent_ledger_available": POOL_B_TRADES.exists(),
            "executable_order_intent_rows": "",
            "can_apply_verified_costs": bool(model_ok and POOL_B_TRADES.exists()),
            "cost_verification_status": "ALREADY_FEE_ADJUSTED_OR_READY_FOR_REUSE",
            "missing_fields_or_blocker": "",
            "next_required_input": "none for canonical Pool B fee-adjusted replay; Pool B remains WATCH",
            **ref,
        },
        {
            "target": "Low-Vol Diagnostic",
            "variant_or_engine": "LOW_VOL_SECTOR_ROTATION",
            "verified_cost_model_available": model_ok,
            "verified_cost_model_status": model_status,
            "order_intent_ledger": rel(LOW_VOL_TURNOVER),
            "order_intent_ledger_available": LOW_VOL_TURNOVER.exists(),
            "executable_order_intent_rows": 0,
            "can_apply_verified_costs": False,
            "cost_verification_status": "COST_VERIFICATION_BLOCKED_MISSING_FIELDS",
            "missing_fields_or_blocker": "SUMMARY_TURNOVER_ONLY_NO_SYMBOL_LEVEL_ORDERS",
            "next_required_input": "sector rotation component order-intent ledger",
            **ref,
        },
    ]
    return pd.DataFrame(rows)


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


def build_report(inventory: pd.DataFrame, simple: pd.DataFrame, full: pd.DataFrame, field_quality: pd.DataFrame, readiness: pd.DataFrame) -> str:
    simple_row = readiness[readiness["target"] == "V0.8 Simple Core"].iloc[0]
    full_row = readiness[readiness["target"] == "Current Full-System Baseline"].iloc[0]
    final_label = "COST_VERIFICATION_GAP_REMAINS"
    next_task = "REFRESH_BACKTEST_WITH_ORDER_INTENT_OUTPUT"
    return f"""# V0.8 Order-Intent Ledger

Research-only cost-readiness audit. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Final label: `{final_label}`
- V0.8 Simple Core verified-cost ready: `{simple_row['can_apply_verified_costs']}`
- Full-system verified-cost ready: `{full_row['can_apply_verified_costs']}`
- Verified broker fee config available: `{simple_row['verified_cost_model_available']}`
- V0.8 blocker: `{simple_row['cost_verification_status']}`
- Full-system blocker: `{full_row['cost_verification_status']}`
- Exact next task: `{next_task}`

## What Was Built
- `{rel(SIMPLE_LEDGER_OUT)}` preserves V0.8 Simple Core shadow target rows in the canonical schema.
- `{rel(FULL_LEDGER_OUT)}` is intentionally empty because the current full-system artifacts are aggregate summaries and do not expose separated component buy/sell transitions.
- HOLD/shadow target rows are audit evidence only. They are not chargeable buy/sell order intents.

## Source Inventory
{markdown_table(inventory[['strategy_component', 'source_type', 'source_file', 'exists', 'row_count', 'max_date', 'symbol_count', 'field_status', 'sufficient_for_order_intent_cost_model']])}

## Field Quality Audit
{markdown_table(field_quality)}

## Cost Application Readiness
{markdown_table(readiness[['target', 'variant_or_engine', 'verified_cost_model_available', 'order_intent_ledger_available', 'executable_order_intent_rows', 'can_apply_verified_costs', 'cost_verification_status', 'missing_fields_or_blocker', 'next_required_input']])}

## Governance Interpretation
- V0.8 Simple Core remains dashboard/shadow comparator only.
- Full-system V0.8 remains research/shadow only.
- The verified broker-fee model exists, but the V0.8 and full-system ledgers do not yet provide executable component-level buy/sell rows.
- This audit does not clear tiny paper, production routing, or live execution.

## Hard Warning
Do not route capital based on this ledger. Do not enable tiny paper. Do not treat shadow target positions as real orders. Do not apply verified broker costs to V0.8/full-system until the backtest emits component-level order intent rows with date, symbol, side, quantity, price, and gross value.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    inventory = build_source_inventory()
    simple = build_simple_core_ledger()
    full = build_full_system_ledger()
    field_quality = build_field_quality(simple, full)
    readiness = build_readiness(simple, full)
    report = build_report(inventory, simple, full, field_quality, readiness)

    inventory.to_csv(SOURCE_INVENTORY_OUT, index=False)
    simple.to_csv(SIMPLE_LEDGER_OUT, index=False)
    full.to_csv(FULL_LEDGER_OUT, index=False)
    field_quality.to_csv(FIELD_QUALITY_OUT, index=False)
    readiness.to_csv(READINESS_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote {rel(SOURCE_INVENTORY_OUT)}")
    print(f"Wrote {rel(SIMPLE_LEDGER_OUT)}")
    print(f"Wrote {rel(FULL_LEDGER_OUT)}")
    print(f"Wrote {rel(FIELD_QUALITY_OUT)}")
    print(f"Wrote {rel(READINESS_OUT)}")
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_PATH)}")


if __name__ == "__main__":
    main()
