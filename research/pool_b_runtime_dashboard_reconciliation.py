"""Pool B dashboard/runtime reconciliation.

Research/reporting only. This module does not enable live trading, place
orders, call broker/execution modules, mutate production JSON state, modify
paper_trades.json, master_regime.json, Pool A/Pool B execution logic, or
approved_universe.json.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "dashboard_integrity"
TRADES_FILE = ROOT / "dip_buyer_trades.json"
STATUS_FILE = ROOT / "dip_buyer_status.json"
HISTORY_FILE = ROOT / "pool_b_history.json"
ANALYTICS_FILE = ROOT / "pool_b_analytics.json"

STARTING_CAPITAL = 500_000.0
MAX_POSITIONS = 8
VAULT_TOTAL = 50_000.0

DERIVED_CACHE_RESET_REASON = "POOL_B_DERIVED_CACHE_MISSING_OR_RESET"
SOURCE_LABEL = "RECONSTRUCTED_FROM_DIP_BUYER_TRADES"
MTM_UNAVAILABLE = "MTM_UNAVAILABLE"
POSITION_DATA_INCOMPLETE = "POSITION_DATA_INCOMPLETE"


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        numeric = float(value)
    except (TypeError, ValueError):
        return default
    if numeric != numeric:
        return default
    return numeric


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def file_summary(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "file": str(path.relative_to(ROOT)),
        "exists": path.exists(),
        "last_modified": "",
        "size_bytes": 0,
        "top_level_keys": "",
        "positions_count": None,
        "trade_history_count": None,
        "trades_count": None,
        "looks_default_or_empty": True,
    }
    if not path.exists():
        return row

    stat = path.stat()
    row["last_modified"] = datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds")
    row["size_bytes"] = stat.st_size
    data = read_json(path, {})
    if isinstance(data, dict):
        row["top_level_keys"] = ",".join(list(data.keys())[:20])
        positions = data.get("positions", {})
        trade_history = data.get("trade_history", [])
        trades = data.get("trades", [])
        row["positions_count"] = len(positions) if isinstance(positions, dict) else len(positions) if isinstance(positions, list) else None
        row["trade_history_count"] = len(trade_history) if isinstance(trade_history, list) else None
        row["trades_count"] = len(trades) if isinstance(trades, list) else None
        row["looks_default_or_empty"] = (
            not positions
            and not trade_history
            and not trades
            and safe_float(data.get("current_equity"), STARTING_CAPITAL) == STARTING_CAPITAL
        )
    elif isinstance(data, list):
        row["top_level_keys"] = "LIST"
        row["trades_count"] = len(data)
        row["looks_default_or_empty"] = len(data) == 0
    return row


def _position_to_status_row(ticker: str, pos: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    shares = safe_int(pos.get("total_shares", pos.get("shares", 0)))
    avg_entry = safe_float(pos.get("avg_entry", pos.get("entry_price", 0.0)))
    current_price = safe_float(pos.get("current_price", pos.get("last_price", 0.0)))
    total_cost = safe_float(pos.get("total_cost"), shares * avg_entry)
    market_value = safe_float(pos.get("market_value"), shares * current_price if current_price else 0.0)
    position_complete = shares > 0 and avg_entry > 0
    has_mtm = position_complete and current_price > 0 and market_value > 0
    unrealized = safe_float(pos.get("unrealized_pnl"), market_value - total_cost if has_mtm else 0.0)
    pnl_pct = (unrealized / total_cost * 100.0) if total_cost > 0 and has_mtm else None
    mtm_status = "MTM_AVAILABLE" if has_mtm else MTM_UNAVAILABLE
    data_status = "POSITION_DATA_OK" if position_complete else POSITION_DATA_INCOMPLETE

    row = {
        "ticker": pos.get("ticker", ticker),
        "symbol": pos.get("name", pos.get("symbol", ticker.replace(".NS", ""))),
        "name": pos.get("name", pos.get("symbol", ticker.replace(".NS", ""))),
        "shares": shares,
        "total_shares": shares,
        "avg_entry": round(avg_entry, 4),
        "entry_price": round(avg_entry, 4),
        "current_price": round(current_price, 4) if current_price else None,
        "market_value": round(market_value, 2) if has_mtm else None,
        "invested_value": round(total_cost, 2) if position_complete else None,
        "unrealized_pnl": round(unrealized, 2) if has_mtm else None,
        "unrealized_pnl_pct": round(pnl_pct, 4) if pnl_pct is not None else None,
        "entry_date": pos.get("entry_date", ""),
        "t1": bool(pos.get("t1") or safe_int(pos.get("shares_t1"), 0) > 0),
        "t2": bool(pos.get("t2") or safe_int(pos.get("shares_t2"), 0) > 0),
        "t3": bool(pos.get("t3") or safe_int(pos.get("shares_t3"), 0) > 0),
        "tranche": _tranche_label(pos),
        "sma200": safe_float(pos.get("sma200"), 0.0),
        "rsi": safe_float(pos.get("rsi"), 0.0),
        "dist_to_sma200_pct": safe_float(pos.get("dist_to_sma200_pct"), 0.0),
        "mtm_status": mtm_status,
        "data_status": data_status,
        "source": SOURCE_LABEL,
    }
    return row, has_mtm


def _tranche_label(pos: dict[str, Any]) -> str:
    labels = []
    if pos.get("t1") or safe_int(pos.get("shares_t1"), 0) > 0:
        labels.append("T1")
    if pos.get("t2") or safe_int(pos.get("shares_t2"), 0) > 0:
        labels.append("T2")
    if pos.get("t3") or safe_int(pos.get("shares_t3"), 0) > 0:
        labels.append("T3")
    return "+".join(labels) if labels else "UNKNOWN"


def position_row_to_slot(pos: dict[str, Any], slot_number: int) -> dict[str, Any]:
    slot = {
        "Slot": slot_number,
        "Symbol": pos.get("symbol", pos.get("ticker", "")),
        "Ticker": pos.get("ticker", ""),
        "Status": "OPEN",
        "Entry Date": pos.get("entry_date", ""),
        "Shares": pos.get("shares"),
        "Entry INR": pos.get("entry_price"),
        "Current INR": pos.get("current_price"),
        "Invested INR": pos.get("invested_value"),
        "Current Value INR": pos.get("market_value"),
        "PnL INR": pos.get("unrealized_pnl"),
        "PnL Pct": pos.get("unrealized_pnl_pct"),
        "MTM Status": pos.get("mtm_status", MTM_UNAVAILABLE),
        "Data Status": pos.get("data_status", POSITION_DATA_INCOMPLETE),
        "Source": pos.get("source", SOURCE_LABEL),
        "T1": bool(pos.get("t1")),
        "T2": bool(pos.get("t2")),
        "T3": bool(pos.get("t3")),
        "Tranche": pos.get("tranche", "UNKNOWN"),
        # Backward-compatible keys used by the older dashboard slot renderer.
        "Entry \u20b9": pos.get("entry_price"),
        "Current \u20b9": pos.get("current_price"),
    }
    return slot


def reconstruct_status_from_trades(trades_state: dict[str, Any]) -> dict[str, Any]:
    positions = trades_state.get("positions", {})
    if not isinstance(positions, dict):
        positions = {}

    position_rows = []
    has_any_mtm = False
    invested = 0.0
    market_value = 0.0
    for ticker, pos in positions.items():
        if not isinstance(pos, dict):
            continue
        row, has_mtm = _position_to_status_row(ticker, pos)
        shares = safe_int(row.get("shares"))
        if shares <= 0:
            continue
        position_rows.append(row)
        invested += safe_float(pos.get("total_cost"), shares * safe_float(row.get("avg_entry")))
        if has_mtm:
            has_any_mtm = True
            market_value += safe_float(row.get("market_value"))

    cash = safe_float(trades_state.get("cash"), 0.0)
    equity_from_state = safe_float(trades_state.get("current_equity"), 0.0)
    equity_from_components = cash + market_value if has_any_mtm else 0.0
    current_equity = equity_from_state or equity_from_components
    if not has_any_mtm and not equity_from_state:
        current_equity = None

    trade_history = trades_state.get("trade_history", [])
    if not isinstance(trade_history, list):
        trade_history = []
    sell_rows = [row for row in trade_history if isinstance(row, dict) and str(row.get("action", "")).upper() == "SELL"]
    realized_pnl = sum(safe_float(row.get("pnl"), 0.0) for row in sell_rows)
    wins = sum(1 for row in sell_rows if safe_float(row.get("pnl"), 0.0) > 0)
    win_rate = (wins / len(sell_rows) * 100.0) if sell_rows else 0.0

    total_pnl = (current_equity - STARTING_CAPITAL) if current_equity is not None else None
    total_return_pct = (total_pnl / STARTING_CAPITAL * 100.0) if total_pnl is not None else None
    mtm_status = "MTM_AVAILABLE" if has_any_mtm or equity_from_state else MTM_UNAVAILABLE

    slots = []
    for idx in range(MAX_POSITIONS):
        if idx < len(position_rows):
            pos = position_rows[idx]
            slots.append(position_row_to_slot(pos, idx + 1))
        else:
            slots.append({"Slot": idx + 1, "Symbol": "Cash", "Status": "EMPTY", "Source": SOURCE_LABEL})

    warnings = [DERIVED_CACHE_RESET_REASON, SOURCE_LABEL]
    if mtm_status == MTM_UNAVAILABLE:
        warnings.append(MTM_UNAVAILABLE)

    return {
        "current_equity": round(current_equity, 2) if current_equity is not None else None,
        "starting_capital": STARTING_CAPITAL,
        "cash": round(cash, 2),
        "total_pnl": round(total_pnl, 2) if total_pnl is not None else None,
        "realized_pnl": round(realized_pnl, 2),
        "unrealized_pnl": round(sum(safe_float(row.get("unrealized_pnl"), 0.0) for row in position_rows), 2) if has_any_mtm else None,
        "total_return_pct": round(total_return_pct, 4) if total_return_pct is not None else None,
        "open_positions": len(position_rows),
        "max_positions": MAX_POSITIONS,
        "positions": position_rows,
        "slots": slots,
        "vault_balance": round(safe_float(trades_state.get("vault_balance"), VAULT_TOTAL), 2),
        "vault_total": VAULT_TOTAL,
        "win_rate_pct": round(win_rate, 2),
        "trade_history_count": len(trade_history),
        "sell_count": len(sell_rows),
        "last_scan": trades_state.get("last_scan", ""),
        "scan_count": safe_int(trades_state.get("scan_count"), 0),
        "dashboard_source": SOURCE_LABEL,
        "dashboard_price_source": "ledger_current_price" if mtm_status == "MTM_AVAILABLE" else MTM_UNAVAILABLE,
        "mtm_status": mtm_status,
        "warnings": warnings,
        "reason_codes": warnings,
        "derived_cache_warning": DERIVED_CACHE_RESET_REASON,
    }


def load_pool_b_runtime_view(
    trades_state: dict[str, Any],
    status_state: dict[str, Any] | None,
) -> dict[str, Any]:
    status, reconciliation = reconcile_pool_b_dashboard_status(trades_state, status_state)
    return {
        "status": status,
        "positions": status.get("positions", []) if isinstance(status, dict) else [],
        "slots": status.get("slots", []) if isinstance(status, dict) else [],
        "reconciliation": reconciliation,
        "source": reconciliation.get("source", status.get("dashboard_source", "UNKNOWN") if isinstance(status, dict) else "UNKNOWN"),
        "warnings": status.get("warnings", []) if isinstance(status, dict) else [],
    }


def status_looks_missing_or_reset(status: Any, trades_state: dict[str, Any]) -> bool:
    positions = trades_state.get("positions", {}) if isinstance(trades_state, dict) else {}
    trade_history = trades_state.get("trade_history", []) if isinstance(trades_state, dict) else []
    ledger_has_activity = bool(positions) or bool(trade_history)
    if not ledger_has_activity:
        return False
    if not isinstance(status, dict) or not status:
        return True
    status_positions = status.get("positions", [])
    open_count = safe_int(status.get("open_positions"), 0)
    equity = safe_float(status.get("current_equity"), STARTING_CAPITAL)
    return open_count == 0 and not status_positions and equity == STARTING_CAPITAL


def reconcile_pool_b_dashboard_status(
    trades_state: dict[str, Any],
    status_state: dict[str, Any] | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(trades_state, dict):
        trades_state = {}
    if not isinstance(status_state, dict):
        status_state = {}

    needs_fallback = status_looks_missing_or_reset(status_state, trades_state)
    if needs_fallback:
        reconstructed = reconstruct_status_from_trades(trades_state)
        return reconstructed, {
            "used_fallback": True,
            "reason_code": DERIVED_CACHE_RESET_REASON,
            "source": SOURCE_LABEL,
            "ledger_positions": len(trades_state.get("positions", {}) or {}),
            "ledger_trade_history": len(trades_state.get("trade_history", []) or []),
            "status_open_positions": safe_int(status_state.get("open_positions"), 0),
            "mtm_status": reconstructed.get("mtm_status"),
        }

    status_state.setdefault("dashboard_source", "DIP_BUYER_STATUS_JSON")
    return status_state, {
        "used_fallback": False,
        "reason_code": "DERIVED_STATUS_OK",
        "source": status_state.get("dashboard_source", "DIP_BUYER_STATUS_JSON"),
        "ledger_positions": len(trades_state.get("positions", {}) or {}),
        "ledger_trade_history": len(trades_state.get("trade_history", []) or []),
        "status_open_positions": safe_int(status_state.get("open_positions"), 0),
        "mtm_status": status_state.get("mtm_status", "UNKNOWN"),
    }


def compare_reconstructed_to_derived(reconstructed: dict[str, Any], derived: dict[str, Any]) -> dict[str, Any]:
    return {
        "derived_current_equity": derived.get("current_equity") if isinstance(derived, dict) else None,
        "reconstructed_current_equity": reconstructed.get("current_equity"),
        "derived_open_positions": derived.get("open_positions") if isinstance(derived, dict) else None,
        "reconstructed_open_positions": reconstructed.get("open_positions"),
        "derived_total_return_pct": derived.get("total_return_pct") if isinstance(derived, dict) else None,
        "reconstructed_total_return_pct": reconstructed.get("total_return_pct"),
        "mismatch_detected": status_looks_missing_or_reset(derived, {"positions": {p["ticker"]: p for p in reconstructed.get("positions", [])}, "trade_history": [1]}),
    }


def slot_grid_audit(status: dict[str, Any]) -> dict[str, Any]:
    slots = status.get("slots", []) if isinstance(status, dict) else []
    open_slots = [slot for slot in slots if isinstance(slot, dict) and slot.get("Status") == "OPEN"]
    incomplete = [
        slot for slot in open_slots
        if slot.get("Data Status") == POSITION_DATA_INCOMPLETE
    ]
    mtm_unavailable = [
        slot for slot in open_slots
        if slot.get("MTM Status") == MTM_UNAVAILABLE
    ]
    fake_zero_suppressed = [
        slot for slot in open_slots
        if (
            (slot.get("Entry INR") in (None, 0) or slot.get("Current INR") in (None, 0))
            and slot.get("MTM Status") != "MTM_AVAILABLE"
        )
    ]
    proven_zero_return = [
        slot for slot in open_slots
        if slot.get("Entry INR") not in (None, 0)
        and slot.get("Current INR") not in (None, 0)
        and safe_float(slot.get("PnL Pct"), 999.0) == 0.0
    ]
    return {
        "slot_source": status.get("dashboard_source", "UNKNOWN"),
        "slot_count": len(slots),
        "open_slot_count": len(open_slots),
        "position_data_incomplete_count": len(incomplete),
        "mtm_unavailable_count": len(mtm_unavailable),
        "fake_zero_suppression_count": len(fake_zero_suppressed),
        "proven_zero_return_count": len(proven_zero_return),
        "open_symbols": [slot.get("Symbol") for slot in open_slots],
    }


def write_outputs(payload: dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUT_DIR / "pool_b_runtime_dashboard_reconciliation.json"
    csv_path = OUT_DIR / "pool_b_runtime_dashboard_reconciliation.csv"
    md_path = OUT_DIR / "pool_b_runtime_dashboard_reconciliation.md"

    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    rows = payload.get("positions", [])
    fieldnames = [
        "ticker", "symbol", "shares", "avg_entry", "current_price", "market_value",
        "invested_value", "unrealized_pnl", "unrealized_pnl_pct", "entry_date",
        "tranche", "mtm_status", "data_status", "source",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fieldnames})

    summary = payload.get("summary", {})
    slot_audit = payload.get("slot_grid_audit", {})
    file_rows = payload.get("file_summaries", [])
    lines = [
        "# Pool B Runtime Dashboard Reconciliation",
        "",
        "Research/reporting only. No live trading, broker calls, order placement, production JSON mutation, paper_trades.json mutation, master_regime.json mutation, or approved_universe.json mutation was performed.",
        "",
        "## Verdict",
        "",
        f"- Fallback used: `{summary.get('used_fallback')}`",
        f"- Reason: `{summary.get('reason_code')}`",
        f"- Source label: `{summary.get('source')}`",
        f"- MTM status: `{summary.get('mtm_status')}`",
        f"- Open positions from ledger: `{summary.get('ledger_positions')}`",
        f"- Trade history rows from ledger: `{summary.get('ledger_trade_history')}`",
        "",
        "## Reconstructed Pool B Summary",
        "",
        f"- Current equity: `{payload.get('reconstructed_status', {}).get('current_equity')}`",
        f"- Return pct: `{payload.get('reconstructed_status', {}).get('total_return_pct')}`",
        f"- Open positions: `{payload.get('reconstructed_status', {}).get('open_positions')}/{payload.get('reconstructed_status', {}).get('max_positions')}`",
        f"- Vault balance: `{payload.get('reconstructed_status', {}).get('vault_balance')}`",
        f"- Dashboard source: `{payload.get('reconstructed_status', {}).get('dashboard_source')}`",
        f"- Realized P&L: `{payload.get('reconstructed_status', {}).get('realized_pnl')}`",
        f"- Unrealized / MTM P&L: `{payload.get('reconstructed_status', {}).get('unrealized_pnl')}`",
        "",
        "## Slot Grid Audit",
        "",
        f"- Slot source: `{slot_audit.get('slot_source')}`",
        f"- Open slots: `{slot_audit.get('open_slot_count')}`",
        f"- Position data incomplete count: `{slot_audit.get('position_data_incomplete_count')}`",
        f"- MTM unavailable count: `{slot_audit.get('mtm_unavailable_count')}`",
        f"- Fake-zero suppression count: `{slot_audit.get('fake_zero_suppression_count')}`",
        f"- Open symbols: `{', '.join(slot_audit.get('open_symbols', []))}`",
        "",
        "## File Inspection",
        "",
        "| File | Exists | Size | Positions | Trade history | Looks default/empty |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in file_rows:
        lines.append(
            f"| `{row.get('file')}` | {row.get('exists')} | {row.get('size_bytes')} | "
            f"{row.get('positions_count')} | {row.get('trade_history_count')} | {row.get('looks_default_or_empty')} |"
        )
    lines.extend([
        "",
        "## Dashboard Fix",
        "",
        "If `dip_buyer_status.json` or derived Pool B cache files are missing/reset while `dip_buyer_trades.json` has activity, the dashboard should display `POOL_B_DERIVED_CACHE_MISSING_OR_RESET` and use `RECONSTRUCTED_FROM_DIP_BUYER_TRADES` instead of a clean default 0-position card.",
    ])
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_reconciliation_payload() -> dict[str, Any]:
    trades_state = read_json(TRADES_FILE, {})
    status_state = read_json(STATUS_FILE, {})
    reconstructed_status, summary = reconcile_pool_b_dashboard_status(trades_state, status_state)
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "summary": summary,
        "file_summaries": [
            file_summary(TRADES_FILE),
            file_summary(STATUS_FILE),
            file_summary(HISTORY_FILE),
            file_summary(ANALYTICS_FILE),
            file_summary(ROOT / "portfolio_summary.json"),
            file_summary(ROOT / "equity_history.json"),
        ],
        "comparison": compare_reconstructed_to_derived(reconstructed_status, status_state if isinstance(status_state, dict) else {}),
        "slot_grid_audit": slot_grid_audit(reconstructed_status),
        "reconstructed_status": reconstructed_status,
        "positions": reconstructed_status.get("positions", []),
    }


def main() -> int:
    payload = build_reconciliation_payload()
    write_outputs(payload)
    summary = payload["summary"]
    print("Pool B runtime dashboard reconciliation")
    print(f"fallback_used={summary.get('used_fallback')}")
    print(f"reason={summary.get('reason_code')}")
    print(f"source={summary.get('source')}")
    print(f"open_positions={payload['reconstructed_status'].get('open_positions')}")
    print(f"current_equity={payload['reconstructed_status'].get('current_equity')}")
    print(f"mtm_status={payload['reconstructed_status'].get('mtm_status')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
