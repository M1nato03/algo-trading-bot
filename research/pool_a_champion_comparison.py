"""Pool A Champion comparison research script.

Compares the old walk-forward Pool A champion against C466 challenger curves on
an honest common period. This is research-only: it does not call broker routing,
place orders, mutate production JSON state, or modify execution logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import struct
import zlib

import numpy as np
import pandas as pd

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    HAS_MATPLOTLIB = True
except Exception:
    plt = None
    HAS_MATPLOTLIB = False


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
REPORTS = ROOT / "reports"
OUTPUT_DIR = REPORTS / "pool_a_champion_comparison"

OLD_EQUITY = ARCHIVE / "walk_forward_equity.csv"
C466_EQUITY = REPORTS / "portfolio_simulation" / "portfolio_equity_curve.csv"
FULL_SYSTEM_V03_EQUITY = REPORTS / "full_system_replay" / "full_system_v0_3_equity_curve.csv"
NIFTY_CACHE = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"


@dataclass
class CurveSource:
    name: str
    curve: pd.Series | None
    source_file: Path
    date_column: str
    value_column: str
    data_quality: str
    notes: str
    columns: list[str]


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def normalize_curve(series: pd.Series, base: float = 100.0) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    clean = clean[clean > 0]
    if clean.empty:
        return clean
    return clean / clean.iloc[0] * base


def drawdown(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce")
    return (clean / clean.cummax() - 1.0) * 100.0


def total_return_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return np.nan
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def cagr_pct(curve: pd.Series) -> float:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return np.nan
    years = (pd.Timestamp(clean.index[-1]) - pd.Timestamp(clean.index[0])).days / 365.25
    if years <= 0:
        return np.nan
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def yearly_returns(curves: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if curves.empty:
        return pd.DataFrame()
    for year, block in curves.groupby(curves.index.year):
        row: dict[str, Any] = {"year": int(year)}
        for col in curves.columns:
            clean = pd.to_numeric(block[col], errors="coerce").dropna()
            if len(clean) >= 2 and clean.iloc[0] != 0:
                row[col] = round(float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0), 2)
            else:
                row[col] = np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def load_curve_from_csv(
    name: str,
    path: Path,
    date_col: str,
    value_col: str,
    quality: str,
    notes: str,
) -> CurveSource:
    df = read_csv_safe(path)
    columns = list(df.columns) if not df.empty else []
    if df.empty or date_col not in df.columns or value_col not in df.columns:
        return CurveSource(
            name=name,
            curve=None,
            source_file=path,
            date_column=date_col,
            value_column=value_col,
            data_quality="UNAVAILABLE",
            notes=f"Missing required columns {date_col}/{value_col}. {notes}",
            columns=columns,
        )

    work = df[[date_col, value_col]].copy()
    work[date_col] = pd.to_datetime(work[date_col], errors="coerce").dt.tz_localize(None)
    work[value_col] = pd.to_numeric(work[value_col], errors="coerce")
    work = work.dropna(subset=[date_col, value_col]).sort_values(date_col)
    work = work.drop_duplicates(subset=[date_col], keep="last").set_index(date_col)
    curve = normalize_curve(work[value_col])
    return CurveSource(
        name=name,
        curve=curve,
        source_file=path,
        date_column=date_col,
        value_column=value_col,
        data_quality=quality if not curve.empty else "UNAVAILABLE",
        notes=notes,
        columns=columns,
    )


def load_sources() -> dict[str, CurveSource]:
    sources: dict[str, CurveSource] = {}
    sources["OLD_CHAMPION"] = load_curve_from_csv(
        "OLD_CHAMPION",
        OLD_EQUITY,
        "Date",
        "Total_Equity",
        "DAILY_TRUE_OLD_WALK_FORWARD",
        "Old Quant Sniper v8 walk-forward equity curve.",
    )
    sources["C466"] = load_curve_from_csv(
        "C466",
        C466_EQUITY,
        "date",
        "total_equity",
        "DAILY_TRUE_RESEARCH_PORTFOLIO",
        "Config 466 / breakout portfolio simulation curve.",
    )
    sources["C466_DEFENSIVE"] = load_curve_from_csv(
        "C466_DEFENSIVE",
        FULL_SYSTEM_V03_EQUITY,
        "Date",
        "C466_DEFENSIVE_ONLY",
        "DAILY_EVENT_TRUE_DERIVED_OVERLAY",
        "Derived C466 defensive overlay curve from full-system replay output.",
    )
    sources["NIFTY"] = load_curve_from_csv(
        "NIFTY",
        NIFTY_CACHE,
        "Date",
        "Close",
        "DAILY_TRUE_BENCHMARK",
        "Local NIFTY benchmark cache.",
    )
    return sources


def audit_sources(sources: dict[str, CurveSource]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for source in sources.values():
        curve = source.curve.dropna() if source.curve is not None and not source.curve.empty else pd.Series(dtype=float)
        rows.append(
            {
                "curve_name": source.name,
                "source_file": str(source.source_file.relative_to(ROOT)) if source.source_file.exists() else str(source.source_file),
                "exists": source.source_file.exists(),
                "start_date": curve.index.min().strftime("%Y-%m-%d") if not curve.empty else "",
                "end_date": curve.index.max().strftime("%Y-%m-%d") if not curve.empty else "",
                "rows": int(len(curve)),
                "date_column": source.date_column,
                "value_column": source.value_column,
                "data_quality_level": source.data_quality,
                "columns": ", ".join(map(str, source.columns[:14])),
                "notes": source.notes,
            }
        )
    return pd.DataFrame(rows)


def common_period(sources: list[CurveSource]) -> tuple[pd.Timestamp, pd.Timestamp]:
    usable = [source.curve.dropna() for source in sources if source.curve is not None and not source.curve.dropna().empty]
    if len(usable) != len(sources):
        missing = [source.name for source in sources if source.curve is None or source.curve.dropna().empty]
        raise ValueError(f"Cannot compare common period; missing curves: {', '.join(missing)}")
    start = max(curve.index.min() for curve in usable)
    end = min(curve.index.max() for curve in usable)
    if start >= end:
        raise ValueError("No overlapping common period across Pool A comparison curves.")
    return pd.Timestamp(start), pd.Timestamp(end)


def align_common_curves(sources: dict[str, CurveSource]) -> tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp]:
    comparison_sources = [
        sources["OLD_CHAMPION"],
        sources["C466"],
        sources["NIFTY"],
    ]
    if sources["C466_DEFENSIVE"].curve is not None and not sources["C466_DEFENSIVE"].curve.dropna().empty:
        comparison_sources.append(sources["C466_DEFENSIVE"])

    start, end = common_period(comparison_sources)
    index = comparison_sources[0].curve.index
    for source in comparison_sources[1:]:
        index = index.union(source.curve.index)
    index = index.sort_values()
    index = index[(index >= start) & (index <= end)]

    out = pd.DataFrame(index=index)
    out["OLD_CHAMPION_COMMON_PERIOD"] = sources["OLD_CHAMPION"].curve.reindex(index).ffill()
    out["C466_COMMON_PERIOD"] = sources["C466"].curve.reindex(index).ffill()
    if sources["C466_DEFENSIVE"].curve is not None and not sources["C466_DEFENSIVE"].curve.dropna().empty:
        out["C466_DEFENSIVE_COMMON_PERIOD"] = sources["C466_DEFENSIVE"].curve.reindex(index).ffill()
    out["NIFTY_COMMON_PERIOD"] = sources["NIFTY"].curve.reindex(index).ffill()
    out = out.dropna()
    for col in out.columns:
        out[col] = normalize_curve(out[col])
    return out, start, end


def build_fairness_audit(
    sources: dict[str, CurveSource],
    common_curves: pd.DataFrame,
    common_start: pd.Timestamp,
    common_end: pd.Timestamp,
) -> pd.DataFrame:
    """Document whether each comparison variant is fairly sliced and normalized."""
    rows: list[dict[str, Any]] = []
    variant_map = {
        "OLD_CHAMPION_FULL_PERIOD": ("OLD_CHAMPION", None),
        "OLD_CHAMPION_COMMON_PERIOD": ("OLD_CHAMPION", "OLD_CHAMPION_COMMON_PERIOD"),
        "C466_COMMON_PERIOD": ("C466", "C466_COMMON_PERIOD"),
        "C466_DEFENSIVE_COMMON_PERIOD": ("C466_DEFENSIVE", "C466_DEFENSIVE_COMMON_PERIOD"),
        "NIFTY_COMMON_PERIOD": ("NIFTY", "NIFTY_COMMON_PERIOD"),
    }

    for variant, (source_key, common_col) in variant_map.items():
        source = sources.get(source_key)
        if source is None:
            continue
        source_curve = source.curve.dropna() if source.curve is not None and not source.curve.empty else pd.Series(dtype=float)
        common_series = (
            common_curves[common_col].dropna()
            if common_col is not None and common_col in common_curves.columns
            else pd.Series(dtype=float)
        )
        normalized_at_common_start = (
            bool(not common_series.empty and np.isclose(float(common_series.iloc[0]), 100.0, rtol=0.0, atol=1e-6))
            if common_col is not None
            else False
        )
        metrics_recomputed = common_col is not None and not common_series.empty
        warning = ""
        if variant == "OLD_CHAMPION_FULL_PERIOD":
            warning = "Full-period reference only; challengers are not compared against this longer period."
        elif source_key in {"C466", "C466_DEFENSIVE"}:
            warning = "C466 has not been tested over full 2017-2026 old champion period."
        elif variant == "OLD_CHAMPION_COMMON_PERIOD":
            warning = (
                "Common-period metrics are recomputed on the sliced curve; matching full-period max DD "
                "means the worst drawdown also occurred inside the common window."
            )

        rows.append(
            {
                "variant": variant,
                "source_file": str(source.source_file.relative_to(ROOT)) if source.source_file.exists() else str(source.source_file),
                "original_start": source_curve.index.min().strftime("%Y-%m-%d") if not source_curve.empty else "",
                "original_end": source_curve.index.max().strftime("%Y-%m-%d") if not source_curve.empty else "",
                "common_start": common_start.strftime("%Y-%m-%d"),
                "common_end": common_end.strftime("%Y-%m-%d"),
                "normalized_at_common_start": "yes" if normalized_at_common_start else "no",
                "metrics_recomputed_on_common_slice": "yes" if metrics_recomputed else "no",
                "warning": warning,
            }
        )
    return pd.DataFrame(rows)


def build_summary(
    old_full_curve: pd.Series,
    common_curves: pd.DataFrame,
    source_audit: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    yearly = yearly_returns(common_curves).set_index("year") if not common_curves.empty else pd.DataFrame()
    old_full_yearly = yearly_returns(pd.DataFrame({"OLD_CHAMPION_FULL_PERIOD": old_full_curve})).set_index("year")
    nifty_common = common_curves["NIFTY_COMMON_PERIOD"] if "NIFTY_COMMON_PERIOD" in common_curves.columns else pd.Series(dtype=float)
    old_common = common_curves["OLD_CHAMPION_COMMON_PERIOD"] if "OLD_CHAMPION_COMMON_PERIOD" in common_curves.columns else pd.Series(dtype=float)

    metric_items = {"OLD_CHAMPION_FULL_PERIOD": old_full_curve}
    for col in common_curves.columns:
        metric_items[col] = common_curves[col]

    for name, curve in metric_items.items():
        clean = curve.dropna()
        dd = drawdown(clean)
        total_return = total_return_pct(clean)
        max_dd = float(dd.min()) if not dd.empty else np.nan
        row: dict[str, Any] = {
            "variant": name,
            "start_date": clean.index.min().strftime("%Y-%m-%d") if not clean.empty else "",
            "end_date": clean.index.max().strftime("%Y-%m-%d") if not clean.empty else "",
            "rows": int(len(clean)),
            "total_return_pct": round(total_return, 2) if not pd.isna(total_return) else np.nan,
            "cagr_pct": round(cagr_pct(clean), 2) if not pd.isna(cagr_pct(clean)) else np.nan,
            "max_drawdown_pct": round(max_dd, 2) if not pd.isna(max_dd) else np.nan,
            "return_drawdown_score": round(total_return / abs(max_dd), 3) if max_dd < 0 and not pd.isna(total_return) else np.nan,
            "return_2022_pct": np.nan,
            "return_2023_pct": np.nan,
            "return_2024_pct": np.nan,
            "return_2025_pct": np.nan,
            "worst_year_pct": np.nan,
            "best_year_pct": np.nan,
            "excess_vs_nifty_pct": np.nan,
            "excess_vs_old_champion_common_pct": np.nan,
            "data_quality_level": "",
        }

        if name == "OLD_CHAMPION_FULL_PERIOD" and name in old_full_yearly.columns:
            yr = old_full_yearly[name].dropna()
            row["return_2022_pct"] = round(float(yr.get(2022, np.nan)), 2) if not pd.isna(yr.get(2022, np.nan)) else np.nan
            row["return_2023_pct"] = round(float(yr.get(2023, np.nan)), 2) if not pd.isna(yr.get(2023, np.nan)) else np.nan
            row["return_2024_pct"] = round(float(yr.get(2024, np.nan)), 2) if not pd.isna(yr.get(2024, np.nan)) else np.nan
            row["return_2025_pct"] = round(float(yr.get(2025, np.nan)), 2) if not pd.isna(yr.get(2025, np.nan)) else np.nan
            row["worst_year_pct"] = round(float(yr.min()), 2) if not yr.empty else np.nan
            row["best_year_pct"] = round(float(yr.max()), 2) if not yr.empty else np.nan
        elif name in yearly.columns:
            yr = yearly[name].dropna()
            row["return_2022_pct"] = round(float(yr.get(2022, np.nan)), 2) if not pd.isna(yr.get(2022, np.nan)) else np.nan
            row["return_2023_pct"] = round(float(yr.get(2023, np.nan)), 2) if not pd.isna(yr.get(2023, np.nan)) else np.nan
            row["return_2024_pct"] = round(float(yr.get(2024, np.nan)), 2) if not pd.isna(yr.get(2024, np.nan)) else np.nan
            row["return_2025_pct"] = round(float(yr.get(2025, np.nan)), 2) if not pd.isna(yr.get(2025, np.nan)) else np.nan
            row["worst_year_pct"] = round(float(yr.min()), 2) if not yr.empty else np.nan
            row["best_year_pct"] = round(float(yr.max()), 2) if not yr.empty else np.nan

        if name != "OLD_CHAMPION_FULL_PERIOD" and not nifty_common.empty:
            row["excess_vs_nifty_pct"] = round(total_return - total_return_pct(nifty_common), 2)
        if name not in {"OLD_CHAMPION_FULL_PERIOD", "OLD_CHAMPION_COMMON_PERIOD"} and not old_common.empty:
            row["excess_vs_old_champion_common_pct"] = round(total_return - total_return_pct(old_common), 2)

        if name == "OLD_CHAMPION_FULL_PERIOD" or name == "OLD_CHAMPION_COMMON_PERIOD":
            quality_name = "OLD_CHAMPION"
        elif name == "C466_COMMON_PERIOD":
            quality_name = "C466"
        elif name == "C466_DEFENSIVE_COMMON_PERIOD":
            quality_name = "C466_DEFENSIVE"
        elif name == "NIFTY_COMMON_PERIOD":
            quality_name = "NIFTY"
        else:
            quality_name = ""
        match = source_audit[source_audit["curve_name"] == quality_name]
        if not match.empty:
            row["data_quality_level"] = match.iloc[0]["data_quality_level"]
        rows.append(row)
    return pd.DataFrame(rows)


def build_drawdown_frame(curves: pd.DataFrame) -> pd.DataFrame:
    dd = pd.DataFrame(index=curves.index)
    for col in curves.columns:
        dd[col] = drawdown(curves[col])
    return dd


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows available._"
    work = df.copy()
    if max_rows is not None:
        work = work.head(max_rows)
    work = work.fillna("")
    headers = list(work.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in work.iterrows():
        values: list[str] = []
        for col in headers:
            value = row[col]
            if isinstance(value, float):
                values.append(f"{value:.2f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_simple_line_png(df: pd.DataFrame, out_path: Path, width: int = 1400, height: int = 760) -> None:
    """Tiny fallback PNG writer for environments without matplotlib."""
    data = df.copy().dropna(how="all")
    if data.empty:
        data = pd.DataFrame({"empty": [0.0, 1.0]})

    colors = [
        (37, 99, 235),
        (220, 38, 38),
        (5, 150, 105),
        (124, 58, 237),
        (107, 114, 128),
    ]
    canvas = bytearray([255, 255, 255] * width * height)

    def set_pixel(x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            idx = (y * width + x) * 3
            canvas[idx : idx + 3] = bytes(color)

    def draw_line(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            set_pixel(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    left, right, top, bottom = 80, width - 40, 40, height - 70
    for x in range(left, right):
        set_pixel(x, bottom, (210, 210, 210))
    for y in range(top, bottom):
        set_pixel(left, y, (210, 210, 210))

    values = data.apply(pd.to_numeric, errors="coerce")
    global_min = float(values.min().min())
    global_max = float(values.max().max())
    if not np.isfinite(global_min) or not np.isfinite(global_max) or global_min == global_max:
        global_min, global_max = 0.0, 1.0
    n = max(len(values), 2)

    for i, col in enumerate(values.columns):
        series = values[col].ffill().bfill()
        points: list[tuple[int, int]] = []
        for j, value in enumerate(series):
            x = left + int((right - left) * (j / max(n - 1, 1)))
            y = bottom - int((bottom - top) * ((float(value) - global_min) / (global_max - global_min)))
            points.append((x, y))
        color = colors[i % len(colors)]
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            draw_line(x0, y0, x1, y1, color)

    raw = b"".join(b"\x00" + bytes(canvas[y * width * 3 : (y + 1) * width * 3]) for y in range(height))

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )
    out_path.write_bytes(png)


def plot_curves(curves: pd.DataFrame, out_path: Path, title: str, ylabel: str) -> None:
    if HAS_MATPLOTLIB and plt is not None:
        fig, ax = plt.subplots(figsize=(14, 7))
        for col in curves.columns:
            ax.plot(curves.index, curves[col], linewidth=2.1, label=col)
        ax.set_title(title, fontsize=14, weight="bold")
        ax.set_xlabel("Date")
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.25)
        ax.legend(loc="best")
        fig.tight_layout()
        fig.savefig(out_path, dpi=160)
        plt.close(fig)
        return
    write_simple_line_png(curves, out_path)


def validate_chart(path: Path, curves: pd.DataFrame) -> dict[str, Any]:
    return {
        "file": path.name,
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "size_gt_10kb": path.exists() and path.stat().st_size > 10_000,
        "row_count": int(len(curves)),
        "columns_plotted": ", ".join(map(str, curves.columns)),
        "start_date": curves.index.min().strftime("%Y-%m-%d") if not curves.empty else "",
        "end_date": curves.index.max().strftime("%Y-%m-%d") if not curves.empty else "",
    }


def write_report(
    source_audit: pd.DataFrame,
    fairness_audit: pd.DataFrame,
    summary: pd.DataFrame,
    yearly: pd.DataFrame,
    chart_validation: pd.DataFrame,
    common_start: pd.Timestamp,
    common_end: pd.Timestamp,
) -> None:
    old_full = summary[summary["variant"] == "OLD_CHAMPION_FULL_PERIOD"]
    old_common = summary[summary["variant"] == "OLD_CHAMPION_COMMON_PERIOD"]
    c466 = summary[summary["variant"] == "C466_COMMON_PERIOD"]
    c466_def = summary[summary["variant"] == "C466_DEFENSIVE_COMMON_PERIOD"]
    old_common_row = old_common.iloc[0].to_dict() if not old_common.empty else {}
    c466_row = c466.iloc[0].to_dict() if not c466.empty else {}
    c466_def_row = c466_def.iloc[0].to_dict() if not c466_def.empty else {}

    c466_beats_old_return = bool(c466_row and old_common_row and c466_row["total_return_pct"] > old_common_row["total_return_pct"])
    c466_beats_old_dd = bool(c466_row and old_common_row and c466_row["max_drawdown_pct"] > old_common_row["max_drawdown_pct"])
    defensive_improves_score = bool(
        c466_def_row
        and c466_row
        and c466_def_row.get("return_drawdown_score", -np.inf) > c466_row.get("return_drawdown_score", -np.inf)
    )
    replacement_ready = bool(c466_beats_old_return and c466_beats_old_dd)

    lines = [
        "# Pool A Champion Comparison",
        "",
        "## Executive Verdict",
        f"Common comparison period: **{common_start.date()} to {common_end.date()}**.",
        f"C466 beats old champion on common-period return: **{c466_beats_old_return}**.",
        f"C466 beats old champion on common-period drawdown: **{c466_beats_old_dd}**.",
        f"C466 defensive overlay improves C466 risk-adjusted score: **{defensive_improves_score}**.",
        f"C466 ready to replace Pool A Champion: **{replacement_ready}**.",
        "",
        "## 1. Curve Source Audit",
        markdown_table(source_audit),
        "",
        "## 2. Fairness and Metric Correctness Audit",
        markdown_table(fairness_audit),
        "",
        "**Critical warning:** C466 has not been tested over the full 2017-2026 old champion period. "
        "This report is a common-period comparison from the first date where all required curves overlap.",
        "",
        "Metric checks:",
        "- All common-period curves are normalized to 100 at the same common start date.",
        "- C466 is compared only on the common period, not against the old champion's full 2017-2026 period.",
        "- Old champion common-period max drawdown is recomputed on the common-period slice.",
        "- Yearly returns are computed from the common-period normalized curves.",
        "- C466 source assumptions remain research-grade portfolio simulation assumptions, not the old walk-forward engine.",
        "",
        "## 3. Summary Metrics",
        markdown_table(summary),
        "",
        "## 4. Yearly Returns",
        markdown_table(yearly),
        "",
        "## 5. Interpretation",
        "- The old champion is evaluated both over its full 2017-2026 period and over the fair common period.",
        "- C466 is not allowed to inherit the old champion's longer historical proof.",
        "- C466 defensive overlay is evaluated as a risk-adjusted improvement candidate, not as automatic proof of replacement.",
        "- NIFTY is included as the common-period benchmark.",
        "",
        "## 6. What C466 Must Prove Next",
        "- Beat the old champion on the same period, not only a shorter or friendlier slice.",
        "- Preserve regime-aware probability selectivity.",
        "- Prove entries are not just overfit breakout rules.",
        "- Maintain or improve drawdown.",
        "- Match or improve trade-level evidence once C466 trade logs are aligned.",
        "",
        "## 7. Limitations",
        "- The old champion has a longer full-period record than C466.",
        "- C466 may use a different universe and different portfolio assumptions.",
        "- C466 defensive overlay is derived from full-system replay output, not a standalone original Pool A execution ledger.",
        "- Mixed data sources mean this is a research comparison, not a final production promotion decision.",
        "",
        "## 8. Chart Validation",
        markdown_table(chart_validation),
        "",
        "> Research-only comparison. No live trading, broker routing, production JSON mutation, Pool A/Pool B execution change, or approved universe mutation.",
    ]
    (OUTPUT_DIR / "pool_a_comparison_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sources = load_sources()
    source_audit = audit_sources(sources)
    common_curves, common_start, common_end = align_common_curves(sources)
    old_full_curve = sources["OLD_CHAMPION"].curve
    if old_full_curve is None or old_full_curve.empty:
        raise ValueError("Old champion curve is unavailable.")

    fairness_audit = build_fairness_audit(sources, common_curves, common_start, common_end)
    summary = build_summary(old_full_curve, common_curves, source_audit)
    yearly = yearly_returns(common_curves)
    drawdowns = build_drawdown_frame(common_curves)

    common_curves.index.name = "Date"
    drawdowns.index.name = "Date"
    common_curves.to_csv(OUTPUT_DIR / "pool_a_comparison_equity_curve.csv")
    yearly.to_csv(OUTPUT_DIR / "pool_a_comparison_yearly_returns.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "pool_a_comparison_summary.csv", index=False)
    drawdowns.to_csv(OUTPUT_DIR / "pool_a_comparison_drawdown.csv")
    source_audit.to_csv(OUTPUT_DIR / "pool_a_comparison_source_audit.csv", index=False)
    fairness_audit.to_csv(OUTPUT_DIR / "pool_a_comparison_fairness_audit.csv", index=False)

    equity_png = OUTPUT_DIR / "pool_a_comparison_equity_curve.png"
    drawdown_png = OUTPUT_DIR / "pool_a_comparison_drawdown_curve.png"
    plot_curves(common_curves, equity_png, "Pool A Champion Comparison - Equity Curve", "Normalized Equity (Base 100)")
    plot_curves(drawdowns, drawdown_png, "Pool A Champion Comparison - Drawdown", "Drawdown (%)")
    chart_validation = pd.DataFrame(
        [
            validate_chart(equity_png, common_curves),
            validate_chart(drawdown_png, drawdowns),
        ]
    )
    chart_validation.to_csv(OUTPUT_DIR / "pool_a_comparison_chart_validation.csv", index=False)
    write_report(source_audit, fairness_audit, summary, yearly, chart_validation, common_start, common_end)

    old = summary[summary["variant"] == "OLD_CHAMPION_COMMON_PERIOD"].iloc[0]
    c466 = summary[summary["variant"] == "C466_COMMON_PERIOD"].iloc[0]
    print("=" * 72)
    print(" Quant Sniper v8 - Pool A Champion Comparison")
    print("=" * 72)
    print(f"Common period       : {common_start.date()} to {common_end.date()}")
    print(f"Old common return   : {old['total_return_pct']:.2f}% | DD {old['max_drawdown_pct']:.2f}%")
    print(f"C466 return         : {c466['total_return_pct']:.2f}% | DD {c466['max_drawdown_pct']:.2f}%")
    if "C466_DEFENSIVE_COMMON_PERIOD" in summary["variant"].values:
        cdef = summary[summary["variant"] == "C466_DEFENSIVE_COMMON_PERIOD"].iloc[0]
        print(f"C466 defensive      : {cdef['total_return_pct']:.2f}% | DD {cdef['max_drawdown_pct']:.2f}%")
    print(f"Report              : {OUTPUT_DIR / 'pool_a_comparison_report.md'}")
    print("=" * 72)


if __name__ == "__main__":
    main()
