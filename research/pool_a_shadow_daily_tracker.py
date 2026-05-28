"""Research-only Pool A shadow daily tracker.

This script tracks the separate Pool A shadow ledger created by
``research/pool_a_shadow_activation_bridge.py``. It never writes to production
paper state, never changes regime state, and never imports execution modules.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "pool_a_activation"

SHADOW_JSON = ROOT / "paper_shadow_pool_a_trades.json"
SHADOW_ORDERS_CSV = OUT_DIR / "pool_a_shadow_activation_orders.csv"
MASTER_REGIME_JSON = ROOT / "master_regime.json"
PAPER_TRADES_JSON = ROOT / "paper_trades.json"
RECOVERY_STATUS_CSV = ROOT / "reports" / "regime_recovery" / "recovery_regime_current_status.csv"
HMM_POSTURE_CSV = ROOT / "reports" / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"

NIFTY_CACHE = ROOT / "reports" / "full_system_replay" / "nifty_benchmark_cache.csv"
GOLD_CACHE = ROOT / "reports" / "full_system_replay" / "gold_benchmark_cache.csv"
BHARAT_BOND_CACHE = ROOT / "reports" / "full_system_replay" / "bharat_bond_benchmark_cache.csv"
SHADOW_PRICE_CACHE = OUT_DIR / "pool_a_shadow_price_cache.csv"
SHADOW_BENCHMARK_CACHE = OUT_DIR / "pool_a_shadow_benchmark_cache.csv"


@dataclass
class PriceSeries:
    symbol: str
    data: pd.DataFrame
    source_file: str
    status: str


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def safe_float(value: Any) -> float | None:
    try:
        if pd.isna(value):
            return None
        return float(value)
    except Exception:
        return None


def pct(new_value: float | None, old_value: float | None) -> float | None:
    if new_value is None or old_value in (None, 0):
        return None
    return (new_value / old_value - 1.0) * 100.0


def fmt_pct(value: float | None) -> str:
    if value is None or pd.isna(value):
        return "UNKNOWN"
    return f"{value:.2f}%"


def normalize_price_frame(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "Date" in df.columns:
        date_col = "Date"
    elif "date" in df.columns:
        date_col = "date"
    else:
        df = df.reset_index()
        date_col = "Date" if "Date" in df.columns else df.columns[0]

    close_candidates = ["Adj Close", "adj_close", "Close", "close", "close_price"]
    high_candidates = ["High", "high"]
    low_candidates = ["Low", "low"]

    close_col = next((c for c in close_candidates if c in df.columns), None)
    if close_col is None:
        raise ValueError("No close column found")

    high_col = next((c for c in high_candidates if c in df.columns), close_col)
    low_col = next((c for c in low_candidates if c in df.columns), close_col)

    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df[date_col], errors="coerce").dt.date,
            "close": pd.to_numeric(df[close_col], errors="coerce"),
            "high": pd.to_numeric(df[high_col], errors="coerce"),
            "low": pd.to_numeric(df[low_col], errors="coerce"),
        }
    )
    out = out.dropna(subset=["date", "close"]).sort_values("date")
    out = out.drop_duplicates("date", keep="last").reset_index(drop=True)
    return out


def read_price_file(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return normalize_price_frame(pd.read_csv(path))
    if path.suffix.lower() == ".parquet":
        # The bundled runtime may not include pyarrow/fastparquet. Let the
        # caller report this as a data-quality limitation instead of hiding it.
        return normalize_price_frame(pd.read_parquet(path))
    raise ValueError(f"Unsupported price file: {path}")


def load_shadow_cache_symbol(path: Path, symbol: str) -> PriceSeries | None:
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path)
        if df.empty or "symbol" not in df.columns:
            return None
        frame = df[df["symbol"].astype(str).str.upper() == symbol.upper()].copy()
        if frame.empty:
            return None
        norm = normalize_price_frame(frame)
        if norm.empty:
            return None
        return PriceSeries(symbol, norm, str(path.relative_to(ROOT)), "LOADED_SHADOW_REFRESH_CACHE")
    except Exception as exc:
        return PriceSeries(symbol, pd.DataFrame(columns=["date", "close", "high", "low"]), str(path.relative_to(ROOT)), f"SHADOW_REFRESH_CACHE_UNREADABLE_{type(exc).__name__}")


def symbol_price_candidates(symbol: str) -> list[Path]:
    return [
        ROOT / "data_cache" / f"{symbol}.csv",
        ROOT / "extended_data_cache" / f"{symbol}.csv",
        ROOT / "extended_data_cache" / f"{symbol}.parquet",
        ROOT / "data_cache" / f"{symbol}.parquet",
    ]


def load_symbol_prices(symbol: str) -> PriceSeries:
    shadow_series = load_shadow_cache_symbol(SHADOW_PRICE_CACHE, symbol)
    if shadow_series is not None and not shadow_series.data.empty:
        return shadow_series

    errors: list[str] = []
    best_df = pd.DataFrame(columns=["date", "close", "high", "low"])
    best_source = ""
    for path in symbol_price_candidates(symbol):
        if not path.exists():
            continue
        try:
            df = read_price_file(path)
            if df.empty:
                errors.append(f"{path.name}:EMPTY")
                continue
            if best_df.empty or df["date"].max() > best_df["date"].max():
                best_df = df
                best_source = str(path.relative_to(ROOT))
        except Exception as exc:
            errors.append(f"{path.name}:{type(exc).__name__}")
            continue
    if not best_df.empty:
        status = "LOADED"
        if errors:
            status += "|OTHER_PRICE_FILES_UNREADABLE:" + "|".join(errors)
        return PriceSeries(symbol, best_df, best_source, status)
    status = "NO_LOCAL_PRICE_FILE" if not errors else "PRICE_FILE_UNREADABLE|" + "|".join(errors)
    return PriceSeries(symbol, pd.DataFrame(columns=["date", "close", "high", "low"]), "", status)


def load_benchmark(path: Path, name: str) -> PriceSeries:
    shadow_series = load_shadow_cache_symbol(SHADOW_BENCHMARK_CACHE, name)
    if shadow_series is not None and not shadow_series.data.empty:
        return shadow_series

    if not path.exists():
        return PriceSeries(name, pd.DataFrame(columns=["date", "close", "high", "low"]), "", "MISSING")
    try:
        df = read_price_file(path)
        return PriceSeries(name, df, str(path.relative_to(ROOT)), "LOADED" if not df.empty else "EMPTY")
    except Exception as exc:
        return PriceSeries(name, pd.DataFrame(columns=["date", "close", "high", "low"]), str(path.relative_to(ROOT)), f"UNREADABLE_{type(exc).__name__}")


def load_shadow_orders() -> tuple[pd.DataFrame, dict[str, Any]]:
    shadow = read_json(SHADOW_JSON)
    orders = shadow.get("orders") or []
    if orders:
        df = pd.DataFrame(orders)
    elif SHADOW_ORDERS_CSV.exists():
        df = pd.read_csv(SHADOW_ORDERS_CSV)
    else:
        df = pd.DataFrame()

    if not df.empty:
        df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
        df["scanner_rank"] = pd.to_numeric(df.get("scanner_rank"), errors="coerce")
        df["probability_score"] = pd.to_numeric(df.get("probability_score"), errors="coerce")
        df["entry_price"] = pd.to_numeric(df.get("entry_price"), errors="coerce")
        df["shadow_quantity"] = pd.to_numeric(df.get("shadow_quantity"), errors="coerce")
        df["shadow_notional"] = pd.to_numeric(df.get("shadow_notional"), errors="coerce")
        df = df.sort_values(["scanner_rank", "symbol"]).reset_index(drop=True)
    return df, shadow


def price_at_horizon(series: pd.DataFrame, entry_date: Any, horizon: int) -> tuple[Any, float | None, str]:
    if horizon <= 0:
        same_day = series[series["date"] == entry_date].reset_index(drop=True)
        if same_day.empty:
            return entry_date, None, "ENTRY_REFERENCE_NO_CACHE_CLOSE"
        row = same_day.iloc[-1]
        return row["date"], safe_float(row["close"]), "ENTRY_DAY_CLOSE"

    post = series[series["date"] > entry_date].reset_index(drop=True)
    idx = horizon - 1
    if len(post) <= idx:
        return None, None, "FORWARD_WINDOW_UNAVAILABLE"
    row = post.iloc[idx]
    return row["date"], safe_float(row["close"]), "AVAILABLE"


def candidate_performance(orders: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, PriceSeries]]:
    rows: list[dict[str, Any]] = []
    forward_rows: list[dict[str, Any]] = []
    price_map: dict[str, PriceSeries] = {}

    for _, order in orders.iterrows():
        symbol = str(order["symbol"])
        entry_date = order["date"]
        entry_price = safe_float(order["entry_price"])
        series = load_symbol_prices(symbol)
        price_map[symbol] = series

        entry_day = series.data[series.data["date"] == entry_date].copy() if not series.data.empty else pd.DataFrame()
        forward = series.data[series.data["date"] > entry_date].copy() if not series.data.empty else pd.DataFrame()
        latest_date = None
        latest_close = None
        latest_available_ohlcv_date = None
        latest_available_ohlcv_close = None
        mae = 0.0
        mfe = 0.0
        reason_codes = ["SHADOW_ONLY", series.status]
        evidence_status = "NO_FORWARD_EVIDENCE"
        data_quality = "NO_FORWARD_EVIDENCE"

        if not series.data.empty:
            latest_available = series.data.iloc[-1]
            latest_available_ohlcv_date = latest_available["date"]
            latest_available_ohlcv_close = safe_float(latest_available["close"])

        if not forward.empty:
            latest = forward.iloc[-1]
            latest_date = latest["date"]
            latest_close = safe_float(latest["close"])
            lows = pd.to_numeric(forward["low"], errors="coerce")
            highs = pd.to_numeric(forward["high"], errors="coerce")
            mae = pct(lows.min(), entry_price)
            mfe = pct(highs.max(), entry_price)
            evidence_status = "FORWARD_EVIDENCE_AVAILABLE"
            data_quality = "FORWARD_EVIDENCE_AVAILABLE"
        elif not entry_day.empty:
            latest = entry_day.iloc[-1]
            latest_date = latest["date"]
            latest_close = safe_float(latest["close"])
            evidence_status = "ENTRY_DAY_ONLY"
            data_quality = "ENTRY_DAY_ONLY_NO_FORWARD_DATA"
            reason_codes.append("ENTRY_DAY_ONLY_NO_FORWARD_DATA")
        else:
            latest_date = entry_date
            reason_codes.append("NO_FORWARD_EVIDENCE")

        horizon_returns: dict[int, float | None] = {0: 0.0, 1: None, 3: None, 5: None}
        horizon_statuses: dict[int, str] = {0: "ENTRY_REFERENCE", 1: "UNKNOWN", 3: "UNKNOWN", 5: "UNKNOWN"}
        for horizon in [0, 1, 3, 5]:
            if horizon == 0:
                if not entry_day.empty:
                    horizon_date, horizon_price, status = price_at_horizon(series.data, entry_date, horizon)
                else:
                    horizon_date, horizon_price, status = entry_date, entry_price, "ENTRY_REFERENCE_NO_CACHE_CLOSE"
            else:
                horizon_date, horizon_price, status = price_at_horizon(series.data, entry_date, horizon) if not series.data.empty else (None, None, "NO_LOCAL_PRICE")
            ret = pct(horizon_price, entry_price)
            horizon_returns[horizon] = ret
            horizon_statuses[horizon] = status
            forward_rows.append(
                {
                    "symbol": symbol,
                    "scanner_rank": order.get("scanner_rank"),
                    "entry_date": entry_date,
                    "entry_price": entry_price,
                    "horizon_days": horizon,
                    "horizon_date": horizon_date,
                    "horizon_price": horizon_price,
                    "return_pct": ret,
                    "status": status,
                    "source_file": series.source_file,
                }
            )

        current_return = pct(latest_close, entry_price)
        hit_miss = "UNKNOWN"
        latest_after_entry_available = (
            latest_available_ohlcv_date is not None and latest_available_ohlcv_date > entry_date
        )
        if current_return is not None and latest_date is not None and latest_date > entry_date:
            hit_miss = "HIT" if current_return > 0 else "MISS"

        rows.append(
            {
                "symbol": symbol,
                "scanner_rank": order.get("scanner_rank"),
                "probability_score": order.get("probability_score"),
                "entry_date": entry_date,
                "entry_price": entry_price,
                "latest_price_date": latest_date,
                "latest_close": latest_close,
                "latest_available_ohlcv_date": latest_available_ohlcv_date,
                "latest_available_ohlcv_close": latest_available_ohlcv_close,
                "latest_after_entry_available": latest_after_entry_available,
                "evidence_status": evidence_status,
                "day_0_return_pct": horizon_returns[0],
                "day_0_return_source": horizon_statuses[0],
                "day_1_return_pct": horizon_returns[1],
                "day_1_status": horizon_statuses[1],
                "day_3_return_pct": horizon_returns[3],
                "day_3_status": horizon_statuses[3],
                "day_5_return_pct": horizon_returns[5],
                "day_5_status": horizon_statuses[5],
                "max_adverse_excursion_pct": mae,
                "max_favorable_excursion_pct": mfe,
                "current_return_pct": current_return,
                "hit_miss": hit_miss,
                "source_file": series.source_file,
                "data_quality": data_quality,
                "reason_codes": "|".join(reason_codes),
            }
        )

    return pd.DataFrame(rows), pd.DataFrame(forward_rows), price_map


def build_daily_shadow_mtm(orders: pd.DataFrame, price_map: dict[str, PriceSeries], equity_reference: float) -> pd.DataFrame:
    if orders.empty:
        return pd.DataFrame()

    entry_date = min(orders["date"])
    all_dates = {entry_date}
    for _, order in orders.iterrows():
        symbol = str(order["symbol"])
        series = price_map.get(symbol)
        if series is not None and not series.data.empty:
            all_dates.update(series.data.loc[series.data["date"] >= entry_date, "date"].tolist())

    dates = sorted(all_dates)
    total_notional = float(pd.to_numeric(orders["shadow_notional"], errors="coerce").sum())
    rows: list[dict[str, Any]] = []

    for date_value in dates:
        equal_returns: list[float] = []
        weighted_return = 0.0
        available_symbols: list[str] = []
        missing_symbols: list[str] = []

        for _, order in orders.iterrows():
            symbol = str(order["symbol"])
            entry_price = safe_float(order["entry_price"])
            notional = safe_float(order["shadow_notional"]) or 0.0
            series = price_map.get(symbol)
            close = None
            if date_value == order["date"]:
                close = entry_price
            elif series is not None and not series.data.empty:
                px = series.data[series.data["date"] == date_value]
                if not px.empty:
                    close = safe_float(px.iloc[-1]["close"])

            ret = pct(close, entry_price)
            if ret is None:
                missing_symbols.append(symbol)
                continue
            available_symbols.append(symbol)
            equal_returns.append(ret / 100.0)
            if total_notional:
                weighted_return += (notional / total_notional) * (ret / 100.0)

        equal_return = sum(equal_returns) / len(equal_returns) if equal_returns else None
        target_return = weighted_return if available_symbols else None
        data_quality = "ENTRY_REFERENCE_ONLY" if date_value == entry_date and len(dates) == 1 else "LOCAL_CACHE_MTM"
        if missing_symbols:
            data_quality += "|PARTIAL_SYMBOL_COVERAGE"

        rows.append(
            {
                "date": date_value,
                "shadow_equity_equal_weight": equity_reference * (1.0 + equal_return) if equal_return is not None else None,
                "shadow_equity_target_weight": equity_reference * (1.0 + target_return) if target_return is not None else None,
                "equal_weight_return_pct": equal_return * 100.0 if equal_return is not None else None,
                "target_notional_weight_return_pct": target_return * 100.0 if target_return is not None else None,
                "available_symbols": ", ".join(available_symbols),
                "missing_symbols": ", ".join(missing_symbols),
                "data_quality": data_quality,
            }
        )
    return pd.DataFrame(rows)


def benchmark_return(series: PriceSeries, start_date: Any, date_value: Any) -> tuple[float | None, str]:
    if series.data.empty:
        return None, series.status
    post_start = series.data[series.data["date"] >= start_date]
    post_date = series.data[series.data["date"] <= date_value]
    if post_start.empty or post_date.empty:
        return None, "NO_BENCHMARK_PRICE_ON_OR_AFTER_SHADOW_ENTRY"
    start_price = safe_float(post_start.iloc[0]["close"])
    end_price = safe_float(post_date.iloc[-1]["close"])
    if post_start.iloc[0]["date"] > date_value:
        return None, "BENCHMARK_CACHE_STALE_BEFORE_SHADOW_ENTRY"
    return pct(end_price, start_price), "AVAILABLE"


def build_vs_defensive_daily(daily_mtm: pd.DataFrame) -> pd.DataFrame:
    if daily_mtm.empty:
        return pd.DataFrame()

    start_date = daily_mtm["date"].min()
    nifty = load_benchmark(NIFTY_CACHE, "NIFTY")
    gold = load_benchmark(GOLD_CACHE, "GOLDBEES")
    bond = load_benchmark(BHARAT_BOND_CACHE, "EBBETF0430")

    rows: list[dict[str, Any]] = []
    for _, row in daily_mtm.iterrows():
        date_value = row["date"]
        nifty_ret, nifty_status = benchmark_return(nifty, start_date, date_value)
        gold_ret, gold_status = benchmark_return(gold, start_date, date_value)
        bond_ret, bond_status = benchmark_return(bond, start_date, date_value)
        defensive_ret = None
        defensive_status = "AVAILABLE"
        if gold_ret is None or bond_ret is None:
            defensive_status = f"GOLD:{gold_status}|BHARAT_BOND:{bond_status}"
        else:
            defensive_ret = 0.70 * gold_ret + 0.30 * bond_ret

        shadow_ret = safe_float(row.get("target_notional_weight_return_pct"))
        rows.append(
            {
                "date": date_value,
                "shadow_equal_weight_return_pct": row.get("equal_weight_return_pct"),
                "shadow_target_weight_return_pct": shadow_ret,
                "defensive_sleeve_return_pct": defensive_ret,
                "nifty_return_pct": nifty_ret,
                "shadow_vs_defensive_pct": shadow_ret - defensive_ret if shadow_ret is not None and defensive_ret is not None else None,
                "shadow_vs_nifty_pct": shadow_ret - nifty_ret if shadow_ret is not None and nifty_ret is not None else None,
                "defensive_data_quality": defensive_status,
                "nifty_data_quality": nifty_status,
            }
        )
    return pd.DataFrame(rows)


def latest_hmm_posture() -> dict[str, Any]:
    if HMM_POSTURE_CSV.exists():
        try:
            df = pd.read_csv(HMM_POSTURE_CSV)
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df = df.dropna(subset=["date"]).sort_values("date")
            if not df.empty:
                row = df.iloc[-1]
                return {
                    "hmm_latest_date": row["date"].date(),
                    "hmm_latest_posture": row.get("allocation_posture", row.get("applied_posture", "UNKNOWN")),
                    "hmm_latest_semantic_state": row.get("semantic_state", "UNKNOWN"),
                    "hmm_recovery_confirmation_score": row.get("recovery_confirmation_score", "UNKNOWN"),
                    "hmm_source_file": str(HMM_POSTURE_CSV.relative_to(ROOT)),
                }
        except Exception as exc:
            return {"hmm_latest_posture": "UNKNOWN", "hmm_error": type(exc).__name__}
    return {"hmm_latest_posture": "UNKNOWN", "hmm_source_file": "MISSING"}


def build_regime_hmm_audit(candidate_df: pd.DataFrame, vs_df: pd.DataFrame) -> pd.DataFrame:
    regime = read_json(MASTER_REGIME_JSON)
    hmm = latest_hmm_posture()
    recovery_status = {}
    if RECOVERY_STATUS_CSV.exists():
        try:
            recovery_status = pd.read_csv(RECOVERY_STATUS_CSV).iloc[0].to_dict()
        except Exception:
            recovery_status = {}

    latest_shadow_return = None
    if not vs_df.empty:
        latest_shadow_return = safe_float(vs_df.iloc[-1].get("shadow_target_weight_return_pct"))

    top5 = candidate_df.sort_values("scanner_rank").head(5) if not candidate_df.empty else pd.DataFrame()
    top5_known = top5[top5["hit_miss"].isin(["HIT", "MISS"])] if not top5.empty else pd.DataFrame()
    top5_hit_rate = None
    if not top5_known.empty:
        top5_hit_rate = (top5_known["hit_miss"].eq("HIT").mean()) * 100.0

    hmm_posture = str(hmm.get("hmm_latest_posture", "UNKNOWN"))
    forward_available = bool(candidate_df.get("latest_after_entry_available", pd.Series(dtype=bool)).fillna(False).astype(bool).any()) if not candidate_df.empty else False
    supports_recovery_watch = (
        regime.get("regime") == "BEAR"
        and hmm_posture != "RISK_OFF"
        and forward_available
        and top5_hit_rate is not None
        and top5_hit_rate >= 60.0
    )

    reason_codes = []
    if regime.get("regime") == "BEAR":
        reason_codes.append("RUNTIME_REGIME_BEAR")
    if hmm_posture == "RISK_OFF":
        reason_codes.append("HMM_RISK_OFF")
    if not forward_available:
        reason_codes.append("NO_MULTI_DAY_FORWARD_EVIDENCE")
    if recovery_status:
        reason_codes.append(f"RECOVERY_POLICY_STATE_{recovery_status.get('recommended_current_state', 'UNKNOWN')}")

    return pd.DataFrame(
        [
            {
                "audit_date": datetime.now().date(),
                "runtime_regime": regime.get("regime", "UNKNOWN"),
                "runtime_is_bull": regime.get("is_bull", "UNKNOWN"),
                "nifty": regime.get("nifty", "UNKNOWN"),
                "sma200": regime.get("sma200", "UNKNOWN"),
                "gap_pct": regime.get("gap_pct", "UNKNOWN"),
                **hmm,
                "shadow_candidates": len(candidate_df),
                "shadow_latest_target_return_pct": latest_shadow_return,
                "top5_hit_rate_pct": top5_hit_rate,
                "forward_evidence_available": forward_available,
                "supports_recovery_probation_watch": supports_recovery_watch,
                "recovery_probation_status": "BLOCKED" if not supports_recovery_watch else "WATCH_CANDIDATE",
                "reason_codes": "|".join(reason_codes),
            }
        ]
    )


def read_actual_paper_summary() -> str:
    paper = read_json(PAPER_TRADES_JSON)
    positions = paper.get("positions", {})
    if not positions:
        return "NO_ACTUAL_PAPER_POSITIONS"
    parts = []
    for symbol, pos in positions.items():
        parts.append(f"{symbol} {pos.get('shares', 'UNKNOWN')} shares ({pos.get('strategy', 'UNKNOWN')})")
    return "; ".join(parts)


def build_report(
    orders: pd.DataFrame,
    candidate_df: pd.DataFrame,
    daily_mtm: pd.DataFrame,
    vs_df: pd.DataFrame,
    regime_df: pd.DataFrame,
    shadow: dict[str, Any],
) -> str:
    latest_shadow = safe_float(daily_mtm.iloc[-1].get("target_notional_weight_return_pct")) if not daily_mtm.empty else None
    latest_defensive = safe_float(vs_df.iloc[-1].get("defensive_sleeve_return_pct")) if not vs_df.empty else None
    latest_nifty = safe_float(vs_df.iloc[-1].get("nifty_return_pct")) if not vs_df.empty else None

    top5 = candidate_df.sort_values("scanner_rank").head(5) if not candidate_df.empty else pd.DataFrame()
    top5_positive = "UNKNOWN"
    if not top5.empty and top5["hit_miss"].isin(["HIT", "MISS"]).any():
        top5_positive = f"{int(top5['hit_miss'].eq('HIT').sum())}/{len(top5)}"

    if not candidate_df.empty:
        forward_mask = candidate_df.get("latest_after_entry_available", pd.Series(False, index=candidate_df.index)).fillna(False).astype(bool)
        unavailable_forward = int((~forward_mask).sum())
    else:
        unavailable_forward = 0
    entry_day_only = int(candidate_df.get("evidence_status", pd.Series(dtype=str)).eq("ENTRY_DAY_ONLY").sum()) if not candidate_df.empty else 0
    forward_evidence = int(candidate_df.get("evidence_status", pd.Series(dtype=str)).eq("FORWARD_EVIDENCE_AVAILABLE").sum()) if not candidate_df.empty else 0
    no_forward_evidence = int(candidate_df.get("evidence_status", pd.Series(dtype=str)).eq("NO_FORWARD_EVIDENCE").sum()) if not candidate_df.empty else 0
    actual_paper = read_actual_paper_summary()
    regime_row = regime_df.iloc[0].to_dict() if not regime_df.empty else {}

    scanner_list = ", ".join(orders["symbol"].astype(str).tolist()) if not orders.empty else "NONE"
    data_note = (
        "Local OHLCV/benchmark caches do not yet contain post-entry prices after the shadow entry date."
        if unavailable_forward == len(candidate_df)
        else "Some local forward prices were available; see CSV outputs for exact coverage."
    )
    executive_status = (
        "Pool A shadow tracking is active and forward evidence is available for at least one candidate. "
        "No production paper state or regime state was changed."
        if forward_evidence
        else "Pool A shadow tracking is active, but the current run has no post-entry forward evidence. "
        "No production paper state or regime state was changed."
    )
    if latest_shadow is not None and latest_defensive is not None:
        outperformance_text = (
            f"Shadow target-weight basket {'outperformed' if latest_shadow > latest_defensive else 'did not outperform'} "
            f"the defensive sleeve by {latest_shadow - latest_defensive:.2f} percentage points over the available shadow window."
        )
    elif latest_shadow is not None and latest_nifty is not None:
        outperformance_text = (
            f"Shadow target-weight basket {'outperformed' if latest_shadow > latest_nifty else 'did not outperform'} "
            f"NIFTY by {latest_shadow - latest_nifty:.2f} percentage points over the available shadow window. Defensive comparison is unavailable."
        )
    else:
        outperformance_text = (
            "UNKNOWN so far. The shadow basket has no reliable benchmark/defensive comparison over post-entry dates."
        )

    top5_text = (
        f"Top 5 positive count is {top5_positive} based on post-entry latest close evidence."
        if top5_positive != "UNKNOWN"
        else "UNKNOWN. Top 5 names do not yet have post-entry forward evidence in this run."
    )

    hmm_too_conservative_text = (
        "Not proven. HMM remains RISK_OFF and the shadow evidence is still insufficient to call that posture too conservative."
        if not forward_evidence
        else "Requires review. Forward shadow evidence exists, but HMM remains RISK_OFF; compare hit rate and shadow excess return before changing posture."
    )

    recovery_blocked_text = (
        "YES. Runtime is still BEAR, latest persisted HMM posture is RISK_OFF, and multi-day shadow evidence is unavailable."
        if not forward_evidence
        else "LIKELY YES unless the recovery policy is explicitly re-run. This tracker does not change runtime regime or unlock tiny paper."
    )
    comparison_interpretation = (
        "Defensive and NIFTY comparisons are available for the current post-entry cache window."
        if latest_defensive is not None and latest_nifty is not None
        else "Defensive/NIFTY comparison is incomplete until local benchmark caches include matching post-entry prices."
    )

    lines = [
        "# Pool A Shadow Daily Tracker Report",
        "",
        "## Executive verdict",
        executive_status,
        "",
        "## Shadow basket status",
        f"- Shadow candidates/orders: {len(orders)}",
        f"- Candidates: {scanner_list}",
        f"- Shadow basket target-weight return: {fmt_pct(latest_shadow)}",
        f"- Top 5 positive count: {top5_positive}",
        f"- ENTRY_DAY_ONLY candidates: {entry_day_only}",
        f"- FORWARD_EVIDENCE_AVAILABLE candidates: {forward_evidence}",
        f"- NO_FORWARD_EVIDENCE candidates: {no_forward_evidence}",
        f"- Forward evidence unavailable for: {unavailable_forward}/{len(candidate_df)} candidates",
        f"- Data note: {data_note}",
        "",
        "## Comparison versus defensive and NIFTY",
        f"- Defensive sleeve return over shadow window: {fmt_pct(latest_defensive)}",
        f"- NIFTY return over shadow window: {fmt_pct(latest_nifty)}",
        f"- Interpretation: {comparison_interpretation}",
        "",
        "## Actual paper portfolio",
        f"- Actual paper holdings: {actual_paper}",
        "- Actual paper portfolio unchanged: YES. This script is read/report only.",
        "",
        "## Regime and HMM audit",
        f"- Runtime regime: {regime_row.get('runtime_regime', 'UNKNOWN')}",
        f"- Runtime is_bull: {regime_row.get('runtime_is_bull', 'UNKNOWN')}",
        f"- Latest HMM posture: {regime_row.get('hmm_latest_posture', 'UNKNOWN')} ({regime_row.get('hmm_latest_date', 'UNKNOWN')})",
        f"- Recovery probation status: {regime_row.get('recovery_probation_status', 'UNKNOWN')}",
        f"- Reason codes: {regime_row.get('reason_codes', 'UNKNOWN')}",
        "",
        "## Did shadow Pool A outperform?",
        outperformance_text,
        "",
        "## Did top 5 scanner candidates remain positive?",
        top5_text,
        "",
        "## Is HMM RISK_OFF too conservative?",
        hmm_too_conservative_text,
        "",
        "## Is RECOVERY_PROBATION still blocked?",
        recovery_blocked_text,
        "",
        "## Evidence needed before tiny paper later",
        "- Fresh local OHLCV through at least day 5 after shadow entry.",
        "- Top 5 and top 10 shadow hit rate and average return versus NIFTY/defensive sleeve.",
        "- HMM posture improving away from RISK_OFF or explicit recovery confirmation evidence.",
        "- Data freshness and corporate-action/data-guard checks passing for selected candidates.",
        "- Explicit approval before any paper executor mutation.",
        "",
        "## Outputs",
        "- `pool_a_shadow_daily_mtm.csv`",
        "- `pool_a_shadow_forward_returns.csv`",
        "- `pool_a_shadow_vs_defensive_daily.csv`",
        "- `pool_a_shadow_candidate_performance.csv`",
        "- `pool_a_shadow_regime_hmm_audit.csv`",
        "",
        "## Research-only disclaimer",
        "No live trading, broker calls, execution-router calls, paper-trade mutation, regime mutation, or approved-universe changes were performed.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    orders, shadow = load_shadow_orders()

    if orders.empty:
        empty = pd.DataFrame(
            [
                {
                    "status": "NO_SHADOW_ORDERS_FOUND",
                    "source_file": str(SHADOW_JSON.relative_to(ROOT)),
                }
            ]
        )
        empty.to_csv(OUT_DIR / "pool_a_shadow_candidate_performance.csv", index=False)
        empty.to_csv(OUT_DIR / "pool_a_shadow_daily_mtm.csv", index=False)
        empty.to_csv(OUT_DIR / "pool_a_shadow_forward_returns.csv", index=False)
        empty.to_csv(OUT_DIR / "pool_a_shadow_vs_defensive_daily.csv", index=False)
        empty.to_csv(OUT_DIR / "pool_a_shadow_regime_hmm_audit.csv", index=False)
        (OUT_DIR / "pool_a_shadow_daily_tracker_report.md").write_text(
            "# Pool A Shadow Daily Tracker Report\n\nNo shadow orders were found. No production state was modified.\n",
            encoding="utf-8",
        )
        return

    equity_reference = safe_float(shadow.get("portfolio_equity_reference")) or float(pd.to_numeric(orders["shadow_notional"], errors="coerce").sum())

    candidate_df, forward_df, price_map = candidate_performance(orders)
    daily_mtm = build_daily_shadow_mtm(orders, price_map, equity_reference)
    vs_df = build_vs_defensive_daily(daily_mtm)
    regime_df = build_regime_hmm_audit(candidate_df, vs_df)

    candidate_df.to_csv(OUT_DIR / "pool_a_shadow_candidate_performance.csv", index=False)
    forward_df.to_csv(OUT_DIR / "pool_a_shadow_forward_returns.csv", index=False)
    daily_mtm.to_csv(OUT_DIR / "pool_a_shadow_daily_mtm.csv", index=False)
    vs_df.to_csv(OUT_DIR / "pool_a_shadow_vs_defensive_daily.csv", index=False)
    regime_df.to_csv(OUT_DIR / "pool_a_shadow_regime_hmm_audit.csv", index=False)

    report = build_report(orders, candidate_df, daily_mtm, vs_df, regime_df, shadow)
    (OUT_DIR / "pool_a_shadow_daily_tracker_report.md").write_text(report, encoding="utf-8")

    print(f"Wrote Pool A shadow tracker outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
