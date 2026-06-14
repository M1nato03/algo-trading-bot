"""Research-only market-data snapshot refresh for V0.8 recertification.

This wrapper writes refreshed OHLCV snapshots only under
reports/research_snapshots/v0_8_market_data_refresh/. It does not overwrite
root data_cache, archive files, runtime JSON state, dashboard runtime state,
or live strategy/execution logic.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "research_snapshots" / "v0_8_market_data_refresh"
SNAPSHOT_CACHE = OUT_DIR / "data_cache"
GOVERNANCE_DIR = REPORTS / "governance"
DOC_PATH = ROOT / "docs" / "ops" / "V0_8_RESEARCH_MARKET_DATA_SNAPSHOT_REFRESH.md"

REQUIRED_INPUTS = GOVERNANCE_DIR / "v0_8_external_refresh_required_inputs.csv"
COMMAND_PLAN = GOVERNANCE_DIR / "v0_8_external_refresh_command_plan.csv"
MUTATION_RISK = GOVERNANCE_DIR / "v0_8_external_refresh_mutation_risk.csv"
STALE_AFTER = GOVERNANCE_DIR / "v0_8_stale_input_inventory_after.csv"

SOURCE_INVENTORY_OUT = OUT_DIR / "snapshot_refresh_source_inventory.csv"
DOWNLOAD_PLAN_OUT = OUT_DIR / "snapshot_refresh_download_plan.csv"
ACTIONS_OUT = OUT_DIR / "snapshot_refresh_actions.csv"
MANIFEST_OUT = OUT_DIR / "snapshot_refresh_file_manifest.csv"
VALIDATION_OUT = OUT_DIR / "snapshot_refresh_validation_summary.csv"
REPORT_OUT = OUT_DIR / "snapshot_refresh_report.md"
READINESS_OUT = GOVERNANCE_DIR / "v0_8_research_snapshot_refresh_readiness.csv"

OLD_POOL_A_TRADES = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_trades.csv"
NIFTY_CACHE = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"
GOLD_CACHE = REPORTS / "full_system_replay" / "gold_benchmark_cache.csv"
BHARAT_BOND_CACHE = REPORTS / "full_system_replay" / "bharat_bond_benchmark_cache.csv"

EXPECTED_LATEST_FALLBACK = "2026-06-03"

SCRIPT_CANDIDATES = [
    "download_nifty500_cache.py",
    "daily_updater.py",
    "scripts/refresh_runtime_prices.py",
    "research/data_freshness_guard.py",
    "research/research_data_freshness_rollout.py",
    "research/full_system_historical_replay_v0.py",
    "research/hmm_train_expanding_persistence.py",
    "research/hmm_current_posture_refresh.py",
    "research/hmm_regime_detector_validation.py",
    "research/v0_8_external_data_refresh_runbook.py",
]


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except Exception:
        return str(path).replace("\\", "/")


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def text(value: Any, default: str = "") -> str:
    if value is None or pd.isna(value):
        return default
    return str(value).strip()


def date_text(value: Any) -> str:
    try:
        ts = pd.Timestamp(value).tz_localize(None)
    except Exception:
        return ""
    if pd.isna(ts):
        return ""
    return ts.date().isoformat()


def classify_script(path: Path) -> tuple[str, str]:
    if not path.exists():
        return "MANUAL_REVIEW_REQUIRED", "Script not found locally."
    rel_path = rel(path)
    if rel_path == "download_nifty500_cache.py":
        return "WRITES_CANONICAL_CACHE", "Writes root data_cache and fetches broad external data."
    if rel_path == "daily_updater.py":
        return "WRITES_RUNTIME_STATE", "Broad daily updater is not safe for targeted V0.8 snapshot refresh."
    if rel_path == "scripts/refresh_runtime_prices.py":
        return "WRITES_RUNTIME_STATE", "Has dry-run mode, but write mode mutates runtime JSON; wrapper does not run it."
    body = ""
    try:
        body = path.read_text(encoding="utf-8", errors="ignore").lower()
    except Exception as exc:
        return "MANUAL_REVIEW_REQUIRED", f"Could not read script: {exc}"
    if (
        "from execution_router" in body
        or "import execution_router" in body
        or "route_dummy_order(" in body
        or "place_order(" in body
    ):
        return "MAY_CALL_BROKER", "Script references broker/execution routing."
    runtime_names = ("paper_trades.json", "master_regime.json", "dip_buyer_trades.json")
    writes_json = "write_json(" in body or "safe_write_json(" in body or ".write_text(" in body
    if any(name in body for name in runtime_names) and writes_json and "reports" not in body:
        return "WRITES_RUNTIME_STATE", "Script references runtime JSON state."
    if "archive/" in body and ("to_csv" in body or "write_text" in body or "to_parquet" in body):
        return "WRITES_CANONICAL_CACHE", "Script may write under archive/canonical paths."
    if "cache_dir = \"data_cache\"" in body or "cache_dir = 'data_cache'" in body:
        return "WRITES_CANONICAL_CACHE", "Script may write root data_cache/canonical cache."
    if "yf.download" in body or "yfinance" in body or "pd.read_csv(url" in body:
        return "EXTERNAL_NETWORK_REQUIRED", "Script uses external market/network data."
    if "reports/" in body or "reports" in body:
        return "RESEARCH_SAFE", "Appears to write report/research outputs only."
    return "MANUAL_REVIEW_REQUIRED", "No explicit safety classification."


def build_source_inventory() -> pd.DataFrame:
    rows = []
    for script in SCRIPT_CANDIDATES:
        path = ROOT / script
        risk, reason = classify_script(path)
        rows.append(
            {
                "script_path": script,
                "exists": path.exists(),
                "classification": risk,
                "reason": reason,
                "run_by_wrapper": False,
            }
        )
    for path in [NIFTY_CACHE, GOLD_CACHE, BHARAT_BOND_CACHE, OLD_POOL_A_TRADES]:
        df = read_csv(path)
        rows.append(
            {
                "script_path": rel(path),
                "exists": path.exists(),
                "classification": "READ_ONLY_INPUT",
                "reason": f"Rows={len(df)}; columns={','.join(map(str, df.columns[:8])) if not df.empty else ''}",
                "run_by_wrapper": False,
            }
        )
    return pd.DataFrame(rows)


def yfinance_symbol(symbol: str) -> str:
    upper = symbol.upper().strip()
    if upper in {"NIFTY", "NIFTY_50", "^NSEI"}:
        return "^NSEI"
    if upper in {"GOLD", "GOLDBEES"}:
        return "GOLDBEES.NS"
    if upper in {"BHARAT_BOND", "EBBETF0430"}:
        return "EBBETF0430.NS"
    if upper.endswith(".NS") or upper.startswith("^"):
        return upper
    return f"{upper}.NS"


def safe_name(symbol: str) -> str:
    return symbol.replace("^", "INDEX_").replace(".", "_").replace("/", "_").upper()


def infer_required_universe() -> pd.DataFrame:
    rows: list[dict[str, Any]] = [
        {
            "symbol": "NIFTY",
            "yfinance_symbol": "^NSEI",
            "role": "NIFTY benchmark / HMM market series",
            "source": rel(NIFTY_CACHE),
            "required_for_simple_core": True,
            "required_for_full_system": True,
            "output_file": rel(SNAPSHOT_CACHE / "NIFTY.csv"),
        },
        {
            "symbol": "GOLDBEES",
            "yfinance_symbol": "GOLDBEES.NS",
            "role": "Defensive sleeve gold benchmark",
            "source": rel(GOLD_CACHE),
            "required_for_simple_core": True,
            "required_for_full_system": True,
            "output_file": rel(SNAPSHOT_CACHE / "GOLDBEES.csv"),
        },
        {
            "symbol": "EBBETF0430",
            "yfinance_symbol": "EBBETF0430.NS",
            "role": "Defensive sleeve Bharat Bond benchmark",
            "source": rel(BHARAT_BOND_CACHE),
            "required_for_simple_core": True,
            "required_for_full_system": True,
            "output_file": rel(SNAPSHOT_CACHE / "EBBETF0430.csv"),
        },
    ]

    trades = read_csv(OLD_POOL_A_TRADES)
    if not trades.empty and "ticker" in trades.columns:
        symbols = sorted(set(trades["ticker"].dropna().astype(str).str.upper()))
        for symbol in symbols:
            rows.append(
                {
                    "symbol": symbol,
                    "yfinance_symbol": yfinance_symbol(symbol),
                    "role": "Old Pool A reference traded symbol",
                    "source": rel(OLD_POOL_A_TRADES),
                    "required_for_simple_core": True,
                    "required_for_full_system": True,
                    "output_file": rel(SNAPSHOT_CACHE / f"{safe_name(symbol)}.csv"),
                }
            )
    return pd.DataFrame(rows).drop_duplicates(subset=["symbol"], keep="first")


def download_one(symbol: str, yf_symbol: str, output_path: Path) -> dict[str, Any]:
    started = datetime.now().isoformat(timespec="seconds")
    try:
        import yfinance as yf  # type: ignore
    except Exception as exc:
        return {
            "symbol": symbol,
            "yfinance_symbol": yf_symbol,
            "output_file": rel(output_path),
            "action_status": "DOWNLOAD_FAILED",
            "error": f"yfinance unavailable: {exc}",
            "started_at": started,
            "finished_at": datetime.now().isoformat(timespec="seconds"),
        }

    try:
        data = yf.download(yf_symbol, period="max", progress=False, auto_adjust=False, threads=False)
        if isinstance(data.columns, pd.MultiIndex):
            level0 = [str(value) for value in data.columns.get_level_values(0)]
            level1 = [str(value) for value in data.columns.get_level_values(1)]
            price_fields = {"Open", "High", "Low", "Close", "Adj Close", "Volume"}
            if any(value in price_fields for value in level0):
                data.columns = data.columns.get_level_values(0)
            elif any(value in price_fields for value in level1):
                data.columns = data.columns.get_level_values(1)
            else:
                data.columns = data.columns.get_level_values(-1)
        if data.empty:
            raise ValueError("Downloaded dataframe is empty.")
        data = data.reset_index()
        if "Date" not in data.columns and "Datetime" in data.columns:
            data = data.rename(columns={"Datetime": "Date"})
        data["Date"] = pd.to_datetime(data["Date"], errors="coerce").dt.tz_localize(None)
        data = data.dropna(subset=["Date"]).sort_values("Date")
        keep = [col for col in ["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"] if col in data.columns]
        data = data[keep].copy()
        if "Close" not in data.columns:
            raise ValueError(f"Downloaded dataframe for {yf_symbol} has no Close column after normalization.")
        if pd.to_numeric(data["Close"], errors="coerce").dropna().empty:
            raise ValueError(f"Downloaded dataframe for {yf_symbol} has no numeric Close values.")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        data.to_csv(output_path, index=False)
        return {
            "symbol": symbol,
            "yfinance_symbol": yf_symbol,
            "output_file": rel(output_path),
            "action_status": "REFRESHED",
            "error": "",
            "started_at": started,
            "finished_at": datetime.now().isoformat(timespec="seconds"),
        }
    except Exception as exc:
        return {
            "symbol": symbol,
            "yfinance_symbol": yf_symbol,
            "output_file": rel(output_path),
            "action_status": "DOWNLOAD_FAILED",
            "error": str(exc),
            "started_at": started,
            "finished_at": datetime.now().isoformat(timespec="seconds"),
        }


def validate_snapshot(plan: pd.DataFrame, actions: pd.DataFrame) -> pd.DataFrame:
    expected = expected_latest_date()
    rows: list[dict[str, Any]] = []
    action_map = actions.set_index("symbol").to_dict("index") if not actions.empty else {}
    for _, item in plan.iterrows():
        symbol = text(item.get("symbol"))
        output = ROOT / text(item.get("output_file"))
        action = action_map.get(symbol, {})
        df = read_csv(output)
        date_col = "Date" if "Date" in df.columns else "date" if "date" in df.columns else ""
        latest = ""
        duplicate_dates = ""
        missing_close = ""
        missing_volume = ""
        columns_present = ";".join(map(str, df.columns)) if not df.empty else ""
        if date_col:
            parsed_dates = pd.to_datetime(df[date_col], errors="coerce")
            latest = date_text(parsed_dates.max())
            duplicate_dates = int(parsed_dates.duplicated().sum())
        if "Close" in df.columns:
            missing_close = int(pd.to_numeric(df["Close"], errors="coerce").isna().sum())
        elif "close" in df.columns:
            missing_close = int(pd.to_numeric(df["close"], errors="coerce").isna().sum())
        if "Volume" in df.columns:
            missing_volume = int(pd.to_numeric(df["Volume"], errors="coerce").isna().sum())
        latest_ts = pd.to_datetime(latest, errors="coerce")
        expected_ts = pd.to_datetime(expected, errors="coerce")
        if text(action.get("action_status")) != "REFRESHED":
            status = "DOWNLOAD_FAILED"
        elif pd.isna(latest_ts):
            status = "VALIDATION_FAILED"
        elif not pd.isna(expected_ts) and latest_ts < expected_ts:
            status = "STALE_AFTER_DOWNLOAD"
        elif missing_close not in {"", 0}:
            status = "VALIDATION_WARN"
        else:
            status = "FRESH"
        rows.append(
            {
                "symbol": symbol,
                "yfinance_symbol": item.get("yfinance_symbol"),
                "output_file": item.get("output_file"),
                "row_count": len(df),
                "latest_data_date": latest,
                "expected_latest_market_date": expected,
                "ohlcv_columns_present": columns_present,
                "duplicate_dates": duplicate_dates,
                "missing_close": missing_close,
                "missing_volume": missing_volume,
                "timezone_normalized": bool(date_col),
                "freshness_status": status,
                "error": action.get("error", ""),
            }
        )
    return pd.DataFrame(rows)


def expected_latest_date() -> str:
    required = read_csv(REQUIRED_INPUTS)
    if not required.empty and "expected_latest_date" in required.columns:
        values = required["expected_latest_date"].dropna().astype(str)
        values = values[values.str.len() > 0]
        if not values.empty:
            return sorted(values.unique())[-1]
    return EXPECTED_LATEST_FALLBACK


def build_manifest(validation: pd.DataFrame) -> pd.DataFrame:
    if validation.empty:
        return pd.DataFrame()
    manifest = validation.copy()
    manifest["source"] = "yfinance"
    manifest["status"] = manifest["freshness_status"]
    return manifest[
        [
            "symbol",
            "yfinance_symbol",
            "output_file",
            "latest_data_date",
            "source",
            "status",
            "error",
            "row_count",
        ]
    ]


def build_readiness(validation: pd.DataFrame, source_inventory: pd.DataFrame) -> pd.DataFrame:
    refreshed = int((validation["freshness_status"] == "FRESH").sum()) if not validation.empty else 0
    failed = int(validation["freshness_status"].isin(["DOWNLOAD_FAILED", "VALIDATION_FAILED"]).sum()) if not validation.empty else 0
    stale = int((validation["freshness_status"] == "STALE_AFTER_DOWNLOAD").sum()) if not validation.empty else 0
    latest_dates = validation["latest_data_date"].dropna().astype(str) if not validation.empty else pd.Series(dtype=str)
    latest_values = sorted([value for value in latest_dates if value])
    latest_reached = latest_values[-1] if latest_values else ""
    has_data_dir_flag = False
    replay = ROOT / "research" / "full_system_historical_replay_v0.py"
    try:
        body = replay.read_text(encoding="utf-8", errors="ignore")
        has_data_dir_flag = "--data-dir" in body or "data_dir" in body
    except Exception:
        pass
    if failed:
        next_task = "EXTERNAL_DOWNLOAD_FAILED"
        can_rerun = False
    elif not has_data_dir_flag:
        next_task = "PATCH_REPLAY_TO_ACCEPT_DATA_DIR"
        can_rerun = False
    else:
        next_task = "RERUN_V0_8_FROM_RESEARCH_SNAPSHOT"
        can_rerun = True
    return pd.DataFrame(
        [
            {
                "snapshot_refresh_succeeded": bool(failed == 0 and refreshed > 0),
                "files_refreshed": refreshed,
                "failed_files": failed,
                "stale_after_download_files": stale,
                "latest_data_date_reached": latest_reached,
                "expected_latest_market_date": expected_latest_date(),
                "v0_8_can_rerun_from_snapshot": can_rerun,
                "replay_accepts_data_dir": has_data_dir_flag,
                "exact_next_task": next_task,
                "production_mutation": "NONE",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }
        ]
    )


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.fillna("")
    for col in view.columns:
        view[col] = view[col].astype(str).str.replace("|", "/", regex=False)
    header = "| " + " | ".join(view.columns.astype(str)) + " |"
    sep = "| " + " | ".join(["---"] * len(view.columns)) + " |"
    rows = ["| " + " | ".join(row) + " |" for row in view.to_numpy(dtype=str)]
    if max_rows and len(df) > max_rows:
        rows.append(f"\n_Showing {max_rows} of {len(df)} rows._")
    return "\n".join([header, sep, *rows])


def build_report(
    source_inventory: pd.DataFrame,
    plan: pd.DataFrame,
    actions: pd.DataFrame,
    manifest: pd.DataFrame,
    validation: pd.DataFrame,
    readiness: pd.DataFrame,
) -> str:
    ready = readiness.iloc[0].to_dict() if not readiness.empty else {}
    failed = validation[validation["freshness_status"].astype(str).ne("FRESH")] if not validation.empty else pd.DataFrame()
    return f"""# V0.8 Research Market-Data Snapshot Refresh

Research-only external/source market-data snapshot refresh. No live trading was enabled. No orders were placed. No broker/execution code was called. No production JSON state, `paper_trades.json`, `master_regime.json`, `approved_universe.json`, dashboard runtime state, root `data_cache`, archive canonical files, or live Pool A / Pool B / router / scanner / executor logic was modified.

## Executive Verdict
- Snapshot refresh succeeded: `{ready.get('snapshot_refresh_succeeded', False)}`
- Files refreshed and fresh: `{ready.get('files_refreshed', 0)}`
- Failed files: `{ready.get('failed_files', 0)}`
- Stale after download: `{ready.get('stale_after_download_files', 0)}`
- Latest data date reached: `{ready.get('latest_data_date_reached', '')}`
- Expected latest market date: `{ready.get('expected_latest_market_date', '')}`
- V0.8 can rerun from snapshot: `{ready.get('v0_8_can_rerun_from_snapshot', False)}`
- Exact next task: `{ready.get('exact_next_task', '')}`

## Source Script Classification
{markdown_table(source_inventory)}

## Download Plan
{markdown_table(plan[['symbol', 'yfinance_symbol', 'role', 'output_file']], max_rows=80)}

## Refresh Actions
{markdown_table(actions, max_rows=80)}

## Snapshot Manifest
{markdown_table(manifest, max_rows=80)}

## Validation Summary
{markdown_table(validation, max_rows=80)}

## Failures Or Stale Outputs
{markdown_table(failed[['symbol', 'yfinance_symbol', 'freshness_status', 'latest_data_date', 'error']], max_rows=80) if not failed.empty else '_No failed/stale outputs._'}

## Replay Integration Status
The snapshot was written under `reports/research_snapshots/v0_8_market_data_refresh/data_cache/`. If `replay_accepts_data_dir` is false, the next step is to patch the replay to accept a research-only data directory before rerunning V0.8 from the snapshot.

## How to rerun V0.8 from the research snapshot

Use the v0.8 replay `--data-dir` flag only with the isolated research snapshot directory:

```powershell
python research/full_system_historical_replay_v0.py --version v0.8 --start-year 2021 --end-year 2026 --data-dir reports/research_snapshots/v0_8_market_data_refresh/data_cache
```

Default replay behavior is unchanged when `--data-dir` is omitted. In snapshot mode, the replay validates required `Date` and `Close` columns for NIFTY, GOLDBEES, EBBETF0430, and the Old Pool A traded-symbol snapshot files. If any required snapshot file is missing or invalid, the replay writes a fail-closed audit under `reports/full_system_replay_snapshot/` and does not fall back to root `data_cache` or report-local benchmark caches.

Snapshot-mode outputs:

- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_summary.csv`
- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_equity_curve.csv`
- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_drawdown.csv`
- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_data_chain.csv`
- `reports/full_system_replay_snapshot/full_system_v0_8_snapshot_report.md`

Important limitation: current v0.8 still consumes existing report-local component equity curves for Pool A, Pool B, and Low-Vol. Snapshot mode validates the required stock OHLCV files and replaces NIFTY, GOLDBEES, and the defensive sleeve benchmark inputs from the supplied research snapshot. Full raw component rebuilds from the snapshot remain a separate research task.

## Hard Warning
This does not authorize live trading, broker execution, tiny paper, or production routing.

Generated: {datetime.now().isoformat(timespec='seconds')}
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_CACHE.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    GOVERNANCE_DIR.mkdir(parents=True, exist_ok=True)

    source_inventory = build_source_inventory()
    plan = infer_required_universe()
    action_rows = []
    for _, item in plan.iterrows():
        output = ROOT / text(item.get("output_file"))
        action_rows.append(download_one(text(item.get("symbol")), text(item.get("yfinance_symbol")), output))
    actions = pd.DataFrame(action_rows)
    validation = validate_snapshot(plan, actions)
    manifest = build_manifest(validation)
    readiness = build_readiness(validation, source_inventory)
    report = build_report(source_inventory, plan, actions, manifest, validation, readiness)

    source_inventory.to_csv(SOURCE_INVENTORY_OUT, index=False)
    plan.to_csv(DOWNLOAD_PLAN_OUT, index=False)
    actions.to_csv(ACTIONS_OUT, index=False)
    manifest.to_csv(MANIFEST_OUT, index=False)
    validation.to_csv(VALIDATION_OUT, index=False)
    readiness.to_csv(READINESS_OUT, index=False)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOC_PATH.write_text(report, encoding="utf-8")

    print(f"Wrote {rel(SOURCE_INVENTORY_OUT)}")
    print(f"Wrote {rel(DOWNLOAD_PLAN_OUT)}")
    print(f"Wrote {rel(ACTIONS_OUT)}")
    print(f"Wrote {rel(MANIFEST_OUT)}")
    print(f"Wrote {rel(VALIDATION_OUT)}")
    print(f"Wrote {rel(READINESS_OUT)}")
    print(f"Wrote {rel(REPORT_OUT)}")
    print(f"Wrote {rel(DOC_PATH)}")


if __name__ == "__main__":
    main()
