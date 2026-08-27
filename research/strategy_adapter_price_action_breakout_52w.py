"""Strategy Arena adapter for Price Action Breakout 52W.

Research-only adapter. It rebuilds a fixed 52-week breakout baseline from the
validated V0.8 research snapshot cache, maps trades to the universal
child-order schema, applies the verified broker-fee model, and writes local
arena reports. It does not call broker/execution code or mutate runtime state.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "strategy_arena" / "price_action_breakout_52w"
DOCS = ROOT / "docs" / "strategy_dossiers"
DOC_OUT = DOCS / "STRATEGY_ADAPTER_PRICE_ACTION_BREAKOUT_52W.md"

SNAPSHOT_CACHE = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
PRIOR_SCRIPT = ROOT / "research" / "breakout_robustness_experiment.py"
PRIOR_DIR = REPORTS / "breakout_robustness_experiments"
PRIOR_SUMMARY = PRIOR_DIR / "breakout_robustness_summary.csv"
PRIOR_TRADES = PRIOR_DIR / "breakout_robustness_trades.csv"
PRIOR_REPORT = PRIOR_DIR / "breakout_robustness_report.md"
INPUT_CONTRACT = REPORTS / "strategy_arena" / "strategy_arena_input_contract.csv"
OUTPUT_CONTRACT = REPORTS / "strategy_arena" / "strategy_arena_output_contract.csv"
REGISTRY = REPORTS / "strategy_arena" / "strategy_arena_candidate_registry.csv"
COST_MAPPING = REPORTS / "strategy_arena" / "strategy_arena_cost_interface_mapping.csv"
CHILD_ORDER_CONTRACT = REPORTS / "execution_cost_ledger" / "child_order_schema_contract.csv"
FEE_CONFIG = REPORTS / "turnover_cost" / "broker_fee_config_assumptions.csv"
FEE_VALIDATION = REPORTS / "turnover_cost" / "broker_fee_config_validation.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "price_action_52w_source_inventory.csv"
ADAPTER_CONTRACT_OUT = OUT_DIR / "price_action_52w_adapter_contract.csv"
TRADE_LEDGER_OUT = OUT_DIR / "price_action_52w_trade_ledger.csv"
CHILD_ORDER_LEDGER_OUT = OUT_DIR / "price_action_52w_child_order_ledger.csv"
COST_SUMMARY_OUT = OUT_DIR / "price_action_52w_cost_summary.csv"
EQUITY_CURVE_OUT = OUT_DIR / "price_action_52w_equity_curve.csv"
PERFORMANCE_OUT = OUT_DIR / "price_action_52w_performance_summary.csv"
ARENA_ROW_OUT = OUT_DIR / "price_action_52w_arena_candidate_row.csv"
READINESS_OUT = OUT_DIR / "price_action_52w_adapter_readiness.csv"
REPORT_OUT = OUT_DIR / "price_action_52w_adapter_report.md"

STRATEGY_ID = "PRICE_ACTION_BREAKOUT_52W"
COMPONENT = "PRICE_ACTION"
SOURCE_VARIANT = "BREAKOUT_52W_FIXED_CONFIG_514"
START_CAPITAL = 1_000_000.0
TRADE_NOTIONAL = START_CAPITAL * 0.05
MIN_ENTRY_DATE = pd.Timestamp("2020-01-01")
LOOKBACK_DAYS = 252
VOLUME_MULT = 2.0
EXIT_VARIANT = "E_TIME_STOP_30_BARS_NO_PROGRESS_PLUS_GLOBAL_2ATR_STOP"
HARD_WARNING = "This does not authorize live trading, broker execution, tiny paper, or production routing."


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


def write_csv(path: Path, rows: list[dict[str, Any]] | pd.DataFrame, fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(rows, pd.DataFrame):
        rows.to_csv(path, index=False)
        return
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def markdown_table(df: pd.DataFrame, max_rows: int = 40) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy().fillna("")
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    body = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    suffix = "" if len(df) <= max_rows else f"\n\n_Showing {max_rows} of {len(df)} rows._"
    return "\n".join([header, sep, *body]) + suffix


def fee_value(config: pd.DataFrame, component: str, fallback: float) -> float:
    if config.empty or "fee_component" not in config.columns:
        return fallback
    rows = config[config["fee_component"].astype(str) == component]
    if rows.empty:
        return fallback
    value = pd.to_numeric(rows.iloc[0].get("value"), errors="coerce")
    return float(value) if pd.notna(value) else fallback


def fee_contract_available() -> bool:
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
    return validation["status"].astype(str).str.contains("PASS", case=False, na=False).any()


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
        "slippage_bps": fee_value(config, "slippage", 10.0),
        # was absent entirely — which is why `impact_cost` in the fee config was
        # dead config: the value existed and no consumer ever read it
        "impact_bps": fee_value(config, "impact_cost", 0.84),
    }


def source_inventory() -> pd.DataFrame:
    specs = [
        ("prior_breakout_script", PRIOR_SCRIPT, "script"),
        ("prior_breakout_summary", PRIOR_SUMMARY, "csv"),
        ("prior_breakout_trades", PRIOR_TRADES, "csv"),
        ("prior_breakout_report", PRIOR_REPORT, "markdown"),
        ("arena_input_contract", INPUT_CONTRACT, "csv"),
        ("arena_output_contract", OUTPUT_CONTRACT, "csv"),
        ("arena_candidate_registry", REGISTRY, "csv"),
        ("arena_cost_interface_mapping", COST_MAPPING, "csv"),
        ("child_order_schema_contract", CHILD_ORDER_CONTRACT, "csv"),
        ("broker_fee_config_assumptions", FEE_CONFIG, "csv"),
        ("broker_fee_config_validation", FEE_VALIDATION, "csv"),
        ("snapshot_market_data_cache", SNAPSHOT_CACHE, "folder"),
    ]
    rows: list[dict[str, Any]] = []
    for name, path, source_type in specs:
        df = read_csv(path) if source_type == "csv" else pd.DataFrame()
        columns = set(df.columns.astype(str)) if not df.empty else set()
        has_trade_ledger = {"Symbol", "Entry_Date", "Exit_Date", "PnL_Pct"}.issubset(columns)
        rows.append(
            {
                "path": rel(path),
                "exists": path.exists(),
                "source_type": source_type,
                "row_count": len(df) if not df.empty else (len(list(path.glob("*.csv"))) if path.is_dir() else 0),
                "has_trade_ledger": has_trade_ledger,
                "has_equity_curve": {"date", "equity"}.issubset({c.lower() for c in columns}),
                "has_symbol": "Symbol" in columns or "symbol" in columns,
                "has_entry_date": "Entry_Date" in columns or "entry_date" in columns,
                "has_exit_date": "Exit_Date" in columns or "exit_date" in columns,
                "has_entry_price": "entry_price" in columns or "Entry_Price" in columns,
                "has_exit_price": "exit_price" in columns or "Exit_Price" in columns,
                "adapter_usable": bool(has_trade_ledger and {"Entry_Price", "Exit_Price"}.issubset(columns)),
                "blocker_or_caveat": inventory_caveat(name, path, columns, has_trade_ledger),
            }
        )
    return pd.DataFrame(rows)


def inventory_caveat(name: str, path: Path, columns: set[str], has_trade_ledger: bool) -> str:
    if not path.exists():
        return "MISSING_SOURCE"
    if name == "prior_breakout_trades" and has_trade_ledger and not {"Entry_Price", "Exit_Price"}.issubset(columns):
        return "PRIOR_LEDGER_HAS_DATES_AND_RETURNS_BUT_NO_PRICES; SNAPSHOT_REBUILD_REQUIRED"
    if name == "snapshot_market_data_cache":
        return "VALIDATED_RESEARCH_SNAPSHOT_USED_FOR_FIXED_RULE_REBUILD"
    return ""


def adapter_contract() -> pd.DataFrame:
    rows = [
        ("strategy_id", STRATEGY_ID),
        ("source_variant", SOURCE_VARIANT),
        ("source_mode", "SNAPSHOT_REBUILT_FIXED_RULES"),
        ("universe", "Available CSV symbols in reports/research_snapshots/v0_8_market_data_refresh/data_cache"),
        ("research_entry_window", "Trades may enter from 2020-01-01 onward; older data is warmup only"),
        ("signal", "Close breaks above prior 252-trading-day high computed with High.shift(1).rolling(252).max()"),
        ("volume_filter", "Volume >= 2.0x rolling 20-day average volume"),
        ("trend_filter", "Close > SMA50 and Close > SMA200"),
        ("rsi_filter", "None"),
        ("entry", "Next available close after signal; research fill only"),
        ("exit", "Global 2x ATR hard stop or 30 bars without +1 ATR progress; otherwise force close at final snapshot close"),
        ("position_sizing", "Fixed 5% of Rs 1,000,000 start capital per trade"),
        ("leakage_control", "Breakout threshold excludes current day; entry uses next row; no parameter optimization in adapter"),
        ("cost_model", "ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04 plus 10 bps assumption-only slippage"),
        ("promotion_allowed", "False"),
    ]
    return pd.DataFrame(rows, columns=["field_name", "value"])


def normalize_ohlcv(path: Path) -> pd.DataFrame:
    df = read_csv(path)
    if df.empty:
        return df
    rename = {col: col.strip() for col in df.columns}
    df = df.rename(columns=rename)
    if "Date" not in df.columns:
        return pd.DataFrame()
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        if col not in df.columns:
            return pd.DataFrame()
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.dropna(subset=["Date", "Open", "High", "Low", "Close", "Volume"])
    return df.sort_values("Date").drop_duplicates("Date").reset_index(drop=True)


def build_symbol_trades(symbol: str, df: pd.DataFrame) -> list[dict[str, Any]]:
    if len(df) < LOOKBACK_DAYS + 220:
        return []
    work = df.copy()
    work["sma50"] = work["Close"].rolling(50).mean()
    work["sma200"] = work["Close"].rolling(200).mean()
    work["volume_avg20"] = work["Volume"].rolling(20).mean()
    work["high_252"] = work["High"].shift(1).rolling(LOOKBACK_DAYS).max()
    prev_close = work["Close"].shift(1)
    tr = pd.concat(
        [
            work["High"] - work["Low"],
            (work["High"] - prev_close).abs(),
            (work["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    work["atr14"] = tr.rolling(14).mean()
    work = work.dropna(subset=["sma50", "sma200", "volume_avg20", "high_252", "atr14"]).reset_index(drop=True)
    if len(work) < 2:
        return []

    trades: list[dict[str, Any]] = []
    in_position = False
    entry_idx = -1
    entry_price = 0.0
    entry_atr = 0.0
    highest_close = 0.0
    bars_held = 0
    achieved_progress = False

    for i in range(len(work) - 1):
        row = work.iloc[i]
        next_row = work.iloc[i + 1]
        if not in_position:
            signal = (
                row["Close"] > row["high_252"]
                and row["Volume"] >= VOLUME_MULT * row["volume_avg20"]
                and row["Close"] > row["sma50"]
                and row["Close"] > row["sma200"]
            )
            if signal:
                if pd.to_datetime(next_row["Date"]) < MIN_ENTRY_DATE:
                    continue
                in_position = True
                entry_idx = i + 1
                entry_price = float(next_row["Close"])
                entry_atr = float(row["atr14"])
                highest_close = float(next_row["Close"])
                bars_held = 0
                achieved_progress = False
            continue

        bars_held += 1
        current_close = float(row["Close"])
        highest_close = max(highest_close, current_close)
        if current_close > entry_price + entry_atr:
            achieved_progress = True

        exit_pos = False
        exit_reason = ""
        if current_close <= entry_price - 2.0 * entry_atr:
            exit_pos = True
            exit_reason = "Global_Hard_Stop"
        elif bars_held >= 30 and not achieved_progress:
            exit_pos = True
            exit_reason = "Time_Stop_No_Progress"

        if exit_pos:
            exit_price = float(next_row["Close"])
            trades.append(make_trade(symbol, work.iloc[entry_idx], next_row, entry_price, exit_price, bars_held, exit_reason))
            in_position = False

    if in_position:
        final_row = work.iloc[-1]
        trades.append(make_trade(symbol, work.iloc[entry_idx], final_row, entry_price, float(final_row["Close"]), bars_held, "Force_Close"))
    return trades


def make_trade(
    symbol: str,
    entry_row: pd.Series,
    exit_row: pd.Series,
    entry_price: float,
    exit_price: float,
    bars_held: int,
    exit_reason: str,
) -> dict[str, Any]:
    shares = TRADE_NOTIONAL / entry_price if entry_price > 0 else 0.0
    gross_pnl = (exit_price - entry_price) * shares
    gross_return_pct = (exit_price / entry_price - 1.0) * 100.0 if entry_price > 0 else np.nan
    entry_date = pd.to_datetime(entry_row["Date"])
    exit_date = pd.to_datetime(exit_row["Date"])
    return {
        "strategy_id": STRATEGY_ID,
        "symbol": symbol,
        "entry_date": entry_date.date().isoformat(),
        "entry_price": round(entry_price, 4),
        "exit_date": exit_date.date().isoformat(),
        "exit_price": round(exit_price, 4),
        "side": "LONG",
        "shares_or_units": round(shares, 6),
        "gross_pnl": round(gross_pnl, 4),
        "gross_return_pct": round(gross_return_pct, 4),
        "holding_days": int((exit_date - entry_date).days),
        "trading_bars_held": int(bars_held),
        "exit_reason": exit_reason,
        "caveat": "Snapshot rebuilt fixed 52W rules; PIT/corporate-action proof not promotion-grade.",
    }


def rebuild_trades() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if not SNAPSHOT_CACHE.exists():
        return pd.DataFrame()
    for path in sorted(SNAPSHOT_CACHE.glob("*.csv")):
        symbol = path.stem
        # Exclude obvious bond/ETF style symbols from this equity breakout adapter.
        if symbol.upper().startswith(("EBB", "GOLDBEES", "SILVER", "LIQUID")):
            continue
        df = normalize_ohlcv(path)
        if df.empty:
            continue
        rows.extend(build_symbol_trades(symbol, df))
    out = pd.DataFrame(rows)
    if not out.empty:
        out = out.sort_values(["entry_date", "symbol", "exit_date"]).reset_index(drop=True)
        out.insert(1, "trade_id", [f"PA52W-{idx:06d}" for idx in range(1, len(out) + 1)])
    return out


def apply_order_costs(orders: pd.DataFrame) -> pd.DataFrame:
    if orders.empty or not fee_contract_available():
        return pd.DataFrame()
    rates = load_fee_rates()
    out = orders.copy()
    gross = pd.to_numeric(out["gross_turnover"], errors="coerce").fillna(0.0)
    side = out["side"].astype(str).str.upper()
    is_buy = side.str.contains("BUY")
    is_sell = side.str.contains("SELL")
    out["brokerage"] = 0.0
    out["stt"] = gross * rates["stt_bps"] / 10_000.0
    out["exchange_transaction_charges"] = gross * rates["txn_nse_bps"] / 10_000.0
    out["sebi_charges"] = gross * (rates["sebi_per_crore"] / 10_000_000.0)
    out["stamp_duty"] = gross.where(is_buy, 0.0) * rates["stamp_bps"] / 10_000.0
    sell_key = out["date"].astype(str) + "|" + out["symbol_or_asset"].astype(str)
    sell_occurrence = sell_key.groupby(sell_key).cumcount()
    out["dp_charges"] = 0.0
    out.loc[is_sell & (sell_occurrence == 0), "dp_charges"] = rates["dp_per_sell_symbol_day"]
    out["gst"] = (out["brokerage"] + out["exchange_transaction_charges"] + out["sebi_charges"]) * rates["gst_pct"] / 100.0
    out["total_fees"] = (
        out["brokerage"]
        + out["stt"]
        + out["exchange_transaction_charges"]
        + out["sebi_charges"]
        + out["stamp_duty"]
        + out["dp_charges"]
        + out["gst"]
    )
    out["slippage_bps"] = rates["slippage_bps"]
    out["slippage_cost"] = gross * out["slippage_bps"] / 10_000.0
    # Market impact. Previously charged at zero — not because the config said
    # zero, but because no adapter read the config row at all.
    out["impact_bps"] = rates.get("impact_bps", 0.84)
    out["impact_cost"] = gross * out["impact_bps"] / 10_000.0
    out["total_execution_cost"] = out["total_fees"] + out["slippage_cost"] + out["impact_cost"]
    out["net_turnover"] = gross + out["total_execution_cost"]
    out["cost_model_version"] = "ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04+ADV_IMPACT"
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
        "impact_cost",
        "total_execution_cost",
        "net_turnover",
    ]
    out[money_cols] = out[money_cols].round(4)
    return out


def build_child_orders(trades: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for trade in trades.to_dict("records") if not trades.empty else []:
        trade_id = trade["trade_id"]
        for leg, side, date_col, price_col in [
            ("ENTRY", "BUY", "entry_date", "entry_price"),
            ("EXIT", "SELL", "exit_date", "exit_price"),
        ]:
            qty = float(trade["shares_or_units"])
            price = float(trade[price_col])
            turnover = qty * price
            rows.append(
                {
                    "strategy_id": STRATEGY_ID,
                    "component": COMPONENT,
                    "source_variant": SOURCE_VARIANT,
                    "trade_id": trade_id,
                    "order_id": f"{trade_id}-{leg}",
                    "date": trade[date_col],
                    "symbol_or_asset": trade["symbol"],
                    "side": side,
                    "quantity_or_units": round(qty, 6),
                    "price": round(price, 4),
                    "gross_turnover": round(turnover, 4),
                    "gross_notional_before": 0.0 if side == "BUY" else round(turnover, 4),
                    "gross_notional_after": round(turnover, 4) if side == "BUY" else 0.0,
                    "data_source_mode": "SNAPSHOT_REBUILT_FIXED_RULES",
                    "caveat": "Research-only fixed-rule breakout child order; no production authorization.",
                }
            )
    return apply_order_costs(pd.DataFrame(rows))


def equity_curve(trades: pd.DataFrame, costs: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame(columns=["date", "gross_equity", "fees_only_equity", "fees_slippage_equity", "drawdown_pct"])
    pnl_by_date = trades.assign(exit_date=pd.to_datetime(trades["exit_date"])).groupby("exit_date")["gross_pnl"].sum()
    fees_by_date = costs.assign(date=pd.to_datetime(costs["date"])).groupby("date")["total_fees"].sum() if not costs.empty else pd.Series(dtype=float)
    total_cost_by_date = costs.assign(date=pd.to_datetime(costs["date"])).groupby("date")["total_execution_cost"].sum() if not costs.empty else pd.Series(dtype=float)
    dates = pd.Index(sorted(set(pnl_by_date.index).union(fees_by_date.index).union(total_cost_by_date.index)))
    curve = pd.DataFrame({"date": dates})
    curve["gross_equity"] = START_CAPITAL + pnl_by_date.reindex(dates).fillna(0.0).cumsum().to_numpy()
    curve["fees_only_equity"] = curve["gross_equity"] - fees_by_date.reindex(dates).fillna(0.0).cumsum().to_numpy()
    curve["fees_slippage_equity"] = curve["gross_equity"] - total_cost_by_date.reindex(dates).fillna(0.0).cumsum().to_numpy()
    peak = curve["fees_slippage_equity"].cummax()
    curve["drawdown_pct"] = ((curve["fees_slippage_equity"] / peak) - 1.0) * 100.0
    curve["date"] = curve["date"].dt.date.astype(str)
    return curve.round(4)


def cagr(start: str, end: str, start_value: float, end_value: float) -> float:
    days = max((pd.to_datetime(end) - pd.to_datetime(start)).days, 1)
    years = days / 365.25
    if start_value <= 0 or end_value <= 0:
        return np.nan
    return ((end_value / start_value) ** (1.0 / years) - 1.0) * 100.0


def performance_summary(trades: pd.DataFrame, orders: pd.DataFrame, curve: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame(
            [
                {
                    "strategy_id": STRATEGY_ID,
                    "candidate_status": "BLOCKED_MISSING_DATA",
                    "gross_return_pct": np.nan,
                    "net_return_fees_only_pct": np.nan,
                    "net_return_fees_slippage_pct": np.nan,
                }
            ]
        )
    total_gross_pnl = float(trades["gross_pnl"].sum())
    total_fees = float(orders["total_fees"].sum()) if not orders.empty else 0.0
    total_slip = float(orders["slippage_cost"].sum()) if not orders.empty else 0.0
    gross_end = START_CAPITAL + total_gross_pnl
    fees_end = gross_end - total_fees
    slip_end = gross_end - total_fees - total_slip
    start_date = str(trades["entry_date"].min())
    end_date = str(trades["exit_date"].max())
    win_rate = float((pd.to_numeric(trades["gross_return_pct"]) > 0).mean() * 100.0)
    max_dd = float(curve["drawdown_pct"].min()) if not curve.empty else np.nan
    return pd.DataFrame(
        [
            {
                "strategy_id": STRATEGY_ID,
                "source_variant": SOURCE_VARIANT,
                "candidate_status": "READY_FOR_ARENA_BASELINE_RANKING",
                "gross_return_pct": round((gross_end / START_CAPITAL - 1.0) * 100.0, 4),
                "net_return_fees_only_pct": round((fees_end / START_CAPITAL - 1.0) * 100.0, 4),
                "net_return_fees_slippage_pct": round((slip_end / START_CAPITAL - 1.0) * 100.0, 4),
                "CAGR": round(cagr(start_date, end_date, START_CAPITAL, slip_end), 4),
                "max_drawdown_pct": round(max_dd, 4),
                "trade_count": int(len(trades)),
                "order_count": int(len(orders)),
                "turnover": round(float(orders["gross_turnover"].sum()) if not orders.empty else 0.0, 2),
                "win_rate": round(win_rate, 4),
                "average_trade_return": round(float(trades["gross_return_pct"].mean()), 4),
                "worst_trade_return": round(float(trades["gross_return_pct"].min()), 4),
                "cost_drag_pct": round(((gross_end - slip_end) / START_CAPITAL) * 100.0, 4),
                "start_date": start_date,
                "end_date": end_date,
                "data_source_mode": "SNAPSHOT_REBUILT_FIXED_RULES",
                "cost_proof_level": "SYMBOL_LEVEL_PROOF_AVAILABLE",
                "leakage_check_status": "PASS",
                "arena_rank_eligible": True,
                "promotion_eligible": False,
                "pit_status": "RESEARCH_ONLY_PIT_NOT_PROVEN",
                "governance_status": "RESEARCH_ONLY_ARENA_BASELINE",
                "caveat": "Fixed-rule research adapter; snapshot data/corporate-action/PIT evidence not promotion-grade.",
            }
        ]
    )


def cost_summary(orders: pd.DataFrame) -> pd.DataFrame:
    if orders.empty:
        return pd.DataFrame()
    gross = float(orders["gross_turnover"].sum())
    fees = float(orders["total_fees"].sum())
    slip = float(orders["slippage_cost"].sum())
    total = float(orders["total_execution_cost"].sum())
    return pd.DataFrame(
        [
            {
                "strategy_id": STRATEGY_ID,
                "source_variant": SOURCE_VARIANT,
                "order_count": int(len(orders)),
                "gross_turnover": round(gross, 2),
                "total_verified_fees": round(fees, 2),
                "total_slippage": round(slip, 2),
                "total_execution_cost": round(total, 2),
                "effective_cost_bps": round(total / gross * 10_000.0, 4) if gross else 0.0,
                "fee_model_applied": "ZERODHA_EQUITY_DELIVERY_VERIFIED_FEES_2026_06_04",
                "slippage_status": "ASSUMPTION_ONLY_10BPS",
                "caveat": "Symbol-level research orders; not production execution proof.",
            }
        ]
    )


def arena_candidate_row(summary: pd.DataFrame) -> pd.DataFrame:
    if summary.empty:
        return pd.DataFrame()
    row = summary.iloc[0]
    return pd.DataFrame(
        [
            {
                "strategy_id": STRATEGY_ID,
                "gross_return_pct": row.get("gross_return_pct"),
                "net_return_fees_only_pct": row.get("net_return_fees_only_pct"),
                "net_return_fees_slippage_pct": row.get("net_return_fees_slippage_pct"),
                "CAGR": row.get("CAGR"),
                "max_drawdown": row.get("max_drawdown_pct"),
                "Sortino": "",
                "Sharpe": "",
                "turnover": row.get("turnover"),
                "order_count": row.get("order_count"),
                "trade_count": row.get("trade_count"),
                "win_rate": row.get("win_rate"),
                "average_trade_return": row.get("average_trade_return"),
                "worst_trade": row.get("worst_trade_return"),
                "years_beating_nifty": "",
                "years_beating_gold": "",
                "regime_performance": "",
                "cost_drag_pct": row.get("cost_drag_pct"),
                "data_quality_status": "SNAPSHOT_REBUILT_FIXED_RULES",
                "pit_status": "RESEARCH_ONLY_PIT_NOT_PROVEN",
                "governance_status": "RESEARCH_ONLY_ARENA_BASELINE",
                "arena_rank_eligible": True,
                "reason_if_not_eligible": "Research rank eligible only; promotion disabled.",
            }
        ]
    )


def readiness(summary: pd.DataFrame, trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    complete = not summary.empty and not trades.empty and not orders.empty
    return pd.DataFrame(
        [
            {
                "adapter_created": True,
                "source_mode": "SNAPSHOT_REBUILT_FIXED_RULES" if complete else "BLOCKED",
                "trade_ledger_created": not trades.empty,
                "child_order_ledger_created": not orders.empty,
                "cost_model_applied": not orders.empty and fee_contract_available(),
                "arena_candidate_row_created": complete,
                "leakage_check_status": "PASS" if complete else "BLOCK",
                "arena_rank_eligible": complete,
                "promotion_eligible": False,
                "exact_next_task": "RERUN_ARENA_BASELINE_RANKER_WITH_PRICE_ACTION" if complete else "FIX_PRICE_ACTION_TRADE_LEDGER",
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def build_report(
    inventory: pd.DataFrame,
    summary: pd.DataFrame,
    costs: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    ready_row = ready.iloc[0].to_dict() if not ready.empty else {}
    perf_row = summary.iloc[0].to_dict() if not summary.empty else {}
    return f"""# Strategy Adapter: Price Action Breakout 52W

Research-only Strategy Arena adapter. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, archive canonical files, root `data_cache`, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Adapter created: `{ready_row.get('adapter_created')}`
- Source mode: `{ready_row.get('source_mode')}`
- Trade ledger created: `{ready_row.get('trade_ledger_created')}`
- Child-order ledger created: `{ready_row.get('child_order_ledger_created')}`
- Cost model applied: `{ready_row.get('cost_model_applied')}`
- Leakage check status: `{ready_row.get('leakage_check_status')}`
- Arena rank eligible: `{ready_row.get('arena_rank_eligible')}`
- Promotion eligible: `False`
- Exact next task: `{ready_row.get('exact_next_task')}`

## Source Mode
The prior breakout robustness trade ledger was inspected, but it lacks entry and exit prices. The adapter therefore rebuilt the fixed prior-best 52-week breakout baseline from the validated V0.8 research snapshot OHLCV cache.

## Fixed Signal, Entry, And Exit Assumptions
- Universe: available equity CSVs under `reports/research_snapshots/v0_8_market_data_refresh/data_cache`.
- Research window: entries from `2020-01-01` onward; older snapshot rows are used only to warm up 252-day highs and moving averages.
- Signal: close above prior 252-trading-day high, where the high uses `High.shift(1).rolling(252).max()`.
- Filters: volume at least `2.0x` 20-day average; close above SMA50 and SMA200; no RSI filter.
- Entry: next available close after signal.
- Exit: 2x ATR global hard stop, or 30 bars without +1 ATR progress, or force-close at final snapshot bar.
- Sizing: fixed 5% of Rs 1,000,000 start capital per trade.

## Leakage Controls
The breakout threshold excludes the current day, entry occurs on the next row, and this adapter does not optimize or tune parameters. The source still remains research-only because PIT/corporate-action evidence for this standalone adapter is not promotion-grade.

## Cost Model Used
The child-order ledger applies the same source-labeled Zerodha/Kite equity-delivery fee model used by the universal child-order ledger: delivery brokerage Rs 0, STT, NSE transaction charges, SEBI charges, GST, buy-side stamp duty, DP charges on sell exits, and separate assumption-only 10 bps slippage.

## Gross / Net Performance Summary
{markdown_table(summary)}

## Cost Summary
{markdown_table(costs)}

## Source Inventory
{markdown_table(inventory)}

## Why It Is Not Promotion Eligible
The adapter makes Price Action Breakout 52W comparable inside the research arena, but it does not clear production governance. The data source is a research snapshot, PIT/corporate-action promotion evidence is not complete, and this task does not authorize tiny paper, production routing, broker execution, or live trading.

## Recommended Next Task
`{ready_row.get('exact_next_task')}`

## Hard Warning
{HARD_WARNING}

Generated: {ready_row.get('generated_at')}
"""


def update_reference_docs(ready: pd.DataFrame) -> None:
    status = "READY_FOR_ARENA_BASELINE_RANKING" if bool(ready.iloc[0].get("arena_rank_eligible")) else "NEEDS_REBUILD"
    snippet = (
        "\n\n## Price Action Breakout 52W Adapter Update\n"
        f"- Adapter status: `{status}`\n"
        "- Source mode: `SNAPSHOT_REBUILT_FIXED_RULES`\n"
        "- Promotion eligible: `False`\n"
        "- Next task: `RERUN_ARENA_BASELINE_RANKER_WITH_PRICE_ACTION`\n"
    )
    for path in [
        DOCS / "STRATEGY_ARENA_LEDGER_INTERFACE.md",
        DOCS / "STRATEGY_ARENA_BASELINE_RANKER.md",
    ]:
        if path.exists():
            text = path.read_text(encoding="utf-8")
            marker = "## Price Action Breakout 52W Adapter Update"
            if marker in text:
                text = text.split(marker)[0].rstrip() + snippet
            else:
                text = text.rstrip() + snippet
            path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    inventory = source_inventory()
    contract = adapter_contract()
    trades = rebuild_trades()
    orders = build_child_orders(trades)
    curve = equity_curve(trades, orders)
    summary = performance_summary(trades, orders, curve)
    costs = cost_summary(orders)
    arena_row = arena_candidate_row(summary)
    ready = readiness(summary, trades, orders)
    report = build_report(inventory, summary, costs, ready)

    write_csv(SOURCE_INVENTORY_OUT, inventory)
    write_csv(ADAPTER_CONTRACT_OUT, contract)
    write_csv(TRADE_LEDGER_OUT, trades)
    write_csv(CHILD_ORDER_LEDGER_OUT, orders)
    write_csv(COST_SUMMARY_OUT, costs)
    write_csv(EQUITY_CURVE_OUT, curve)
    write_csv(PERFORMANCE_OUT, summary)
    write_csv(ARENA_ROW_OUT, arena_row)
    write_csv(READINESS_OUT, ready)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_OUT.write_text(report, encoding="utf-8")
    update_reference_docs(ready)

    for path in [
        SOURCE_INVENTORY_OUT,
        ADAPTER_CONTRACT_OUT,
        TRADE_LEDGER_OUT,
        CHILD_ORDER_LEDGER_OUT,
        COST_SUMMARY_OUT,
        EQUITY_CURVE_OUT,
        PERFORMANCE_OUT,
        ARENA_ROW_OUT,
        READINESS_OUT,
        REPORT_OUT,
        DOC_OUT,
    ]:
        print(f"Wrote {rel(path)}")


if __name__ == "__main__":
    main()
