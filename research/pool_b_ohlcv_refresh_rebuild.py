"""
Pool B OHLCV refresh and production-chain rebuild pipeline.

Research/replay data refresh only. Refreshed OHLCV is written only under
reports/pool_b_certification/ and canonical/global OHLCV caches are preserved.
No broker/execution modules are imported and no runtime JSON state is mutated.
"""

from __future__ import annotations

import importlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "reports" / "pool_b_certification"
APPROVED_UNIVERSE = ROOT / "approved_universe.json"
PROD_REPLAY_DIR = ROOT / "reports" / "pool_b_production_replay"

INVENTORY_OUT = OUT_DIR / "pool_b_ohlcv_refresh_inventory.csv"
AUDIT_OUT = OUT_DIR / "pool_b_ohlcv_refresh_audit.csv"
PRICES_OUT = OUT_DIR / "pool_b_ohlcv_refreshed_prices.csv"
SUMMARY_OUT = OUT_DIR / "pool_b_ohlcv_refresh_rebuild_summary.csv"
REPORT_OUT = OUT_DIR / "pool_b_ohlcv_refresh_rebuild_report.md"

FETCH_START = pd.Timestamp("2026-04-01")
PREVIOUS_CANONICAL_DATE = pd.Timestamp("2026-05-15")


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def safe_load_json(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def base_symbol(value: Any) -> str:
    symbol = str(value).strip().upper()
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            return symbol[: -len(suffix)]
    return symbol


def normalize_symbol(value: Any) -> str:
    text = str(value).strip().upper()
    if not text:
        return ""
    if text.endswith(".BO"):
        return text
    if text.endswith(".NS"):
        return text
    return f"{text}.NS"


def yfinance_symbol(symbol: str) -> tuple[str, str]:
    if not symbol:
        return "", "SYMBOL_MAPPING_MISSING"
    if symbol.endswith(".BO"):
        return "", "SYMBOL_MAPPING_MISSING"
    if base_symbol(symbol).isdigit():
        return "", "SYMBOL_MAPPING_MISSING"
    if any(ch.isspace() for ch in symbol):
        return "", "SYMBOL_MAPPING_MISSING"
    if symbol.startswith("DUMMY"):
        return "", "SYMBOL_MAPPING_MISSING"
    return normalize_symbol(symbol), "MAPPED"


def collect_from_df(df: pd.DataFrame, source_name: str) -> list[dict[str, Any]]:
    if df.empty:
        return []
    ticker_col = None
    for candidate in ["ticker", "symbol", "Ticker", "Symbol"]:
        if candidate in df.columns:
            ticker_col = candidate
            break
    if not ticker_col:
        return []
    rows = []
    for value in df[ticker_col].dropna().unique():
        symbol = normalize_symbol(value)
        if symbol:
            rows.append({"symbol": symbol, "source": source_name})
    return rows


def collect_symbols() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    source_files = {
        "production_trades": PROD_REPLAY_DIR / "pool_b_production_trades.csv",
        "production_positions": PROD_REPLAY_DIR / "pool_b_production_positions.csv",
        "rebuilt_positions": OUT_DIR / "pool_b_production_chain_rebuilt_positions.csv",
        "rebuilt_trades": OUT_DIR / "pool_b_production_chain_rebuilt_trades.csv",
        "certification_trade_quality": OUT_DIR / "pool_b_certification_trade_quality.csv",
        "traded_survivorship_audit": OUT_DIR / "pool_b_traded_symbol_survivorship_audit.csv",
    }
    for source_name, path in source_files.items():
        rows.extend(collect_from_df(read_csv(path), source_name))

    approved = safe_load_json(APPROVED_UNIVERSE)
    if isinstance(approved, list):
        for value in approved:
            symbol = normalize_symbol(value)
            if symbol:
                rows.append({"symbol": symbol, "source": "approved_universe_read_only"})

    if not rows:
        return pd.DataFrame(columns=["symbol", "sources", "source_count", "yf_symbol", "mapping_status"])

    df = pd.DataFrame(rows).drop_duplicates()
    inventory_rows = []
    for symbol, group in df.groupby("symbol"):
        yf_symbol, mapping_status = yfinance_symbol(symbol)
        inventory_rows.append(
            {
                "symbol": symbol,
                "sources": "|".join(sorted(group["source"].astype(str).unique())),
                "source_count": int(group["source"].nunique()),
                "yf_symbol": yf_symbol,
                "mapping_status": mapping_status,
            }
        )
    return pd.DataFrame(inventory_rows).sort_values("symbol")


def flatten_yfinance_frame(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    if isinstance(df.columns, pd.MultiIndex):
        try:
            df.columns = df.columns.droplevel("Ticker")
        except Exception:
            df.columns = df.columns.droplevel(-1)
    out = df.reset_index()
    rename = {col: str(col).title() for col in out.columns}
    out = out.rename(columns=rename)
    if "Date" not in out.columns:
        for col in out.columns:
            if str(col).lower() in {"datetime", "index"}:
                out = out.rename(columns={col: "Date"})
                break
    return out


def fetch_prices(inventory: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    audit_rows: list[dict[str, Any]] = []
    price_rows: list[pd.DataFrame] = []

    try:
        import yfinance as yf
    except Exception as exc:
        for row in inventory.to_dict("records"):
            audit_rows.append(
                {
                    "symbol": row["symbol"],
                    "yf_symbol": row.get("yf_symbol", ""),
                    "fetch_status": "YFINANCE_ERROR",
                    "rows": 0,
                    "min_date": "",
                    "max_date": "",
                    "latest_extends_beyond_2026_05_15": False,
                    "post_previous_rows": 0,
                    "error": f"yfinance unavailable: {exc}",
                }
        )
        return empty_prices(), pd.DataFrame(audit_rows)

    cache_dir = OUT_DIR / ".yfinance_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        yf.set_tz_cache_location(str(cache_dir))
    except Exception:
        pass
    try:
        yf.cache.set_cache_location(str(cache_dir))
    except Exception:
        pass

    start = FETCH_START.date().isoformat()
    end = (pd.Timestamp.today().normalize() + pd.Timedelta(days=1)).date().isoformat()

    for row in inventory.to_dict("records"):
        symbol = str(row["symbol"])
        yf_symbol = str(row.get("yf_symbol", ""))
        if row.get("mapping_status") != "MAPPED" or not yf_symbol:
            audit_rows.append(
                {
                    "symbol": symbol,
                    "yf_symbol": yf_symbol,
                    "fetch_status": "SYMBOL_MAPPING_MISSING",
                    "rows": 0,
                    "min_date": "",
                    "max_date": "",
                    "latest_extends_beyond_2026_05_15": False,
                    "post_previous_rows": 0,
                    "error": "No safe NSE yfinance mapping.",
                }
            )
            continue
        try:
            fetched = yf.download(yf_symbol, start=start, end=end, auto_adjust=True, progress=False, threads=False)
        except Exception as exc:
            audit_rows.append(
                {
                    "symbol": symbol,
                    "yf_symbol": yf_symbol,
                    "fetch_status": "YFINANCE_ERROR",
                    "rows": 0,
                    "min_date": "",
                    "max_date": "",
                    "latest_extends_beyond_2026_05_15": False,
                    "post_previous_rows": 0,
                    "error": str(exc)[:240],
                }
            )
            continue
        fetched = flatten_yfinance_frame(fetched)
        needed = ["Date", "Open", "High", "Low", "Close", "Volume"]
        if fetched.empty or not set(needed).issubset(fetched.columns):
            audit_rows.append(
                {
                    "symbol": symbol,
                    "yf_symbol": yf_symbol,
                    "fetch_status": "NO_DATA",
                    "rows": 0,
                    "min_date": "",
                    "max_date": "",
                    "latest_extends_beyond_2026_05_15": False,
                    "post_previous_rows": 0,
                    "error": "No usable OHLCV rows returned.",
                }
            )
            continue
        prices = fetched[needed].copy()
        prices["Date"] = pd.to_datetime(prices["Date"], errors="coerce").dt.tz_localize(None)
        for col in ["Open", "High", "Low", "Close", "Volume"]:
            prices[col] = pd.to_numeric(prices[col], errors="coerce")
        prices = prices.dropna(subset=["Date", "Open", "High", "Low", "Close"])
        prices["Ticker"] = base_symbol(symbol)
        prices["source"] = "yfinance_auto_adjust_research_only"
        prices["yf_symbol"] = yf_symbol
        prices = prices[["Date", "Ticker", "Open", "High", "Low", "Close", "Volume", "source", "yf_symbol"]]
        if prices.empty:
            status = "NO_DATA"
            min_date = max_date = ""
            post_rows = 0
            extends = False
        else:
            min_date = prices["Date"].min().date().isoformat()
            max_date = prices["Date"].max().date().isoformat()
            post_rows = int((prices["Date"] > PREVIOUS_CANONICAL_DATE).sum())
            extends = bool(pd.Timestamp(max_date) > PREVIOUS_CANONICAL_DATE)
            status = "FETCH_OK"
            price_rows.append(prices)
        audit_rows.append(
            {
                "symbol": symbol,
                "yf_symbol": yf_symbol,
                "fetch_status": status,
                "rows": int(len(prices)),
                "min_date": min_date,
                "max_date": max_date,
                "latest_extends_beyond_2026_05_15": extends,
                "post_previous_rows": post_rows,
                "error": "",
            }
        )

    all_prices = pd.concat(price_rows, ignore_index=True) if price_rows else empty_prices()
    if not all_prices.empty:
        all_prices = all_prices.sort_values(["Ticker", "Date"]).drop_duplicates(["Ticker", "Date"], keep="last")
    return all_prices, pd.DataFrame(audit_rows)


def empty_prices() -> pd.DataFrame:
    return pd.DataFrame(columns=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume", "source", "yf_symbol"])


def run_rebuild_after_refresh() -> pd.DataFrame:
    rebuild = importlib.import_module("research.pool_b_production_chain_rebuild")
    rebuild.main()
    return read_csv(OUT_DIR / "pool_b_production_chain_rebuild_summary.csv")


def build_summary(
    inventory: pd.DataFrame,
    audit: pd.DataFrame,
    prices: pd.DataFrame,
    rebuild_summary: pd.DataFrame,
    preserved_previous_cache: bool,
) -> pd.DataFrame:
    fetched_ok = int((audit["fetch_status"] == "FETCH_OK").sum()) if not audit.empty else 0
    failed = int((audit["fetch_status"] != "FETCH_OK").sum()) if not audit.empty else 0
    effective_symbols = int(prices["Ticker"].nunique()) if not prices.empty and "Ticker" in prices.columns else 0
    latest_refresh = ""
    if not prices.empty:
        latest_refresh = pd.to_datetime(prices["Date"], errors="coerce").max().date().isoformat()
    extends_count = int(audit["latest_extends_beyond_2026_05_15"].fillna(False).sum()) if not audit.empty else 0
    rebuild_row = rebuild_summary.iloc[0].to_dict() if not rebuild_summary.empty else {}
    rebuilt_latest = str(rebuild_row.get("rebuilt_latest_equity_date", ""))
    extends_chain = bool(rebuilt_latest and pd.Timestamp(rebuilt_latest) > PREVIOUS_CANONICAL_DATE)
    freshness_cleared = "NO_CANONICAL_FILES_INTENTIONALLY_UNCHANGED"
    return pd.DataFrame(
        [
            {
                "subject": "POOL_B_OHLCV_REFRESH_REBUILD",
                "symbols_requested": int(len(inventory)),
                "symbols_fetched": fetched_ok,
                "symbols_with_effective_prices": effective_symbols,
                "symbols_failed": failed,
                "preserved_previous_successful_cache": preserved_previous_cache,
                "latest_refreshed_ohlcv_date": latest_refresh,
                "symbols_extending_beyond_2026_05_15": extends_count,
                "rebuilt_variant": rebuild_row.get("rebuild_variant", "A_BASELINE"),
                "rebuilt_latest_equity_date": rebuilt_latest,
                "rebuilt_chain_extends_beyond_2026_05_15": extends_chain,
                "rebuilt_total_return_pct": rebuild_row.get("rebuilt_total_return_pct", ""),
                "rebuilt_max_drawdown_pct": rebuild_row.get("rebuilt_max_drawdown_pct", ""),
                "rebuilt_trade_rows": rebuild_row.get("rebuilt_trade_rows", ""),
                "rebuilt_position_rows": rebuild_row.get("rebuilt_position_rows", ""),
                "open_mtm_positions": rebuild_row.get("open_mtm_positions", ""),
                "freshness_warning_cleared": freshness_cleared,
                "canonical_files_overwritten": "NO",
                "pool_b_health_should_remain": "WATCH",
                "no_production_mutation": True,
            }
        ]
    )


def build_report(summary: pd.DataFrame, audit: pd.DataFrame) -> str:
    s = summary.iloc[0].to_dict()
    status_counts = audit["fetch_status"].value_counts().to_dict() if not audit.empty and "fetch_status" in audit.columns else {}
    status_lines = "\n".join(f"- {key}: {value}" for key, value in status_counts.items()) or "- No fetch audit rows."
    failed = audit[audit["fetch_status"] != "FETCH_OK"].head(20) if not audit.empty and "fetch_status" in audit.columns else pd.DataFrame()
    failed_lines = "\n".join(
        f"- {row.symbol}: {row.fetch_status} ({row.error})" for row in failed.itertuples(index=False)
    ) or "- No failed symbols."
    return f"""# Pool B OHLCV Refresh and Rebuild

## Executive Verdict
The Pool B research-only OHLCV refresh requested {s['symbols_requested']} symbols and fetched {s['symbols_fetched']} successfully. Refreshed data was written only under `reports/pool_b_certification/`.

Latest refreshed OHLCV date: **{s['latest_refreshed_ohlcv_date'] or 'UNKNOWN'}**

Preserved previous successful cache: **{s.get('preserved_previous_successful_cache', False)}**

Rebuilt Pool B chain latest date: **{s['rebuilt_latest_equity_date'] or 'UNKNOWN'}**

Extends beyond 2026-05-15: **{s['rebuilt_chain_extends_beyond_2026_05_15']}**

## Fetch Status Counts
{status_lines}

## Rebuilt A_BASELINE Metrics
- Total return: {s['rebuilt_total_return_pct']}%
- Max drawdown: {s['rebuilt_max_drawdown_pct']}%
- Trade rows: {s['rebuilt_trade_rows']}
- Position rows: {s['rebuilt_position_rows']}
- Open MTM positions: {s['open_mtm_positions']}

## Failed or Skipped Symbols
{failed_lines}

## Freshness Impact
Freshness warning cleared: **{s['freshness_warning_cleared']}**.

The canonical Pool B production replay files were intentionally left unchanged. The Data Freshness Guard may therefore continue to warn until a separate review approves replacing canonical research replay outputs.

## Remaining Blockers
- Pool B remains WATCH.
- Canonical production trades/positions remain unchanged until approval.
- Universe source remains current-universe-derived.
- Survivorship and PIT universe remain unresolved.
- Corporate-action review remains open.
- Close-based replay assumptions remain.

## No-Production-Mutation Disclaimer
This script is research/replay data refresh only. It does not enable live trading, place orders, call broker/execution modules, mutate `paper_trades.json`, mutate `master_regime.json`, modify Pool A/Pool B live execution logic, or modify `approved_universe.json`.
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    inventory = collect_symbols()
    existing_prices = read_csv(PRICES_OUT)
    prices, audit = fetch_prices(inventory)
    preserved_previous_cache = False
    if prices.empty and not existing_prices.empty:
        prices = existing_prices
        preserved_previous_cache = True
    inventory.to_csv(INVENTORY_OUT, index=False)
    audit.to_csv(AUDIT_OUT, index=False)
    prices.to_csv(PRICES_OUT, index=False)
    rebuild_summary = run_rebuild_after_refresh()
    summary = build_summary(inventory, audit, prices, rebuild_summary, preserved_previous_cache)
    summary.to_csv(SUMMARY_OUT, index=False)
    REPORT_OUT.write_text(build_report(summary, audit), encoding="utf-8")
    print(f"Wrote Pool B OHLCV refresh/rebuild outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
