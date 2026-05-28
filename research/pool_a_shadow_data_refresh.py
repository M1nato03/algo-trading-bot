"""Research-only Pool A shadow price refresh.

Writes refreshed shadow prices only under reports/pool_a_activation. It never
updates global caches, paper_trades.json, master_regime.json, execution code,
or approved_universe.json.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "pool_a_activation"

SHADOW_JSON = ROOT / "paper_shadow_pool_a_trades.json"
SHADOW_ORDERS_CSV = OUT_DIR / "pool_a_shadow_activation_orders.csv"
MASTER_REGIME_JSON = ROOT / "master_regime.json"
PAPER_TRADES_JSON = ROOT / "paper_trades.json"
HMM_POSTURE_CSV = ROOT / "reports" / "hmm_regime" / "hmm_3_train_expanding_daily_posture.csv"

PRICE_CACHE_CSV = OUT_DIR / "pool_a_shadow_price_cache.csv"
BENCHMARK_CACHE_CSV = OUT_DIR / "pool_a_shadow_benchmark_cache.csv"
AUDIT_CSV = OUT_DIR / "pool_a_shadow_data_refresh_audit.csv"
REPORT_MD = OUT_DIR / "pool_a_shadow_data_refresh_report.md"


try:
    import yfinance as yf  # type: ignore
except Exception:  # pragma: no cover - runtime dependency may be absent.
    yf = None


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def clean_symbol(symbol: str) -> str:
    return str(symbol).strip().upper().replace(".NS", "")


def to_yfinance_symbol(symbol: str) -> str:
    symbol = clean_symbol(symbol)
    if symbol in {"NIFTY", "NIFTY50", "^NSEI"}:
        return "^NSEI"
    return symbol if "." in symbol or symbol.startswith("^") else f"{symbol}.NS"


def flatten_yfinance_frame(raw: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if raw is None or raw.empty:
        return pd.DataFrame()
    df = raw.copy()
    if isinstance(df.columns, pd.MultiIndex):
        # yfinance may return either (Price, Ticker) or (Ticker, Price).
        if ticker in df.columns.get_level_values(0):
            df = df[ticker].copy()
        elif ticker in df.columns.get_level_values(1):
            df = df.xs(ticker, axis=1, level=1).copy()
        else:
            df.columns = [c[0] for c in df.columns]
    df = df.reset_index()
    date_col = "Date" if "Date" in df.columns else df.columns[0]
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df[date_col], errors="coerce").dt.date,
            "open": pd.to_numeric(df.get("Open"), errors="coerce"),
            "high": pd.to_numeric(df.get("High"), errors="coerce"),
            "low": pd.to_numeric(df.get("Low"), errors="coerce"),
            "close": pd.to_numeric(df.get("Close"), errors="coerce"),
            "volume": pd.to_numeric(df.get("Volume"), errors="coerce"),
        }
    )
    out = out.dropna(subset=["date", "close"]).sort_values("date")
    out = out.drop_duplicates("date", keep="last")
    return out.reset_index(drop=True)


def load_shadow_orders() -> pd.DataFrame:
    shadow = read_json(SHADOW_JSON)
    orders = shadow.get("orders") or []
    if orders:
        df = pd.DataFrame(orders)
    elif SHADOW_ORDERS_CSV.exists():
        df = pd.read_csv(SHADOW_ORDERS_CSV)
    else:
        return pd.DataFrame()
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    df["symbol"] = df["symbol"].astype(str).map(clean_symbol)
    return df.dropna(subset=["date", "symbol"]).reset_index(drop=True)


def latest_hmm_status() -> tuple[str, str, bool]:
    if not HMM_POSTURE_CSV.exists():
        return "UNKNOWN", "MISSING", True
    try:
        df = pd.read_csv(HMM_POSTURE_CSV)
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"]).sort_values("date")
        if df.empty:
            return "UNKNOWN", "EMPTY", True
        row = df.iloc[-1]
        latest_date = row["date"].date()
        posture = str(row.get("allocation_posture", row.get("applied_posture", "UNKNOWN")))
        stale = (date.today() - latest_date).days > 5
        return posture, latest_date.isoformat(), stale
    except Exception as exc:
        return "UNKNOWN", f"UNREADABLE_{type(exc).__name__}", True


def fetch_history(
    symbol: str,
    yf_symbol: str,
    requested_start_date: date,
    requested_end_date: date,
    shadow_entry_date: date,
    asset_type: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    requested_start = requested_start_date.isoformat()
    requested_end = requested_end_date.isoformat()
    yfinance_end_exclusive = (requested_end_date + timedelta(days=1)).isoformat()
    if yf is None:
        return pd.DataFrame(), {
            "symbol": symbol,
            "yf_symbol": yf_symbol,
            "asset_type": asset_type,
            "status": "YFINANCE_NOT_INSTALLED",
            "requested_start": requested_start,
            "requested_end": requested_end,
            "yfinance_end_exclusive": yfinance_end_exclusive,
            "rows": 0,
            "min_date": "",
            "max_date": "",
            "has_post_entry_data": False,
            "post_entry_rows": 0,
            "source": "none",
            "error": "yfinance is not installed in the active Python runtime",
        }

    try:
        raw = yf.download(
            yf_symbol,
            start=requested_start,
            end=yfinance_end_exclusive,
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=False,
        )
        df = flatten_yfinance_frame(raw, yf_symbol)
        if df.empty:
            status = "NO_ROWS_RETURNED"
            post_entry_rows = 0
        else:
            post_entry_rows = int((df["date"] > shadow_entry_date).sum())
            status = "REFRESHED" if post_entry_rows > 0 else "ENTRY_DAY_ONLY_NO_FORWARD_DATA"
        audit = {
            "symbol": symbol,
            "yf_symbol": yf_symbol,
            "asset_type": asset_type,
            "status": status,
            "requested_start": requested_start,
            "requested_end": requested_end,
            "yfinance_end_exclusive": yfinance_end_exclusive,
            "rows": len(df),
            "min_date": df["date"].min() if not df.empty else "",
            "max_date": df["date"].max() if not df.empty else "",
            "has_post_entry_data": post_entry_rows > 0,
            "post_entry_rows": post_entry_rows,
            "source": "yfinance_auto_adjust_true",
            "error": "",
        }
        if not df.empty:
            df.insert(0, "symbol", symbol)
            df.insert(1, "yf_symbol", yf_symbol)
            df.insert(2, "asset_type", asset_type)
            df["source"] = "yfinance_auto_adjust_true"
        return df, audit
    except Exception as exc:
        return pd.DataFrame(), {
            "symbol": symbol,
            "yf_symbol": yf_symbol,
            "asset_type": asset_type,
            "status": "FETCH_FAILED",
            "requested_start": requested_start,
            "requested_end": requested_end,
            "yfinance_end_exclusive": yfinance_end_exclusive,
            "rows": 0,
            "min_date": "",
            "max_date": "",
            "has_post_entry_data": False,
            "post_entry_rows": 0,
            "source": "yfinance_auto_adjust_true",
            "error": f"{type(exc).__name__}: {exc}",
        }



def build_report(audit: pd.DataFrame, orders: pd.DataFrame, price_rows: int, benchmark_rows: int) -> str:
    statuses = audit["status"].value_counts().to_dict() if not audit.empty else {}
    refreshed = int((audit["status"] == "REFRESHED").sum()) if not audit.empty else 0
    entry_only = int((audit["status"] == "ENTRY_DAY_ONLY_NO_FORWARD_DATA").sum()) if not audit.empty else 0
    failed = len(audit) - refreshed - entry_only
    hmm_posture, hmm_date, hmm_stale = latest_hmm_status()
    post_entry_instruments = int(pd.Series(audit.get("has_post_entry_data", [])).fillna(False).astype(bool).sum()) if not audit.empty else 0
    post_entry_rows = int(pd.to_numeric(audit.get("post_entry_rows", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()) if not audit.empty else 0

    if not audit.empty and "max_date" in audit:
        max_dates = pd.to_datetime(audit["max_date"], errors="coerce")
        latest_price_date = max_dates.max().date().isoformat() if max_dates.notna().any() else "UNKNOWN"
    else:
        latest_price_date = "UNKNOWN"

    lines = [
        "# Pool A Shadow Data Refresh Report",
        "",
        "## Executive verdict",
        (
            "The refresh layer ran in research-only mode and wrote only report-local cache files. "
            "No production paper or regime state was modified."
        ),
        "",
        "## Refresh status",
        f"- Shadow symbols requested: {len(orders)}",
        f"- Refreshed instruments: {refreshed}",
        f"- Entry-day-only instruments: {entry_only}",
        f"- Failed/unknown instruments: {failed}",
        f"- Price cache rows: {price_rows}",
        f"- Benchmark cache rows: {benchmark_rows}",
        f"- Latest refreshed price date: {latest_price_date}",
        f"- Instruments with post-entry data: {post_entry_instruments}",
        f"- Total post-entry rows: {post_entry_rows}",
        f"- Status counts: {statuses}",
        "",
        "## HMM freshness",
        f"- Latest persisted HMM posture: {hmm_posture}",
        f"- Latest HMM date: {hmm_date}",
        f"- HMM posture stale: {hmm_stale}",
        "- HMM posture refresh is a separate task; this script does not retrain or update HMM state.",
        "",
        "## Safety",
        "- Did not call broker/execution_router.",
        "- Did not write `paper_trades.json`.",
        "- Did not write `master_regime.json`.",
        "- Did not update global OHLCV caches.",
        "- Did not modify Pool A/Pool B execution code or `approved_universe.json`.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    orders = load_shadow_orders()
    if orders.empty:
        audit = pd.DataFrame(
            [
                {
                    "symbol": "UNKNOWN",
                    "yf_symbol": "",
                    "asset_type": "shadow_pool_a",
                    "status": "NO_SHADOW_ORDERS_FOUND",
                    "requested_start": "",
                    "requested_end": "",
                    "yfinance_end_exclusive": "",
                    "rows": 0,
                    "min_date": "",
                    "max_date": "",
                    "has_post_entry_data": False,
                    "post_entry_rows": 0,
                    "source": "",
                    "error": "",
                }
            ]
        )
        audit.to_csv(AUDIT_CSV, index=False)
        pd.DataFrame().to_csv(PRICE_CACHE_CSV, index=False)
        pd.DataFrame().to_csv(BENCHMARK_CACHE_CSV, index=False)
        REPORT_MD.write_text(build_report(audit, orders, 0, 0), encoding="utf-8")
        return

    entry_date = min(orders["date"])
    requested_start_date = (pd.Timestamp(entry_date) - pd.tseries.offsets.BDay(5)).date()
    requested_end_date = max(date.today(), entry_date)

    price_frames: list[pd.DataFrame] = []
    benchmark_frames: list[pd.DataFrame] = []
    audit_rows: list[dict[str, Any]] = []

    shadow_symbols = sorted(orders["symbol"].dropna().astype(str).map(clean_symbol).unique())
    for symbol in shadow_symbols:
        df, audit = fetch_history(
            symbol,
            to_yfinance_symbol(symbol),
            requested_start_date,
            requested_end_date,
            entry_date,
            "shadow_pool_a",
        )
        audit_rows.append(audit)
        if not df.empty:
            price_frames.append(df)

    benchmarks = {
        "NIFTY": "^NSEI",
        "GOLDBEES": "GOLDBEES.NS",
        "EBBETF0430": "EBBETF0430.NS",
    }
    for symbol, yf_symbol in benchmarks.items():
        df, audit = fetch_history(
            symbol,
            yf_symbol,
            requested_start_date,
            requested_end_date,
            entry_date,
            "benchmark",
        )
        audit_rows.append(audit)
        if not df.empty:
            benchmark_frames.append(df)

    price_cache = pd.concat(price_frames, ignore_index=True) if price_frames else pd.DataFrame(
        columns=["symbol", "yf_symbol", "asset_type", "date", "open", "high", "low", "close", "volume", "source"]
    )
    benchmark_cache = pd.concat(benchmark_frames, ignore_index=True) if benchmark_frames else pd.DataFrame(
        columns=["symbol", "yf_symbol", "asset_type", "date", "open", "high", "low", "close", "volume", "source"]
    )
    audit = pd.DataFrame(audit_rows)

    price_cache.to_csv(PRICE_CACHE_CSV, index=False)
    benchmark_cache.to_csv(BENCHMARK_CACHE_CSV, index=False)
    audit.to_csv(AUDIT_CSV, index=False)
    REPORT_MD.write_text(build_report(audit, orders, len(price_cache), len(benchmark_cache)), encoding="utf-8")

    print(f"Wrote Pool A shadow data refresh outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
