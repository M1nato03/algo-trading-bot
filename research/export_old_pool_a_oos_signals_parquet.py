"""Safely export archived Old Pool A OOS signal parquet to CSV.

Research-only utility. It never writes to archive files, production JSON state,
or execution paths. If no parquet reader is installed, it writes a clear
manifest/report instead of fabricating an export.
"""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path
from typing import Iterable

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PARQUET_PATH = ROOT / "archive" / "walk_forward_oos_signals.parquet"
OUT_DIR = ROOT / "reports" / "pit_universe"
CSV_OUT = OUT_DIR / "old_pool_a_archived_oos_signals_export.csv"
MANIFEST_OUT = OUT_DIR / "old_pool_a_archived_oos_signals_export_manifest.csv"
REPORT_OUT = OUT_DIR / "old_pool_a_archived_oos_signals_export_report.md"

INSTALL_COMMAND = "python -m pip install pyarrow"


def module_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def available_parquet_engines() -> list[str]:
    engines: list[str] = []
    if module_available("pyarrow"):
        engines.append("pyarrow")
    if module_available("fastparquet"):
        engines.append("fastparquet")
    return engines


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_first_column(columns: Iterable[str], candidates: Iterable[str]) -> str | None:
    normalized = {str(col).lower(): str(col) for col in columns}
    for candidate in candidates:
        if candidate.lower() in normalized:
            return normalized[candidate.lower()]
    return None


def summarize_export(df: pd.DataFrame, engine: str, csv_written: bool, status: str) -> dict[str, object]:
    date_col = find_first_column(df.columns, ["date", "Date", "signal_date", "entry_date"])
    symbol_col = find_first_column(
        df.columns,
        ["ticker", "Ticker", "symbol", "Symbol", "candidate_symbol"],
    )

    min_date = ""
    max_date = ""
    if date_col:
        dates = pd.to_datetime(df[date_col], errors="coerce")
        if dates.notna().any():
            min_date = dates.min().date().isoformat()
            max_date = dates.max().date().isoformat()

    symbol_count = ""
    if symbol_col:
        symbol_count = int(df[symbol_col].dropna().astype(str).nunique())

    csv_sha = sha256_file(CSV_OUT) if csv_written and CSV_OUT.exists() else ""
    return {
        "status": status,
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns": "|".join(map(str, df.columns)),
        "min_date": min_date,
        "max_date": max_date,
        "symbol_count": symbol_count,
        "parquet_path": str(PARQUET_PATH.relative_to(ROOT)),
        "csv_path": str(CSV_OUT.relative_to(ROOT)) if csv_written else "",
        "engine_used": engine,
        "parquet_sha256": sha256_file(PARQUET_PATH) if PARQUET_PATH.exists() else "",
        "csv_sha256": csv_sha,
        "csv_written": csv_written,
        "safety_note": "Generated report artifact; do not commit if large unless explicitly approved.",
    }


def write_manifest(row: dict[str, object]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([row]).to_csv(MANIFEST_OUT, index=False)


def write_report(row: dict[str, object], details: list[str]) -> None:
    lines = [
        "# Old Pool A Archived OOS Signal Parquet Export",
        "",
        "Research-only export utility. No live trading was enabled, no orders were placed, "
        "no broker/execution code was called, and no production JSON state or archive "
        "canonical file was modified.",
        "",
        "## Result",
        f"- Status: `{row.get('status', '')}`",
        f"- Engine used: `{row.get('engine_used', '')}`",
        f"- Row count: `{row.get('row_count', '')}`",
        f"- Column count: `{row.get('column_count', '')}`",
        f"- Date range: `{row.get('min_date', '')}` to `{row.get('max_date', '')}`",
        f"- Symbol count: `{row.get('symbol_count', '')}`",
        f"- Parquet path: `{row.get('parquet_path', '')}`",
        f"- CSV path: `{row.get('csv_path', '')}`",
        f"- CSV written: `{row.get('csv_written', '')}`",
        "",
        "## Details",
    ]
    lines.extend(f"- {detail}" for detail in details)
    lines.extend(
        [
            "",
            "## Safety",
            "- The source parquet was not modified.",
            "- No files were written under `archive/`.",
            "- Outputs are local report artifacts under `reports/pit_universe/`.",
            "- The exported CSV may be large and should not be committed unless explicitly approved.",
        ]
    )
    REPORT_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def missing_parquet_row() -> dict[str, object]:
    return {
        "status": "INPUT_PARQUET_MISSING",
        "row_count": 0,
        "column_count": 0,
        "columns": "",
        "min_date": "",
        "max_date": "",
        "symbol_count": "",
        "parquet_path": str(PARQUET_PATH.relative_to(ROOT)),
        "csv_path": "",
        "engine_used": "",
        "parquet_sha256": "",
        "csv_sha256": "",
        "csv_written": False,
        "safety_note": "Input parquet missing; no export fabricated.",
    }


def missing_engine_row(engines: list[str]) -> dict[str, object]:
    return {
        "status": "PARQUET_ENGINE_MISSING",
        "row_count": 0,
        "column_count": 0,
        "columns": "",
        "min_date": "",
        "max_date": "",
        "symbol_count": "",
        "parquet_path": str(PARQUET_PATH.relative_to(ROOT)),
        "csv_path": "",
        "engine_used": "",
        "parquet_sha256": sha256_file(PARQUET_PATH) if PARQUET_PATH.exists() else "",
        "csv_sha256": "",
        "csv_written": False,
        "safety_note": "Install a parquet reader and rerun; no CSV was fabricated.",
        "installed_parquet_engines": "|".join(engines),
        "install_command": INSTALL_COMMAND,
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    if not PARQUET_PATH.exists():
        row = missing_parquet_row()
        write_manifest(row)
        write_report(row, ["Input parquet file does not exist.", "No CSV was written."])
        print(f"Status: {row['status']}")
        return 1

    engines = available_parquet_engines()
    if not engines:
        row = missing_engine_row(engines)
        write_manifest(row)
        write_report(
            row,
            [
                "No installed parquet engine was found.",
                f"Install command: `{INSTALL_COMMAND}`",
                "No CSV was written, so downstream replay remains blocked on conversion.",
            ],
        )
        print("Status: PARQUET_ENGINE_MISSING")
        print(f"Install command: {INSTALL_COMMAND}")
        return 0

    errors: list[str] = []
    for engine in engines:
        try:
            df = pd.read_parquet(PARQUET_PATH, engine=engine)
            df.insert(0, "archived_signal_row_id", range(len(df)))
            df.to_csv(CSV_OUT, index=False)
            row = summarize_export(df, engine, csv_written=True, status="EXPORT_SUCCEEDED")
            write_manifest(row)
            write_report(
                row,
                [
                    "Parquet was read successfully.",
                    "`archived_signal_row_id` was added to preserve original row order.",
                    "All original parquet columns were exported after the row id column.",
                ],
            )
            print(f"Status: EXPORT_SUCCEEDED using {engine}")
            print(f"Rows exported: {len(df)}")
            return 0
        except Exception as exc:  # noqa: BLE001 - report concise engine-specific failures.
            errors.append(f"{engine}: {type(exc).__name__}: {exc}")

    row = {
        "status": "PARQUET_READ_FAILED",
        "row_count": 0,
        "column_count": 0,
        "columns": "",
        "min_date": "",
        "max_date": "",
        "symbol_count": "",
        "parquet_path": str(PARQUET_PATH.relative_to(ROOT)),
        "csv_path": "",
        "engine_used": "|".join(engines),
        "parquet_sha256": sha256_file(PARQUET_PATH),
        "csv_sha256": "",
        "csv_written": False,
        "safety_note": "Parquet engines exist but read failed; no CSV was fabricated.",
        "errors": " || ".join(errors),
    }
    write_manifest(row)
    write_report(row, ["Parquet engines were found, but all read attempts failed.", *errors])
    print("Status: PARQUET_READ_FAILED")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
