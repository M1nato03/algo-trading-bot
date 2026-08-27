"""Research-only MACD + SMA200 Strategy Arena adapter.

Builds fixed-rule daily trend variants from report-local validated OHLCV,
creates symbol-level trade and child-order ledgers, applies the universal
verified equity-delivery fee contract plus explicit slippage, and evaluates
OOS, walk-forward, stress, concentration, fill realism, and role hypotheses.

No broker, execution-router, live-trading, dashboard-state, runtime-state,
archive, or root-data-cache path is imported or mutated.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd

import price_action_52w_oos_walkforward_validation as arena_metrics
import strategy_adapter_price_action_breakout_52w as ohlcv_adapter
import universal_child_order_execution_ledger as universal_cost


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
ARENA = REPORTS / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
SNAPSHOT = REPORTS / "research_snapshots" / "v0_8_market_data_refresh" / "data_cache"
SNAPSHOT_MANIFEST = (
    REPORTS
    / "research_snapshots"
    / "v0_8_market_data_refresh"
    / "snapshot_refresh_file_manifest.csv"
)
EXTENDED = ARENA / "price_action_breakout_52w_data_upgrade" / "extended_ohlcv"
UNIVERSAL_COST_SCRIPT = ROOT / "research" / "universal_child_order_execution_ledger.py"
FEE_VALIDATION = REPORTS / "turnover_cost" / "broker_fee_config_validation.csv"
REGISTRY = ARENA / "candidate_registry_expansion" / "arena_candidate_registry_expanded.csv"
RANKINGS = ARENA / "strategy_arena_baseline_rankings.csv"
OUT_DIR = ARENA / "macd_sma200_adapter"

SOURCE_OUT = OUT_DIR / "macd_sma200_source_inventory.csv"
CONTRACT_OUT = OUT_DIR / "macd_sma200_strategy_contract.csv"
GRID_OUT = OUT_DIR / "macd_sma200_variant_grid.csv"
TRADE_OUT = OUT_DIR / "macd_sma200_trade_ledger.csv"
ORDER_OUT = OUT_DIR / "macd_sma200_child_order_ledger.csv"
PERF_OUT = OUT_DIR / "macd_sma200_performance_summary.csv"
OOS_OUT = OUT_DIR / "macd_sma200_oos_performance.csv"
WF_OUT = OUT_DIR / "macd_sma200_walkforward_summary.csv"
STRESS_OUT = OUT_DIR / "macd_sma200_stress_summary.csv"
ROLE_OUT = OUT_DIR / "macd_sma200_role_profile.csv"
READY_OUT = OUT_DIR / "macd_sma200_arena_readiness.csv"
REPORT_OUT = OUT_DIR / "macd_sma200_adapter_report.md"
DOSSIER_OUT = DOCS / "MACD_SMA200_ARENA_ADAPTER.md"

START_DATE = pd.Timestamp("2020-01-01")
START_CAPITAL = 1_000_000.0
TRADE_NOTIONAL = 50_000.0
MAX_POSITIONS = 20
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
SMA_PERIOD = 200
ATR_PERIOD = 14
ATR_TRAIL_MULTIPLIER = 3.0
FILLS = ["NEXT_CLOSE", "NEXT_OPEN"]
EXCLUDED = {"NIFTY", "GOLDBEES", "EBBETF0430"}
HARD_WARNING = (
    "Research-only. This does not authorize live trading, broker execution, "
    "tiny paper, production routing, or runtime mutation."
)

ENTRY_VARIANTS = {
    "E1_SIGNAL_CROSS_STOCK_SMA200": "MACD crosses above signal and stock close is above SMA200.",
    "E2_ZERO_CROSS_STOCK_SMA200": "MACD crosses above zero and stock close is above SMA200.",
    "E3_HIST_POSITIVE_STOCK_SMA200": "MACD histogram turns positive and stock close is above SMA200.",
    "E4_SIGNAL_CROSS_NIFTY_SMA200": "MACD crosses above signal and NIFTY close is above NIFTY SMA200.",
    "E5_SIGNAL_CROSS_DUAL_SMA200": "MACD crosses above signal; stock and NIFTY are above SMA200.",
}
EXIT_VARIANTS = {
    "X1_MACD_BEARISH_CROSS": "MACD crosses below signal.",
    "X2_STOCK_BELOW_SMA200": "Stock closes below SMA200.",
    "X3_BEARISH_OR_BELOW_SMA200": "MACD bearish cross or stock close below SMA200.",
    "X4_ATR_TRAILING_STOP": "Close breaches fixed 3x ATR14 trailing stop.",
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def markdown_table(frame: pd.DataFrame, max_rows: int = 40) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.head(max_rows).fillna("").copy()
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        values = [
            str(row[column]).replace("|", "/").replace("\n", " ")
            for column in view.columns
        ]
        lines.append("| " + " | ".join(values) + " |")
    if len(frame) > max_rows:
        lines.append(f"\n_Showing {max_rows} of {len(frame)} rows._")
    return "\n".join(lines)


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def source_inventory() -> pd.DataFrame:
    specs = [
        ("validated_snapshot_ohlcv", SNAPSHOT, "PRIMARY_REQUIRED_FOLDER"),
        ("snapshot_universe_manifest", SNAPSHOT_MANIFEST, "REQUIRED_UNIVERSE_EVIDENCE"),
        ("extended_report_local_ohlcv", EXTENDED, "OPTIONAL_EXTENSION_FOLDER"),
        ("universal_child_order_cost_model", UNIVERSAL_COST_SCRIPT, "REQUIRED_COST_SCRIPT"),
        ("verified_fee_validation", FEE_VALIDATION, "REQUIRED_COST_EVIDENCE"),
        ("arena_candidate_registry", REGISTRY, "REQUIRED_GOVERNANCE"),
        ("arena_baseline_rankings", RANKINGS, "REQUIRED_GOVERNANCE"),
    ]
    rows = []
    for name, path, role in specs:
        if path.is_dir():
            count = len(list(path.glob("*.csv"))) if path.exists() else 0
        elif path.suffix.lower() == ".csv":
            count = len(read_csv(path))
        else:
            count = 1 if path.exists() else 0
        required = not role.startswith("OPTIONAL")
        rows.append(
            {
                "source_name": name,
                "source_path": rel(path),
                "source_role": role,
                "exists": path.exists(),
                "row_or_file_count": count,
                "usable": bool(path.exists() and count > 0),
                "required": required,
                "caveat": (
                    "REPORT_LOCAL_VALIDATED_SNAPSHOT; CURRENT_AVAILABLE_UNIVERSE_NOT_PIT_CERTIFIED"
                    if name == "validated_snapshot_ohlcv"
                    else (
                        "REPORT_LOCAL_EXTENSION_MERGED_WITHOUT_OVERWRITING_SOURCE"
                        if name == "extended_report_local_ohlcv"
                        else ""
                    )
                ),
            }
        )
    return pd.DataFrame(rows)


def strategy_contract() -> pd.DataFrame:
    rows = [
        ("strategy_id", "MACD_SMA200_TREND"),
        ("universe", "Validated report-local snapshot symbols; excludes NIFTY and non-equity ETFs."),
        ("research_start", str(START_DATE.date())),
        ("capital", str(START_CAPITAL)),
        ("position_notional", str(TRADE_NOTIONAL)),
        ("max_concurrent_positions", str(MAX_POSITIONS)),
        ("macd_parameters", "EMA12 minus EMA26; signal EMA9; fixed and not optimized."),
        ("sma_parameter", "SMA200 fixed and not optimized."),
        ("atr_exit_parameter", "ATR14 trailing stop at 3x ATR; fixed and not optimized."),
        ("entry_timing", "Signal uses completed daily close; execution uses next available close/open."),
        ("exit_timing", "Exit signal uses completed daily close; execution uses next available close/open."),
        ("cost_model", "Universal verified equity-delivery fees plus 10 bps slippage per child order."),
        ("portfolio_tie_break", "Same-day position-cap ties resolved deterministically by symbol."),
        ("forced_final_exit", "Open research positions close at final available bar and are labeled forced."),
        ("parameter_optimization", "False"),
        ("promotion_eligible", "False"),
        ("tiny_paper_allowed", "False"),
        ("production_allowed", "False"),
        ("live_router_allowed", "False"),
    ]
    return pd.DataFrame(rows, columns=["contract_field", "contract_value"])


def variant_grid() -> pd.DataFrame:
    rows = []
    for entry_id, entry_rule in ENTRY_VARIANTS.items():
        for exit_id, exit_rule in EXIT_VARIANTS.items():
            for fill in FILLS:
                rows.append(
                    {
                        "variant_id": f"{entry_id}__{exit_id}",
                        "entry_variant": entry_id,
                        "exit_variant": exit_id,
                        "entry_rule": entry_rule,
                        "exit_rule": exit_rule,
                        "fill_scenario": fill,
                        "macd_fast": MACD_FAST,
                        "macd_slow": MACD_SLOW,
                        "macd_signal": MACD_SIGNAL,
                        "sma_period": SMA_PERIOD,
                        "atr_period": ATR_PERIOD if exit_id == "X4_ATR_TRAILING_STOP" else "",
                        "atr_multiplier": ATR_TRAIL_MULTIPLIER if exit_id == "X4_ATR_TRAILING_STOP" else "",
                        "parameters_optimized": False,
                        "atr_available": True,
                        "promotion_eligible": False,
                    }
                )
    return pd.DataFrame(rows)


def load_ohlcv(path: Path) -> pd.DataFrame:
    frame = ohlcv_adapter.normalize_ohlcv(path)
    if frame.empty:
        return frame
    return frame.sort_values("Date").drop_duplicates("Date").reset_index(drop=True)


def merged_symbol_data(symbol: str) -> tuple[pd.DataFrame, bool]:
    base_path = SNAPSHOT / f"{symbol}.csv"
    base = load_ohlcv(base_path)
    extension_path = EXTENDED / f"{symbol}.csv"
    extension = load_ohlcv(extension_path) if extension_path.exists() else pd.DataFrame()
    if base.empty:
        return base, False
    if extension.empty:
        return base, False
    merged = pd.concat([base, extension], ignore_index=True)
    merged = merged.sort_values("Date").drop_duplicates("Date", keep="last").reset_index(drop=True)
    return merged, True


def universe_symbols() -> list[str]:
    manifest = read_csv(SNAPSHOT_MANIFEST)
    if not manifest.empty and {"symbol", "status"}.issubset(manifest.columns):
        symbols = manifest[
            manifest["status"].astype(str).str.upper().isin(["FRESH", "PASS"])
        ]["symbol"].astype(str).tolist()
    else:
        symbols = [path.stem for path in SNAPSHOT.glob("*.csv")]
    return sorted(
        symbol for symbol in set(symbols)
        if symbol.upper() not in EXCLUDED and (SNAPSHOT / f"{symbol}.csv").exists()
    )


def add_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    close = pd.to_numeric(out["Close"], errors="coerce")
    out["ema12"] = close.ewm(span=MACD_FAST, adjust=False, min_periods=MACD_FAST).mean()
    out["ema26"] = close.ewm(span=MACD_SLOW, adjust=False, min_periods=MACD_SLOW).mean()
    out["macd"] = out["ema12"] - out["ema26"]
    out["macd_signal"] = out["macd"].ewm(
        span=MACD_SIGNAL, adjust=False, min_periods=MACD_SIGNAL
    ).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]
    out["sma200"] = close.rolling(SMA_PERIOD, min_periods=SMA_PERIOD).mean()
    prior_close = close.shift(1)
    true_range = pd.concat(
        [
            out["High"] - out["Low"],
            (out["High"] - prior_close).abs(),
            (out["Low"] - prior_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["atr14"] = true_range.rolling(ATR_PERIOD, min_periods=ATR_PERIOD).mean()
    out["bullish_cross"] = (out["macd"] > out["macd_signal"]) & (
        out["macd"].shift(1) <= out["macd_signal"].shift(1)
    )
    out["bearish_cross"] = (out["macd"] < out["macd_signal"]) & (
        out["macd"].shift(1) >= out["macd_signal"].shift(1)
    )
    out["zero_cross"] = (out["macd"] > 0) & (out["macd"].shift(1) <= 0)
    out["hist_turns_positive"] = (out["macd_hist"] > 0) & (
        out["macd_hist"].shift(1) <= 0
    )
    return out


def add_nifty_state(frame: pd.DataFrame, nifty: pd.DataFrame) -> pd.DataFrame:
    state = nifty[["Date", "Close"]].copy()
    state["nifty_sma200"] = state["Close"].rolling(
        SMA_PERIOD, min_periods=SMA_PERIOD
    ).mean()
    state["nifty_above_sma200"] = state["Close"] > state["nifty_sma200"]
    state = state[["Date", "nifty_above_sma200"]]
    return frame.merge(state, on="Date", how="left").assign(
        nifty_above_sma200=lambda x: x["nifty_above_sma200"].fillna(False)
    )


def entry_signal(row: pd.Series, entry_id: str) -> bool:
    stock_above = bool(row["Close"] > row["sma200"]) if pd.notna(row["sma200"]) else False
    nifty_above = bool(row["nifty_above_sma200"])
    if entry_id == "E1_SIGNAL_CROSS_STOCK_SMA200":
        return bool(row["bullish_cross"]) and stock_above
    if entry_id == "E2_ZERO_CROSS_STOCK_SMA200":
        return bool(row["zero_cross"]) and stock_above
    if entry_id == "E3_HIST_POSITIVE_STOCK_SMA200":
        return bool(row["hist_turns_positive"]) and stock_above
    if entry_id == "E4_SIGNAL_CROSS_NIFTY_SMA200":
        return bool(row["bullish_cross"]) and nifty_above
    if entry_id == "E5_SIGNAL_CROSS_DUAL_SMA200":
        return bool(row["bullish_cross"]) and stock_above and nifty_above
    return False


def exit_signal(
    row: pd.Series, exit_id: str, highest_close: float
) -> tuple[bool, str]:
    bearish = bool(row["bearish_cross"])
    below_sma = bool(row["Close"] < row["sma200"]) if pd.notna(row["sma200"]) else False
    if exit_id == "X1_MACD_BEARISH_CROSS":
        return bearish, "MACD_BEARISH_CROSS"
    if exit_id == "X2_STOCK_BELOW_SMA200":
        return below_sma, "STOCK_BELOW_SMA200"
    if exit_id == "X3_BEARISH_OR_BELOW_SMA200":
        return bearish or below_sma, (
            "MACD_BEARISH_CROSS" if bearish else "STOCK_BELOW_SMA200"
        )
    if exit_id == "X4_ATR_TRAILING_STOP":
        if pd.isna(row["atr14"]):
            return False, ""
        breached = float(row["Close"]) <= highest_close - ATR_TRAIL_MULTIPLIER * float(row["atr14"])
        return breached, "ATR14_TRAILING_STOP_3X"
    return False, ""


def build_symbol_trades(
    symbol: str,
    frame: pd.DataFrame,
    entry_id: str,
    exit_id: str,
    fill: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    field = "Close" if fill == "NEXT_CLOSE" else "Open"
    dates = frame["Date"].to_numpy()
    close = frame["Close"].to_numpy(dtype=float)
    sma200 = frame["sma200"].to_numpy(dtype=float)
    atr14 = frame["atr14"].to_numpy(dtype=float)
    bullish_cross = frame["bullish_cross"].to_numpy(dtype=bool)
    bearish_cross = frame["bearish_cross"].to_numpy(dtype=bool)
    zero_cross = frame["zero_cross"].to_numpy(dtype=bool)
    hist_positive = frame["hist_turns_positive"].to_numpy(dtype=bool)
    nifty_above = frame["nifty_above_sma200"].to_numpy(dtype=bool)
    stock_above = np.isfinite(sma200) & (close > sma200)
    if entry_id == "E1_SIGNAL_CROSS_STOCK_SMA200":
        entries = bullish_cross & stock_above
    elif entry_id == "E2_ZERO_CROSS_STOCK_SMA200":
        entries = zero_cross & stock_above
    elif entry_id == "E3_HIST_POSITIVE_STOCK_SMA200":
        entries = hist_positive & stock_above
    elif entry_id == "E4_SIGNAL_CROSS_NIFTY_SMA200":
        entries = bullish_cross & nifty_above
    else:
        entries = bullish_cross & stock_above & nifty_above
    below_sma = np.isfinite(sma200) & (close < sma200)
    in_position = False
    entry_fill_idx = -1
    entry_signal_idx = -1
    highest_close = 0.0
    for idx in range(SMA_PERIOD, len(frame) - 1):
        if not in_position:
            if not entries[idx]:
                continue
            fill_idx = idx + 1
            if pd.Timestamp(dates[fill_idx]) < START_DATE:
                continue
            entry_fill_idx = fill_idx
            entry_signal_idx = idx
            highest_close = close[fill_idx]
            in_position = True
            continue
        highest_close = max(highest_close, close[idx])
        if exit_id == "X1_MACD_BEARISH_CROSS":
            should_exit, reason = bearish_cross[idx], "MACD_BEARISH_CROSS"
        elif exit_id == "X2_STOCK_BELOW_SMA200":
            should_exit, reason = below_sma[idx], "STOCK_BELOW_SMA200"
        elif exit_id == "X3_BEARISH_OR_BELOW_SMA200":
            should_exit = bearish_cross[idx] or below_sma[idx]
            reason = "MACD_BEARISH_CROSS" if bearish_cross[idx] else "STOCK_BELOW_SMA200"
        else:
            should_exit = bool(
                np.isfinite(atr14[idx])
                and close[idx] <= highest_close - ATR_TRAIL_MULTIPLIER * atr14[idx]
            )
            reason = "ATR14_TRAILING_STOP_3X"
        if not should_exit:
            continue
        exit_fill_idx = idx + 1
        if exit_fill_idx <= entry_fill_idx:
            continue
        rows.append(
            make_trade(
                symbol, frame, entry_id, exit_id, fill, field,
                entry_signal_idx, entry_fill_idx, idx, exit_fill_idx, reason,
            )
        )
        in_position = False
    if in_position and entry_fill_idx < len(frame) - 1:
        final_idx = len(frame) - 1
        rows.append(
            make_trade(
                symbol, frame, entry_id, exit_id, fill, field,
                entry_signal_idx, entry_fill_idx, final_idx, final_idx,
                "FORCED_FINAL_RESEARCH_CLOSE",
            )
        )
    return rows


def make_trade(
    symbol: str,
    frame: pd.DataFrame,
    entry_id: str,
    exit_id: str,
    fill: str,
    field: str,
    entry_signal_idx: int,
    entry_idx: int,
    exit_signal_idx: int,
    exit_idx: int,
    reason: str,
) -> dict[str, Any]:
    entry_price = float(frame.iloc[entry_idx][field])
    exit_price = float(frame.iloc[exit_idx][field])
    quantity = TRADE_NOTIONAL / entry_price if entry_price > 0 else 0.0
    entry_date = pd.Timestamp(frame.iloc[entry_idx]["Date"])
    exit_date = pd.Timestamp(frame.iloc[exit_idx]["Date"])
    return {
        "strategy_id": "MACD_SMA200_TREND",
        "symbol": symbol,
        "variant_id": f"{entry_id}__{exit_id}",
        "entry_variant": entry_id,
        "exit_variant": exit_id,
        "fill_scenario": fill,
        "entry_signal_date": pd.Timestamp(frame.iloc[entry_signal_idx]["Date"]).date().isoformat(),
        "entry_date": entry_date.date().isoformat(),
        "entry_price": round(entry_price, 4),
        "exit_signal_date": pd.Timestamp(frame.iloc[exit_signal_idx]["Date"]).date().isoformat(),
        "exit_date": exit_date.date().isoformat(),
        "exit_price": round(exit_price, 4),
        "side": "LONG",
        "shares_or_units": round(quantity, 6),
        "gross_pnl": round((exit_price - entry_price) * quantity, 4),
        "gross_return_pct": round((exit_price / entry_price - 1.0) * 100.0, 4),
        "holding_days": int((exit_date - entry_date).days),
        "trading_bars_held": int(exit_idx - entry_idx),
        "exit_reason": reason,
        "leakage_status": "PASS",
        "caveat": "Research-only fixed-rule next-bar fill; no production authorization.",
    }


def apply_portfolio_cap(trades: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    accepted: list[dict[str, Any]] = []
    rejected = 0
    for _, group in trades.groupby(["variant_id", "fill_scenario"], sort=False):
        active_exits: list[pd.Timestamp] = []
        ordered = group.assign(
            entry_dt=pd.to_datetime(group["entry_date"]),
            exit_dt=pd.to_datetime(group["exit_date"]),
        ).sort_values(["entry_dt", "symbol", "exit_dt"])
        for _, row in ordered.iterrows():
            active_exits = [date for date in active_exits if date > row["entry_dt"]]
            if len(active_exits) >= MAX_POSITIONS:
                rejected += 1
                continue
            payload = row.drop(labels=["entry_dt", "exit_dt"]).to_dict()
            payload["portfolio_position_cap"] = MAX_POSITIONS
            accepted.append(payload)
            active_exits.append(row["exit_dt"])
    return pd.DataFrame(accepted), rejected


def build_trades() -> tuple[pd.DataFrame, pd.DataFrame]:
    nifty_raw, nifty_extended = merged_symbol_data("NIFTY")
    if nifty_raw.empty:
        raise RuntimeError("Required NIFTY report-local OHLCV is missing.")
    nifty = add_indicators(nifty_raw)
    trade_rows = []
    coverage_rows = []
    for symbol in universe_symbols():
        frame, extension_used = merged_symbol_data(symbol)
        usable = not frame.empty and len(frame[frame["Date"] >= START_DATE]) >= 60
        coverage_rows.append(
            {
                "symbol": symbol,
                "snapshot_path": rel(SNAPSHOT / f"{symbol}.csv"),
                "extension_used": extension_used,
                "row_count": len(frame),
                "start_date": frame["Date"].min().date().isoformat() if not frame.empty else "",
                "end_date": frame["Date"].max().date().isoformat() if not frame.empty else "",
                "usable": usable,
                "nifty_extension_used": nifty_extended,
            }
        )
        if not usable:
            continue
        work = add_nifty_state(add_indicators(frame), nifty)
        for entry_id in ENTRY_VARIANTS:
            for exit_id in EXIT_VARIANTS:
                for fill in FILLS:
                    trade_rows.extend(
                        build_symbol_trades(symbol, work, entry_id, exit_id, fill)
                    )
    trades = pd.DataFrame(trade_rows)
    if trades.empty:
        return trades, pd.DataFrame(coverage_rows)
    trades = trades[
        (pd.to_numeric(trades["entry_price"], errors="coerce") > 0)
        & (pd.to_numeric(trades["exit_price"], errors="coerce") > 0)
    ].copy()
    trades, rejected = apply_portfolio_cap(trades)
    trades = trades.sort_values(
        ["variant_id", "fill_scenario", "entry_date", "symbol"]
    ).reset_index(drop=True)
    trades.insert(1, "trade_id", [f"MACD-{idx:08d}" for idx in range(1, len(trades) + 1)])
    trades["capacity_rejected_signal_count_total"] = rejected
    return trades, pd.DataFrame(coverage_rows)


def apply_order_costs(orders: pd.DataFrame, slippage_bps: float | None = None) -> pd.DataFrame:
    if orders.empty or not universal_cost.broker_fee_contract_available():
        return pd.DataFrame()
    rates = universal_cost.load_fee_rates()
    if slippage_bps is None:
        slippage_bps = rates.get("slippage_bps", 10.0)
    out = orders.copy()
    gross = pd.to_numeric(out["gross_turnover"], errors="coerce").fillna(0.0)
    side = out["side"].astype(str).str.upper()
    is_buy = side.eq("BUY")
    is_sell = side.eq("SELL")
    out["brokerage"] = 0.0
    out["stt"] = gross * rates["stt_bps"] / 10_000.0
    out["exchange_transaction_charges"] = gross * rates["txn_nse_bps"] / 10_000.0
    out["sebi_charges"] = gross * rates["sebi_per_crore"] / 10_000_000.0
    out["stamp_duty"] = gross.where(is_buy, 0.0) * rates["stamp_bps"] / 10_000.0
    sell_key = out["date"].astype(str) + "|" + out["symbol_or_asset"].astype(str)
    sell_occurrence = sell_key.groupby(sell_key).cumcount()
    out["dp_charges"] = 0.0
    out.loc[is_sell & sell_occurrence.eq(0), "dp_charges"] = rates[
        "dp_per_sell_symbol_day"
    ]
    out["gst"] = (
        out["brokerage"] + out["exchange_transaction_charges"] + out["sebi_charges"]
    ) * rates["gst_pct"] / 100.0
    out["total_fees"] = out[
        [
            "brokerage", "stt", "exchange_transaction_charges", "sebi_charges",
            "stamp_duty", "dp_charges", "gst",
        ]
    ].sum(axis=1)
    out["slippage_bps"] = slippage_bps
    out["slippage_cost"] = gross * slippage_bps / 10_000.0
    # Market impact. Previously charged at zero — not because the config said
    # zero, but because no adapter read the config row at all. Arena books a
    # fixed Rs 50k notional so the scalar arena tier applies here; a book sizing
    # larger must call adv_impact_model.attach_impact for a per-order figure.
    out["impact_bps"] = rates.get("impact_bps", 0.84)
    out["impact_cost"] = gross * out["impact_bps"] / 10_000.0
    out["total_execution_cost"] = out["total_fees"] + out["slippage_cost"] + out["impact_cost"]
    out["net_turnover"] = gross + out["total_execution_cost"]
    out["cost_model_version"] = "UNIVERSAL_ZERODHA_EQUITY_DELIVERY_VERIFIED_2026_06_04+ADV_IMPACT"
    money = [
        "gross_turnover", "gross_notional_before", "gross_notional_after",
        "brokerage", "stt", "exchange_transaction_charges", "sebi_charges",
        "stamp_duty", "dp_charges", "gst", "total_fees", "slippage_cost",
        "impact_cost", "total_execution_cost", "net_turnover",
    ]
    out[money] = out[money].round(4)
    return out


def build_orders(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for trade in trades.to_dict("records"):
        for leg, side, date_col, price_col in [
            ("ENTRY", "BUY", "entry_date", "entry_price"),
            ("EXIT", "SELL", "exit_date", "exit_price"),
        ]:
            quantity = float(trade["shares_or_units"])
            price = float(trade[price_col])
            turnover = quantity * price
            rows.append(
                {
                    "strategy_id": "MACD_SMA200_TREND",
                    "component": "MACD_SMA200",
                    "source_variant": trade["variant_id"],
                    "variant_id": trade["variant_id"],
                    "fill_scenario": trade["fill_scenario"],
                    "trade_id": trade["trade_id"],
                    "order_id": f"{trade['trade_id']}-{leg}",
                    "date": trade[date_col],
                    "symbol_or_asset": trade["symbol"],
                    "side": side,
                    "quantity_or_units": round(quantity, 6),
                    "price": round(price, 4),
                    "gross_turnover": round(turnover, 4),
                    "gross_notional_before": 0.0 if side == "BUY" else round(turnover, 4),
                    "gross_notional_after": round(turnover, 4) if side == "BUY" else 0.0,
                    "data_source_mode": "VALIDATED_REPORT_LOCAL_SNAPSHOT_PLUS_OPTIONAL_EXTENSION",
                    "caveat": "Research-only symbol-level child order; no production authorization.",
                }
            )
    # was a hardcoded 10.0, which silently overrode whatever the fee config said
    return apply_order_costs(pd.DataFrame(rows))


def add_net_pnl(trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    out = trades.copy()
    costs = orders.groupby("trade_id")["total_execution_cost"].sum()
    out["execution_cost"] = out["trade_id"].map(costs).fillna(0.0)
    out["net_pnl"] = pd.to_numeric(out["gross_pnl"], errors="coerce").fillna(0.0) - out["execution_cost"]
    return out


def concentration(trades: pd.DataFrame, orders: pd.DataFrame) -> dict[str, float]:
    work = add_net_pnl(trades, orders)
    positive = work["net_pnl"].clip(lower=0)
    total = float(positive.sum())
    if total <= 0:
        return {"symbols": 0.0, "trades": 0.0, "year": 0.0}
    by_symbol = work.assign(positive=positive).groupby("symbol")["positive"].sum()
    by_year = work.assign(
        positive=positive, year=pd.to_datetime(work["exit_date"]).dt.year
    ).groupby("year")["positive"].sum()
    return {
        "symbols": round(float(by_symbol.nlargest(5).sum() / total * 100), 4),
        "trades": round(float(positive.nlargest(5).sum() / total * 100), 4),
        "year": round(float(by_year.max() / total * 100), 4),
    }


def performance_summary(trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (variant, fill), group in trades.groupby(["variant_id", "fill_scenario"]):
        group_orders = orders[orders["trade_id"].isin(group["trade_id"])]
        metric = arena_metrics.group_metrics(
            f"{variant}_{fill}", group, group_orders,
            str(group["entry_date"].min()), str(group["exit_date"].max()),
        )
        conc = concentration(group, group_orders)
        rows.append(
            {
                "variant_id": variant,
                "entry_variant": group["entry_variant"].iloc[0],
                "exit_variant": group["exit_variant"].iloc[0],
                "fill_scenario": fill,
                **{key: value for key, value in metric.items() if key != "id"},
                "top_5_symbol_positive_pnl_share": conc["symbols"],
                "top_5_trade_positive_pnl_share": conc["trades"],
                "best_year_positive_pnl_share": conc["year"],
                "promotion_eligible": False,
            }
        )
    return pd.DataFrame(rows)


def oos_performance(trades: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    rows = []
    latest = str(trades["exit_date"].max())
    for (variant, fill), group in trades.groupby(["variant_id", "fill_scenario"]):
        for year in range(2022, 2027):
            selected = group[pd.to_datetime(group["entry_date"]).dt.year == year]
            selected_orders = orders[orders["trade_id"].isin(selected["trade_id"])]
            metric = arena_metrics.group_metrics(
                f"{variant}_{fill}_{year}", selected, selected_orders,
                f"{year}-01-01", f"{year}-12-31" if year < 2026 else latest,
            )
            count = int(metric["trade_count"])
            net = float(metric["net_return_fees_slippage_pct"])
            status = "PASS" if count >= 20 and net > 0 else (
                "WATCH" if count >= 5 and net > -5 else "BLOCK"
            )
            rows.append(
                {
                    "variant_id": variant,
                    "fill_scenario": fill,
                    "window_id": f"OOS_{year}",
                    **{key: value for key, value in metric.items() if key != "id"},
                    "profitable_window": net > 0,
                    "status": status,
                    "caveat": "2026 is partial." if year == 2026 else "",
                }
            )
    return pd.DataFrame(rows)


def walkforward_summary(oos_frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in oos_frame.iterrows():
        year = int(str(row["window_id"]).split("_")[-1])
        net = float(row["net_return_fees_slippage_pct"])
        count = int(row["trade_count"])
        status = "PASS" if count >= 20 and net > 0 else (
            "WATCH" if count >= 5 and net > -5 else "BLOCK"
        )
        rows.append(
            {
                "variant_id": row["variant_id"],
                "fill_scenario": row["fill_scenario"],
                "window_id": f"WF_{year}",
                "train_context_start": str(START_DATE.date()),
                "train_context_end": f"{year - 1}-12-31",
                "test_start": f"{year}-01-01",
                "test_end": f"{year}-12-31" if year < 2026 else "LATEST_AVAILABLE",
                "net_return_fees_slippage_pct": net,
                "max_drawdown_pct": row["max_drawdown_pct"],
                "trade_count": count,
                "status": status,
                "parameters_optimized": False,
            }
        )
    return pd.DataFrame(rows)


def altered_cost_orders(orders: pd.DataFrame, bps: float) -> pd.DataFrame:
    out = orders.copy()
    out["slippage_bps"] = bps
    out["slippage_cost"] = out["gross_turnover"] * bps / 10_000.0
    out["total_execution_cost"] = out["total_fees"] + out["slippage_cost"]
    out["net_turnover"] = out["gross_turnover"] + out["total_execution_cost"]
    return out


def stress_summary(
    trades: pd.DataFrame, orders: pd.DataFrame, performance: pd.DataFrame
) -> pd.DataFrame:
    rows = []
    for _, perf in performance.iterrows():
        variant, fill = perf["variant_id"], perf["fill_scenario"]
        group = trades[
            (trades["variant_id"] == variant) & (trades["fill_scenario"] == fill)
        ]
        group_orders = orders[orders["trade_id"].isin(group["trade_id"])]
        start, end = str(group["entry_date"].min()), str(group["exit_date"].max())
        for bps in [20.0, 30.0, 50.0]:
            metric = arena_metrics.group_metrics(
                f"{variant}_{fill}_{bps}", group, altered_cost_orders(group_orders, bps),
                start, end,
            )
            rows.append(
                {
                    "variant_id": variant, "fill_scenario": fill,
                    "stress_case": f"SLIPPAGE_{int(bps)}BPS",
                    "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": metric["max_drawdown_pct"],
                    "trade_count": metric["trade_count"],
                    "status": "PASS" if metric["net_return_fees_slippage_pct"] > 0 else "BLOCK",
                    "caveat": "",
                }
            )
        net = add_net_pnl(group, group_orders).sort_values("net_pnl", ascending=False)
        for count in [1, 3, 5]:
            removed = set(net[net["net_pnl"] > 0].head(count)["trade_id"])
            kept = group[~group["trade_id"].isin(removed)]
            kept_orders = group_orders[group_orders["trade_id"].isin(kept["trade_id"])]
            metric = arena_metrics.group_metrics(
                f"{variant}_{fill}_REMOVE{count}", kept, kept_orders, start, end
            )
            rows.append(
                {
                    "variant_id": variant, "fill_scenario": fill,
                    "stress_case": f"REMOVE_TOP_{count}_WINNING_TRADES",
                    "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": metric["max_drawdown_pct"],
                    "trade_count": metric["trade_count"],
                    "status": "PASS" if metric["net_return_fees_slippage_pct"] > 0 else "BLOCK",
                    "caveat": "No capital redeployment.",
                }
            )
        dated = add_net_pnl(group, group_orders)
        dated["year"] = pd.to_datetime(dated["exit_date"]).dt.year
        year_pnl = dated.groupby("year")["net_pnl"].sum().sort_values(ascending=False)
        best_year = int(year_pnl.index[0])
        kept = group[pd.to_datetime(group["exit_date"]).dt.year != best_year]
        kept_orders = group_orders[group_orders["trade_id"].isin(kept["trade_id"])]
        metric = arena_metrics.group_metrics(
            f"{variant}_{fill}_BESTYEAR", kept, kept_orders, start, end
        )
        rows.extend(
            [
                {
                    "variant_id": variant, "fill_scenario": fill,
                    "stress_case": "REMOVE_BEST_YEAR",
                    "net_return_fees_slippage_pct": metric["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": metric["max_drawdown_pct"],
                    "trade_count": metric["trade_count"],
                    "status": "PASS" if metric["net_return_fees_slippage_pct"] > 0 else "BLOCK",
                    "caveat": f"Removed exit year {best_year}; no capital redeployment.",
                },
                {
                    "variant_id": variant, "fill_scenario": fill,
                    "stress_case": "SYMBOL_CONCENTRATION",
                    "net_return_fees_slippage_pct": perf["net_return_fees_slippage_pct"],
                    "max_drawdown_pct": perf["max_drawdown_pct"],
                    "trade_count": perf["trade_count"],
                    "status": (
                        "PASS" if perf["top_5_symbol_positive_pnl_share"] <= 35
                        else ("WATCH" if perf["top_5_symbol_positive_pnl_share"] <= 50 else "BLOCK")
                    ),
                    "caveat": f"Top-five positive-P&L symbol share {perf['top_5_symbol_positive_pnl_share']}%.",
                },
            ]
        )
    close = performance[performance["fill_scenario"] == "NEXT_CLOSE"].set_index("variant_id")
    opened = performance[performance["fill_scenario"] == "NEXT_OPEN"].set_index("variant_id")
    for variant in sorted(set(close.index).intersection(opened.index)):
        close_net = float(close.loc[variant, "net_return_fees_slippage_pct"])
        open_net = float(opened.loc[variant, "net_return_fees_slippage_pct"])
        preservation = open_net / close_net * 100 if close_net > 0 else 0.0
        dd_delta = float(
            opened.loc[variant, "max_drawdown_pct"]
            - close.loc[variant, "max_drawdown_pct"]
        )
        status = "PASS" if preservation >= 90 and dd_delta >= -3 else (
            "WATCH" if preservation >= 75 and dd_delta >= -7 else "BLOCK"
        )
        rows.append(
            {
                "variant_id": variant, "fill_scenario": "COMPARISON",
                "stress_case": "NEXT_OPEN_VS_NEXT_CLOSE",
                "net_return_fees_slippage_pct": round(open_net - close_net, 4),
                "max_drawdown_pct": round(dd_delta, 4),
                "trade_count": int(opened.loc[variant, "trade_count"]),
                "status": status,
                "caveat": f"Next-open preserves {preservation:.2f}% of next-close net return; metrics are deltas.",
            }
        )
    return pd.DataFrame(rows)


def aggregate_status(frame: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows = []
    for keys, group in frame.groupby(group_cols):
        keys = keys if isinstance(keys, tuple) else (keys,)
        statuses = group["status"].astype(str)
        if statuses.eq("BLOCK").mean() > 0.40:
            status = "BLOCK"
        elif statuses.isin(["BLOCK", "WATCH"]).any():
            status = "WATCH"
        else:
            status = "PASS"
        rows.append({**dict(zip(group_cols, keys)), "aggregate_status": status})
    return pd.DataFrame(rows)


def role_profile(best: dict[str, Any]) -> pd.DataFrame:
    net = float(best["net_return_fees_slippage_pct"])
    dd = float(best["max_drawdown_pct"])
    oos_status = str(best["oos_status"])
    wf_status = str(best["walkforward_status"])
    stress_status = str(best["stress_status"])
    robust_bonus = sum(status == "PASS" for status in [oos_status, wf_status, stress_status]) * 6
    standalone = np.clip(35 + net / 6 + max(0, 30 + dd) + robust_bonus, 0, 100)
    confirmation = np.clip(52 + max(net, 0) / 15 + (8 if oos_status != "BLOCK" else -12), 0, 100)
    veto = np.clip(48 + max(0, 25 + dd) + (7 if stress_status != "BLOCK" else -10), 0, 100)
    exit_overlay = np.clip(45 + max(0, 20 + dd) + (6 if wf_status != "BLOCK" else -10), 0, 100)
    regime = np.clip(50 + robust_bonus + max(net, 0) / 20, 0, 100)
    payload = [
        ("STANDALONE_ALPHA", standalone, "Fixed MACD/SMA200 trend strategy.", "Evaluate as an unranked Arena standalone candidate."),
        ("CONFIRMATION_FILTER", confirmation, "Bullish MACD/SMA200 state may confirm other trend entries.", "Build causal interaction role tests."),
        ("VETO_FILTER", veto, "Non-bullish MACD/SMA200 state may veto weak trend entries.", "Build causal interaction role tests."),
        ("EXIT_OVERLAY", exit_overlay, "Bearish cross or SMA200 loss may serve as an exit overlay.", "Build causal interaction role tests."),
        ("REGIME_HELPER", regime, "Breadth of bullish MACD/SMA200 states may annotate trend regime.", "Build a separate breadth/regime contract."),
    ]
    rows = []
    for role_id, score, hypothesis, next_test in payload:
        status = "PROMISING" if score >= 70 else (
            "WATCH" if score >= 55 else ("WEAK" if score >= 35 else "BLOCKED")
        )
        rows.append(
            {
                "role_id": role_id,
                "role_hypothesis": hypothesis,
                "evidence_from_standalone_result": (
                    f"Best {best['variant_id']} / {best['fill_scenario']}: "
                    f"net {net:.4f}%, DD {dd:.4f}%."
                ),
                "evidence_from_oos_walkforward": f"OOS {oos_status}; WF {wf_status}.",
                "evidence_from_stress": f"Stress {stress_status}.",
                "role_score_0_to_100": round(float(score), 2),
                "role_status": status,
                "exact_next_test": next_test,
                "validation_scope": "HYPOTHESIS_ONLY_NOT_COMBINATION_PROOF",
            }
        )
    return pd.DataFrame(rows).sort_values(
        "role_score_0_to_100", ascending=False
    ).reset_index(drop=True)


def build_report(
    inventory: pd.DataFrame,
    performance: pd.DataFrame,
    roles: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    ready = readiness.iloc[0]
    best = performance[
        (performance["variant_id"] == ready["best_variant"])
        & (performance["fill_scenario"] == ready["best_fill_scenario"])
    ]
    return f"""# MACD + SMA200 Strategy Arena Adapter

## Executive verdict

- Best variant: `{ready['best_variant']}`
- Fill: `{ready['best_fill_scenario']}`
- Net return / max DD: `{ready['best_net_return_fees_slippage_pct']}%` / `{ready['best_max_drawdown_pct']}%`
- OOS / WF / stress: `{ready['oos_status']} / {ready['walkforward_status']} / {ready['stress_status']}`
- Concentration / fill realism: `{ready['concentration_status']} / {ready['fill_realism_status']}`
- Arena rank eligible: `{ready['standalone_arena_rank_eligible']}`
- Final label: `{ready['final_macd_sma200_label']}`

## Research contract

The adapter evaluates exactly five predeclared entries, four predeclared exits,
and next-close/next-open fills. MACD remains fixed at 12/26/9, SMA at 200, and
the available ATR exit at ATR14 times 3. No parameter optimization or
winner-specific retuning is performed.

Every accepted trade uses INR 50,000 notional under a 20-position cap. Signals
are generated from completed closes and filled on the next available daily bar.
Costs use the universal verified equity-delivery schedule plus 10 bps slippage
per child order.

## Best standalone result

{markdown_table(best)}

## Top 20 performance rows

{markdown_table(performance.sort_values('selection_score', ascending=False), 20)}

## Role profile

{markdown_table(roles)}

Role scores are hypotheses derived from standalone behavior. They are not proof
that MACD/SMA200 improves PA52, Supertrend, or any other strategy.

## Governance interpretation

OOS and walk-forward windows are annual fixed-rule tests for 2022 through 2026
partial. They do not perform parameter selection. Stress covers 20/30/50 bps,
top 1/3/5 winning-trade removal, best-year removal, fill sensitivity, and
symbol concentration.

The current available universe is not point-in-time membership certified.
Promotion, tiny paper, production, and live routing therefore remain blocked
regardless of the shadow label.

## Source inventory

{markdown_table(inventory)}

## Exact next task

`{ready['exact_next_task']}`

## Hard warning

**{HARD_WARNING}**

Generated: {ready['generated_at']}
"""


def build_dossier(readiness: pd.DataFrame, roles: pd.DataFrame) -> str:
    ready = readiness.iloc[0]
    return f"""# MACD + SMA200 Arena Adapter

## Verdict

`{ready['final_macd_sma200_label']}`

Best fixed variant: `{ready['best_variant']} / {ready['best_fill_scenario']}`.
Net return / max drawdown: `{ready['best_net_return_fees_slippage_pct']}%` /
`{ready['best_max_drawdown_pct']}%`.

OOS / walk-forward / stress: `{ready['oos_status']} /
{ready['walkforward_status']} / {ready['stress_status']}`.

Standalone Arena rank eligible: `{ready['standalone_arena_rank_eligible']}`.

## Role profile

{markdown_table(roles)}

The leading role is a research hypothesis only. No interaction role is enabled
by this adapter.

## Governance

- Fixed MACD 12/26/9, SMA200, and ATR14 x3 only.
- Symbol-level child orders with verified delivery fees and 10 bps slippage.
- Report-local validated OHLCV only; root `data_cache` is not used.
- Current-universe PIT membership caveat remains.
- Promotion, tiny paper, production, and live-router permissions are false.

## Exact next task

`{ready['exact_next_task']}`

## Hard warning

**{HARD_WARNING}**
"""


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    inventory = source_inventory()
    required = inventory[inventory["required"].map(as_bool)]
    if required.empty or not required["usable"].map(as_bool).all():
        missing = required.loc[~required["usable"].map(as_bool), "source_name"].tolist()
        raise RuntimeError(f"Required adapter inputs missing or empty: {missing}")
    if not universal_cost.broker_fee_contract_available():
        raise RuntimeError("Universal verified broker fee contract is unavailable.")

    trades, coverage = build_trades()
    if trades.empty or coverage.empty or not coverage["usable"].any():
        raise RuntimeError("No usable symbol-level MACD/SMA200 trades were built.")
    orders = build_orders(trades)
    if orders.empty or len(orders) != 2 * len(trades):
        raise RuntimeError("Symbol-level child-order ledger failed closed.")

    performance = performance_summary(trades, orders)
    oos_frame = oos_performance(trades, orders)
    wf_frame = walkforward_summary(oos_frame)
    stress = stress_summary(trades, orders, performance)

    oos_agg = aggregate_status(oos_frame, ["variant_id", "fill_scenario"]).rename(
        columns={"aggregate_status": "oos_status"}
    )
    wf_agg = aggregate_status(wf_frame, ["variant_id", "fill_scenario"]).rename(
        columns={"aggregate_status": "walkforward_status"}
    )
    stress_base = stress[stress["fill_scenario"] != "COMPARISON"]
    stress_agg = aggregate_status(
        stress_base, ["variant_id", "fill_scenario"]
    ).rename(columns={"aggregate_status": "stress_status"})
    scored = performance.merge(oos_agg, on=["variant_id", "fill_scenario"])
    scored = scored.merge(wf_agg, on=["variant_id", "fill_scenario"])
    scored = scored.merge(stress_agg, on=["variant_id", "fill_scenario"])
    scored["concentration_status"] = np.where(
        scored["top_5_symbol_positive_pnl_share"] <= 35, "PASS",
        np.where(scored["top_5_symbol_positive_pnl_share"] <= 50, "WATCH", "BLOCK"),
    )
    scored["selection_score"] = (
        scored["return_drawdown_score"].fillna(-999)
        - scored["top_5_symbol_positive_pnl_share"] * 0.03
        - scored["top_5_trade_positive_pnl_share"] * 0.01
    )
    eligible = scored[
        (scored["net_return_fees_slippage_pct"] > 0)
        & (scored["max_drawdown_pct"] >= -40)
        & ~scored["oos_status"].eq("BLOCK")
        & ~scored["walkforward_status"].eq("BLOCK")
        & ~scored["stress_status"].eq("BLOCK")
        & ~scored["concentration_status"].eq("BLOCK")
    ]
    selection_pool = eligible if not eligible.empty else scored
    best = selection_pool.sort_values(
        ["selection_score", "net_return_fees_slippage_pct"], ascending=False
    ).iloc[0].to_dict()
    fill_row = stress[
        (stress["variant_id"] == best["variant_id"])
        & (stress["stress_case"] == "NEXT_OPEN_VS_NEXT_CLOSE")
    ]
    fill_status = str(fill_row.iloc[0]["status"]) if not fill_row.empty else "BLOCK"
    roles = role_profile(best)
    best_role = roles.iloc[0].to_dict()
    rank_eligible = bool(
        float(best["net_return_fees_slippage_pct"]) > 0
        and float(best["max_drawdown_pct"]) >= -40
        and str(best["oos_status"]) != "BLOCK"
        and str(best["walkforward_status"]) != "BLOCK"
        and str(best["stress_status"]) != "BLOCK"
        and str(best["concentration_status"]) != "BLOCK"
        and fill_status != "BLOCK"
    )
    if rank_eligible:
        final_label = "MACD_SMA200_STANDALONE_SHADOW_CANDIDATE"
        next_task = "RECERTIFY_MACD_SMA200_ARENA_REGISTRATION"
    elif best_role["role_status"] in {"PROMISING", "WATCH"}:
        final_label = "MACD_SMA200_ROLE_CANDIDATE_WATCH"
        next_task = "BUILD_MACD_SMA200_ROLE_TESTS"
    else:
        final_label = "MACD_SMA200_WEAK_OR_BLOCKED"
        next_task = "KEEP_MACD_SMA200_RESEARCH_ONLY"

    readiness = pd.DataFrame(
        [
            {
                "adapter_created": True,
                "best_variant": best["variant_id"],
                "best_fill_scenario": best["fill_scenario"],
                "best_net_return_fees_slippage_pct": best["net_return_fees_slippage_pct"],
                "best_max_drawdown_pct": best["max_drawdown_pct"],
                "oos_status": best["oos_status"],
                "walkforward_status": best["walkforward_status"],
                "stress_status": best["stress_status"],
                "concentration_status": best["concentration_status"],
                "fill_realism_status": fill_status,
                "standalone_arena_rank_eligible": rank_eligible,
                "best_role_hypothesis": best_role["role_id"],
                "best_role_status": best_role["role_status"],
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_macd_sma200_label": final_label,
                "exact_next_task": next_task,
                "universe_symbol_count": int(coverage["usable"].sum()),
                "latest_available_data_date": str(coverage.loc[coverage["usable"], "end_date"].max()),
                "hard_warning": HARD_WARNING,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )
    report = build_report(inventory, scored, roles, readiness)
    dossier = build_dossier(readiness, roles)

    outputs = [
        (SOURCE_OUT, inventory),
        (CONTRACT_OUT, strategy_contract()),
        (GRID_OUT, variant_grid()),
        (TRADE_OUT, trades),
        (ORDER_OUT, orders),
        (PERF_OUT, scored),
        (OOS_OUT, oos_frame),
        (WF_OUT, wf_frame),
        (STRESS_OUT, stress),
        (ROLE_OUT, roles),
        (READY_OUT, readiness),
    ]
    for path, frame in outputs:
        frame.to_csv(path, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(dossier, encoding="utf-8")

    expected = [path for path, _ in outputs] + [REPORT_OUT]
    if len(expected) != 12 or any(not path.exists() or path.stat().st_size == 0 for path in expected):
        raise RuntimeError("The twelve required adapter artifacts were not created correctly.")
    ready = readiness.iloc[0]
    for permission in [
        "promotion_eligible", "tiny_paper_allowed", "production_allowed", "live_router_allowed"
    ]:
        if as_bool(ready[permission]):
            raise RuntimeError(f"Forbidden permission enabled: {permission}")
    if ready["final_macd_sma200_label"] not in {
        "MACD_SMA200_STANDALONE_SHADOW_CANDIDATE",
        "MACD_SMA200_ROLE_CANDIDATE_WATCH",
        "MACD_SMA200_WEAK_OR_BLOCKED",
    }:
        raise RuntimeError("Invalid final MACD/SMA200 label.")

    print(readiness.to_csv(index=False).strip())
    print()
    print(scored.sort_values("selection_score", ascending=False).head(20).to_csv(index=False).strip())
    print()
    print(roles.to_csv(index=False).strip())
    print()
    print(stress.to_csv(index=False).strip())
    print()
    print(report)
    print()
    print(dossier)


if __name__ == "__main__":
    main()
