"""Pool A paper-shadow activation bridge.

Shadow simulation only. This script reads the Pool A scanner trade sheet and
actual paper state, then writes a separate shadow ledger/state so scanner
candidates can be tracked without mutating paper_trades.json or regime state.

It deliberately does not import paper_trader.py because that module imports the
execution router. All execution-related behavior here is report-only.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from pool_a_trade_sheet_safety import diagnostic_block_reason, trade_sheet_allows_shadow


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "pool_a_activation"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "POOL_A_SHADOW_ACTIVATION_BRIDGE.md"

TRADE_SHEET = ROOT / "archive" / "pool_a_daily_trade_sheet.json"
MASTER_REGIME = ROOT / "master_regime.json"
PAPER_TRADES = ROOT / "paper_trades.json"
SHADOW_STATE = ROOT / "paper_shadow_pool_a_trades.json"
SHADOW_BACKUP = ROOT / "paper_shadow_pool_a_trades.json.bak"

OUT_LEDGER = REPORT_DIR / "pool_a_shadow_activation_ledger.csv"
OUT_POSITIONS = REPORT_DIR / "pool_a_shadow_activation_positions.csv"
OUT_ORDERS = REPORT_DIR / "pool_a_shadow_activation_orders.csv"
OUT_COMPARE = REPORT_DIR / "pool_a_shadow_vs_actual_paper.csv"
OUT_REPORT = REPORT_DIR / "pool_a_shadow_activation_report.md"


def safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def money(value: Any) -> float:
    try:
        if value is None:
            return 0.0
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def integer(value: Any) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def yes_no(flag: bool) -> str:
    return "yes" if flag else "no"


def shadow_order_from_sheet(order: dict[str, Any], rank: int, date: str, regime: dict[str, Any]) -> dict[str, Any]:
    symbol = str(order.get("ticker", "")).strip().upper()
    qty = integer(order.get("target_shares", order.get("shares", 0)))
    entry_price = money(order.get("entry_reference_price", order.get("current_price", 0.0)))
    notional = round(qty * entry_price, 2)
    probability = order.get("probability", "")
    real_is_bull = bool(regime.get("is_bull", False))
    reason_codes = [
        "SCANNER_CANDIDATE",
        "REAL_REGIME_BLOCKED" if not real_is_bull else "REAL_REGIME_ALLOWED",
        "SHADOW_ONLY_NO_PAPER_STATE_MUTATION",
    ]
    sizing_method = "TRADE_SHEET_TARGET_SIZE" if qty > 0 and entry_price > 0 else "APPROX_SHADOW_SIZE"
    data_quality = "SCANNER_SHEET_TRUE_SHADOW_SIM" if sizing_method == "TRADE_SHEET_TARGET_SIZE" else "APPROX_SHADOW_SIZE"

    return {
        "date": date,
        "symbol": symbol,
        "scanner_rank": rank,
        "probability_score": probability,
        "entry_price": entry_price,
        "recommended_action": order.get("action", "BUY"),
        "real_regime": regime.get("regime", "UNKNOWN"),
        "real_is_bull": real_is_bull,
        "real_executor_allowed": real_is_bull,
        "shadow_action": "BUY_SHADOW" if symbol and qty > 0 else "SKIP_SHADOW",
        "shadow_quantity": qty,
        "shadow_notional": notional,
        "sizing_method": sizing_method,
        "reason_codes": "|".join(reason_codes),
        "data_quality": data_quality,
    }


def build_bridge() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any], str]:
    sheet = safe_read_json(TRADE_SHEET, {})
    regime = safe_read_json(MASTER_REGIME, {})
    paper = safe_read_json(PAPER_TRADES, {})

    date = str(sheet.get("as_of_date") or sheet.get("date") or datetime.now().date().isoformat())
    sheet_shadow_allowed = trade_sheet_allows_shadow(sheet)
    sheet_block_reason = diagnostic_block_reason(sheet) if not sheet_shadow_allowed else ""
    raw_buy_orders = sheet.get("buy_orders_for_tomorrow", []) if isinstance(sheet, dict) else []
    raw_exit_orders = sheet.get("exit_orders_for_tomorrow", []) if isinstance(sheet, dict) else []
    buy_orders = raw_buy_orders if sheet_shadow_allowed else []
    exit_orders = raw_exit_orders if sheet_shadow_allowed else []
    actual_positions = paper.get("positions", {}) if isinstance(paper, dict) else {}

    order_rows = [
        shadow_order_from_sheet(order, rank, date, regime)
        for rank, order in enumerate(buy_orders, start=1)
        if isinstance(order, dict)
    ]
    orders_df = pd.DataFrame(order_rows)
    if orders_df.empty:
        orders_df = pd.DataFrame(columns=[
            "date", "symbol", "scanner_rank", "probability_score", "entry_price",
            "recommended_action", "real_regime", "real_is_bull", "real_executor_allowed",
            "shadow_action", "shadow_quantity", "shadow_notional", "sizing_method",
            "reason_codes", "data_quality",
        ])

    positions_rows = []
    for _, row in orders_df.iterrows():
        if row["shadow_action"] != "BUY_SHADOW":
            continue
        source_order = buy_orders[int(row["scanner_rank"]) - 1]
        positions_rows.append({
            "date": row["date"],
            "symbol": row["symbol"],
            "shares": row["shadow_quantity"],
            "entry_price": row["entry_price"],
            "position_value": row["shadow_notional"],
            "probability_score": row["probability_score"],
            "stop_loss_price": source_order.get("stop_loss_price", ""),
            "take_profit_price": source_order.get("take_profit_price", ""),
            "holding_period_days": source_order.get("holding_period_days", ""),
            "source": "archive/pool_a_daily_trade_sheet.json",
            "data_quality": row["data_quality"],
        })
    positions_df = pd.DataFrame(positions_rows)

    actual_rows = []
    for symbol, pos in actual_positions.items():
        if not isinstance(pos, dict):
            continue
        actual_rows.append({
            "portfolio_type": "ACTUAL_PAPER",
            "symbol": symbol,
            "shares": pos.get("shares", 0),
            "entry_price": pos.get("entry_price", ""),
            "notional_or_entry_value": round(money(pos.get("shares")) * money(pos.get("entry_price")), 2),
            "strategy": pos.get("strategy", ""),
            "source_file": "paper_trades.json",
            "changed_by_this_bridge": "no",
        })

    shadow_rows = []
    for _, row in positions_df.iterrows():
        shadow_rows.append({
            "portfolio_type": "SHADOW_POOL_A",
            "symbol": row["symbol"],
            "shares": row["shares"],
            "entry_price": row["entry_price"],
            "notional_or_entry_value": row["position_value"],
            "strategy": "POOL_A_SHADOW_MOMENTUM",
            "source_file": "paper_shadow_pool_a_trades.json",
            "changed_by_this_bridge": "yes_shadow_file_only",
        })

    comparison_df = pd.DataFrame(actual_rows + shadow_rows)
    if comparison_df.empty:
        comparison_df = pd.DataFrame(columns=[
            "portfolio_type", "symbol", "shares", "entry_price", "notional_or_entry_value",
            "strategy", "source_file", "changed_by_this_bridge",
        ])
    comparison_df["actual_portfolio_changed"] = "no"
    comparison_df["shadow_portfolio_would_have_changed"] = comparison_df["portfolio_type"].eq("SHADOW_POOL_A").map(yes_no)
    comparison_df["real_regime"] = regime.get("regime", "UNKNOWN")
    comparison_df["real_is_bull"] = bool(regime.get("is_bull", False))

    ledger_rows = []
    for _, row in orders_df.iterrows():
        ledger_rows.append({
            **row.to_dict(),
            "ledger_event": "SHADOW_ORDER_CREATED" if row["shadow_action"] == "BUY_SHADOW" else "SHADOW_ORDER_SKIPPED",
            "actual_paper_trades_mutated": "no",
            "master_regime_mutated": "no",
        })
    ledger_df = pd.DataFrame(ledger_rows)

    total_shadow_notional = round(float(positions_df["position_value"].sum()) if not positions_df.empty else 0.0, 2)
    portfolio_equity = money(sheet.get("portfolio_equity", 0.0))
    shadow_cash = round(portfolio_equity - total_shadow_notional, 2)
    shadow_state = {
        "metadata": {
            "shadow_only": True,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "source_trade_sheet": str(TRADE_SHEET.relative_to(ROOT)),
            "source_trade_sheet_date": date,
            "real_regime": regime.get("regime", "UNKNOWN"),
            "real_is_bull": bool(regime.get("is_bull", False)),
            "real_executor_allowed": bool(regime.get("is_bull", False)),
            "actual_paper_trades_mutated": False,
            "master_regime_mutated": False,
            "sizing_note": "Uses scanner trade-sheet target shares/notional; this is shadow simulation, not execution.",
        },
        "cash": shadow_cash,
        "portfolio_equity_reference": portfolio_equity,
        "positions": {
            str(row["symbol"]): {
                "shares": int(row["shares"]),
                "entry_price": float(row["entry_price"]),
                "position_value": float(row["position_value"]),
                "probability_score": row["probability_score"],
                "stop_loss_price": row["stop_loss_price"],
                "take_profit_price": row["take_profit_price"],
                "holding_period_days": row["holding_period_days"],
                "strategy": "POOL_A_SHADOW_MOMENTUM",
                "entry_date": date,
                "data_quality": row["data_quality"],
            }
            for _, row in positions_df.iterrows()
        },
        "orders": orders_df.to_dict(orient="records"),
        "exit_orders_from_scanner": exit_orders,
        "source_sheet_shadow_allowed": sheet_shadow_allowed,
        "source_sheet_block_reason": sheet_block_reason,
    }

    report = build_report(orders_df, positions_df, comparison_df, shadow_state, regime, sheet, actual_positions)
    return ledger_df, positions_df, orders_df, comparison_df, shadow_state, report


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    lines = [
        "| " + " | ".join(map(str, df.columns)) + " |",
        "| " + " | ".join(["---"] * len(df.columns)) + " |",
    ]
    for _, row in df.iterrows():
        vals = []
        for col in df.columns:
            value = row[col]
            if pd.isna(value):
                value = ""
            vals.append(str(value).replace("|", "\\|").replace("\n", " "))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def build_report(
    orders_df: pd.DataFrame,
    positions_df: pd.DataFrame,
    comparison_df: pd.DataFrame,
    shadow_state: dict[str, Any],
    regime: dict[str, Any],
    sheet: dict[str, Any],
    actual_positions: dict[str, Any],
) -> str:
    symbols = ", ".join(orders_df["symbol"].tolist()) if not orders_df.empty else "none"
    actual_symbols = ", ".join(sorted(actual_positions.keys())) if actual_positions else "none"
    real_is_bull = bool(regime.get("is_bull", False))
    total_notional = round(float(orders_df["shadow_notional"].sum()) if not orders_df.empty else 0.0, 2)
    lines = [
        "# Pool A Shadow Activation Bridge",
        "",
        "Shadow simulation only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify `paper_trades.json`, modify `master_regime.json`, modify live Pool A/Pool B execution logic, or change `approved_universe.json`.",
        "",
        "## Executive Verdict",
        f"The bridge created **{len(orders_df)}** shadow Pool A orders from the scanner sheet dated **{sheet.get('as_of_date', sheet.get('date', 'UNKNOWN'))}**.",
        f"Real runtime regime remains **{regime.get('regime', 'UNKNOWN')}** with `is_bull={real_is_bull}`, so real Pool A execution is still blocked by the current runtime gate.",
        f"Actual paper portfolio remains unchanged and still holds: **{actual_symbols}**.",
        f"Source sheet shadow guard: **{'CLEAR' if trade_sheet_allows_shadow(sheet) else 'BLOCKED'}** `{diagnostic_block_reason(sheet) or 'OK'}`.",
        "",
        "## Why This Exists",
        "The scanner can produce high-quality Pool A candidates even when the runtime executor is regime-blocked. This bridge records what Pool A would have bought in a separate shadow state so early activation can be studied without forcing a regime flip or touching the real paper portfolio.",
        "",
        "## Scanner Candidates",
        f"Candidates: **{symbols}**.",
        "",
        markdown_table(orders_df),
        "",
        "## Real Execution Status",
        f"- Real regime: `{regime.get('regime', 'UNKNOWN')}`",
        f"- Real `is_bull`: `{real_is_bull}`",
        f"- Real executor allowed: `{real_is_bull}`",
        "- Real `paper_trades.json` mutation by this bridge: `False`",
        "- Shadow JSON written separately: `paper_shadow_pool_a_trades.json`",
        "",
        "## Shadow Orders Created",
        f"Total shadow notional: **{total_notional}**. Sizing uses scanner-provided target shares/notional and is labeled `TRADE_SHEET_TARGET_SIZE`.",
        "",
        markdown_table(positions_df),
        "",
        "## Actual Paper Portfolio Unchanged",
        markdown_table(comparison_df),
        "",
        "## Scanner vs Shadow vs Executor",
        "- Scanner: generates candidates in `archive/pool_a_daily_trade_sheet.json`.",
        "- Shadow bridge: writes separate hypothetical state in `paper_shadow_pool_a_trades.json`.",
        "- Executor: `paper_trader.py` mutates `paper_trades.json`, but was not run here and remains regime-gated.",
        "",
        "## How This Helps",
        "The bridge lets you track early Pool A activation behavior in BEAR or recovery conditions without manually flipping `master_regime.json` and without altering the defensive ETF paper portfolio.",
        "",
        "## Next Possible Steps",
        "- Add dashboard labels for `SCANNER_CANDIDATES_ONLY`, `SHADOW_ONLY`, `REGIME_BLOCKED`, and `PAPER_PORTFOLIO_UNCHANGED`.",
        "- Add optional daily shadow tracking/MTM against the shadow ledger.",
        "- Consider a paper executor only after promotion blockers, backup policy, and explicit paper-mode gates are cleared.",
        "",
        "## Shadow State Summary",
        f"- Shadow cash after hypothetical entries: `{shadow_state.get('cash')}`",
        f"- Shadow positions: `{len(shadow_state.get('positions', {}))}`",
        f"- Shadow portfolio equity reference: `{shadow_state.get('portfolio_equity_reference')}`",
        "",
        "## No-Production-Mutation Disclaimer",
        "This bridge writes only shadow/reporting artifacts and the separate `paper_shadow_pool_a_trades.json` file. It does not modify live trading, broker/execution code, `paper_trades.json`, `master_regime.json`, Pool A/Pool B execution logic, or `approved_universe.json`.",
    ]
    return "\n".join(lines) + "\n"


def write_doc() -> None:
    content = """# Pool A Shadow Activation Bridge

Documentation for the research-only shadow bridge that records hypothetical Pool A activation without changing real paper portfolio state.

## Purpose

The Pool A scanner can generate candidates while runtime Pool A execution is blocked by `master_regime.json`. The bridge writes a separate shadow state so those candidates can be tracked without mutating `paper_trades.json`.

## Safety Boundary

- Reads `archive/pool_a_daily_trade_sheet.json`.
- Reads `master_regime.json`.
- Reads `paper_trades.json`.
- Writes `paper_shadow_pool_a_trades.json`.
- Writes reports under `reports/pool_a_activation/`.
- Does not import `paper_trader.py`.
- Does not call broker or `execution_router`.
- Does not modify `paper_trades.json`, `master_regime.json`, Pool A/Pool B execution logic, or `approved_universe.json`.

## Recommended Use

Run after the Pool A scanner:

```powershell
python research/pool_a_shadow_activation_bridge.py
```

Use the resulting shadow files for dashboard/research labels, not for execution.

## Next Step

Add dashboard labels that clearly distinguish scanner candidates, shadow positions, executor state, and actual paper holdings.
"""
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(content, encoding="utf-8")


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    ledger_df, positions_df, orders_df, comparison_df, shadow_state, report = build_bridge()

    ledger_df.to_csv(OUT_LEDGER, index=False)
    positions_df.to_csv(OUT_POSITIONS, index=False)
    orders_df.to_csv(OUT_ORDERS, index=False)
    comparison_df.to_csv(OUT_COMPARE, index=False)
    OUT_REPORT.write_text(report, encoding="utf-8")
    write_doc()

    if SHADOW_STATE.exists():
        shutil.copy2(SHADOW_STATE, SHADOW_BACKUP)
    safe_write_json(SHADOW_STATE, shadow_state)

    print(f"Wrote {OUT_LEDGER.relative_to(ROOT)}")
    print(f"Wrote {OUT_POSITIONS.relative_to(ROOT)}")
    print(f"Wrote {OUT_ORDERS.relative_to(ROOT)}")
    print(f"Wrote {OUT_COMPARE.relative_to(ROOT)}")
    print(f"Wrote {OUT_REPORT.relative_to(ROOT)}")
    print(f"Wrote {SHADOW_STATE.relative_to(ROOT)}")
    print(f"Wrote {DOC_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
