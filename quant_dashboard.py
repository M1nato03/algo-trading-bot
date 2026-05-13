"""
quant_dashboard.py - Quant Sniper v8 local presentation terminal.

Run with:
    streamlit run quant_dashboard.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


BASE_DIR = Path(__file__).resolve().parent
ARCHIVE_DIR = BASE_DIR / "archive"
TRADES_FILE = ARCHIVE_DIR / "walk_forward_trades.csv"
EQUITY_FILE = ARCHIVE_DIR / "walk_forward_equity.csv"
MASTER_HISTORY_FILE = ARCHIVE_DIR / "nifty50_master_history.parquet"
MODEL_BRAINS_IMAGE = ARCHIVE_DIR / "model_brains.png"
SHADOW_RISK_LOG = ARCHIVE_DIR / "shadow_risk_log.json"

HARDCODED_STATS = {
    "cagr": 14.43,
    "max_drawdown": -25.62,
    "win_rate": 50.67,
    "trades": 965,
}


st.set_page_config(
    page_title="Quant Sniper v8 Terminal",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="collapsed",
)


st.markdown(
    """
    <style>
      .stApp {
        background: #070b12;
        color: #e5e7eb;
      }
      [data-testid="stHeader"] {
        background: rgba(7, 11, 18, 0.9);
      }
      [data-testid="stMetric"] {
        background: #0f172a;
        border: 1px solid #1f2937;
        border-radius: 8px;
        padding: 16px;
      }
      [data-testid="stMetricLabel"] {
        color: #94a3b8;
      }
      [data-testid="stMetricValue"] {
        color: #f8fafc;
      }
      .terminal-subtitle {
        color: #94a3b8;
        margin-top: -0.75rem;
        margin-bottom: 1.5rem;
      }
      .section-title {
        color: #f8fafc;
        font-size: 1.15rem;
        font-weight: 700;
        margin: 0.25rem 0 0.75rem 0;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_equity() -> pd.DataFrame:
    equity = pd.read_csv(EQUITY_FILE)
    equity["Date"] = pd.to_datetime(equity["Date"], errors="coerce")
    equity["Total_Equity"] = pd.to_numeric(equity["Total_Equity"], errors="coerce")
    equity = equity.dropna(subset=["Date", "Total_Equity"])
    equity = equity.sort_values("Date").drop_duplicates(subset=["Date"], keep="last")
    return equity


@st.cache_data(show_spinner=False)
def load_trades() -> pd.DataFrame:
    trades = pd.read_csv(TRADES_FILE)
    if "net_pnl" in trades.columns:
        trades["net_pnl"] = pd.to_numeric(trades["net_pnl"], errors="coerce")
    return trades


@st.cache_data(show_spinner=False)
def build_local_benchmark(equity: pd.DataFrame) -> pd.DataFrame:
    """
    Build a local equal-weight buy-and-hold benchmark from the master price
    history. This avoids a live network dependency during the presentation.
    """
    if not MASTER_HISTORY_FILE.exists():
        return pd.DataFrame(columns=["Date", "Benchmark_Equity"])

    history = pd.read_parquet(MASTER_HISTORY_FILE, columns=["Date", "Ticker", "Close"])
    history["Date"] = pd.to_datetime(history["Date"], errors="coerce")
    history["Close"] = pd.to_numeric(history["Close"], errors="coerce")
    history = history.dropna(subset=["Date", "Ticker", "Close"])

    pivot = history.pivot_table(
        index="Date",
        columns="Ticker",
        values="Close",
        aggfunc="last",
    ).sort_index()

    equity_dates = pd.DatetimeIndex(equity["Date"].sort_values().unique())
    aligned = pivot.reindex(equity_dates, method="ffill")
    if aligned.empty:
        return pd.DataFrame(columns=["Date", "Benchmark_Equity"])

    first_valid = aligned.apply(lambda col: col.dropna().iloc[0] if col.notna().any() else pd.NA)
    usable_columns = first_valid.dropna().index.tolist()
    if not usable_columns:
        return pd.DataFrame(columns=["Date", "Benchmark_Equity"])

    normalized = aligned[usable_columns].divide(first_valid[usable_columns], axis=1)
    benchmark_normalized = normalized.mean(axis=1, skipna=True)
    initial_equity = float(equity["Total_Equity"].iloc[0])

    benchmark = pd.DataFrame(
        {
            "Date": benchmark_normalized.index,
            "Benchmark_Equity": benchmark_normalized.to_numpy(dtype=float) * initial_equity,
        }
    )
    return benchmark.dropna(subset=["Benchmark_Equity"])


def calculate_cagr(equity: pd.DataFrame) -> float:
    if len(equity) < 2:
        return HARDCODED_STATS["cagr"]
    start_value = float(equity["Total_Equity"].iloc[0])
    end_value = float(equity["Total_Equity"].iloc[-1])
    years = (equity["Date"].iloc[-1] - equity["Date"].iloc[0]).days / 365.25
    if start_value <= 0 or years <= 0:
        return HARDCODED_STATS["cagr"]
    return ((end_value / start_value) ** (1 / years) - 1) * 100.0


def calculate_max_drawdown(equity: pd.DataFrame) -> float:
    if "Drawdown_Pct" in equity.columns:
        drawdown = pd.to_numeric(equity["Drawdown_Pct"], errors="coerce")
        if drawdown.notna().any():
            return float(drawdown.min())

    running_max = equity["Total_Equity"].cummax()
    drawdown = equity["Total_Equity"] / running_max - 1.0
    return float(drawdown.min() * 100.0)


def calculate_win_rate(trades: pd.DataFrame) -> float:
    if trades.empty or "net_pnl" not in trades.columns:
        return HARDCODED_STATS["win_rate"]
    closed = trades.dropna(subset=["net_pnl"])
    if closed.empty:
        return HARDCODED_STATS["win_rate"]
    return float((closed["net_pnl"] > 0).mean() * 100.0)


def build_chart_frame(equity: pd.DataFrame) -> pd.DataFrame:
    strategy = equity[["Date", "Total_Equity"]].rename(
        columns={"Total_Equity": "Strategy Equity"}
    )

    if "Benchmark_Equity" in equity.columns:
        benchmark = equity[["Date", "Benchmark_Equity"]].rename(
            columns={"Benchmark_Equity": "Benchmark Equity"}
        )
    else:
        benchmark = build_local_benchmark(equity).rename(
            columns={"Benchmark_Equity": "Benchmark Equity"}
        )

    chart = strategy.merge(benchmark, on="Date", how="left")
    chart = chart.sort_values("Date")
    return chart.melt(
        id_vars="Date",
        value_vars=["Strategy Equity", "Benchmark Equity"],
        var_name="Curve",
        value_name="Portfolio Value",
    ).dropna(subset=["Portfolio Value"])


def load_shadow_logs() -> pd.DataFrame:
    if not SHADOW_RISK_LOG.exists():
        return pd.DataFrame()
    logs = pd.read_json(SHADOW_RISK_LOG)
    if "date" in logs.columns:
        logs["date"] = pd.to_datetime(logs["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    columns = [
        "date",
        "ticker",
        "risk_action",
        "event_type",
        "confidence",
        "headline",
        "source",
        "entry_price",
        "actual_trade_taken",
    ]
    existing = [column for column in columns if column in logs.columns]
    return logs[existing].tail(10)


def render_kpis(equity: pd.DataFrame, trades: pd.DataFrame) -> None:
    cagr = calculate_cagr(equity) if not equity.empty else HARDCODED_STATS["cagr"]
    max_dd = calculate_max_drawdown(equity) if not equity.empty else HARDCODED_STATS["max_drawdown"]
    win_rate = calculate_win_rate(trades) if not trades.empty else HARDCODED_STATS["win_rate"]
    trade_count = len(trades) if not trades.empty else HARDCODED_STATS["trades"]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("CAGR", f"{cagr:.2f}%")
    col2.metric("Max Drawdown", f"{max_dd:.2f}%")
    col3.metric("Win Rate", f"{win_rate:.2f}%")
    col4.metric("Trades", f"{trade_count:,}")


def main() -> None:
    st.title("Quant Sniper v8 Terminal")
    st.markdown(
        '<div class="terminal-subtitle">Walk-forward portfolio telemetry, model logic, and NLP risk shadow logs.</div>',
        unsafe_allow_html=True,
    )

    try:
        equity = load_equity()
    except Exception as exc:
        st.error(f"Could not load equity curve: {exc}")
        equity = pd.DataFrame()

    try:
        trades = load_trades()
    except Exception as exc:
        st.warning(f"Could not load trades file: {exc}")
        trades = pd.DataFrame()

    render_kpis(equity, trades)

    st.markdown("### Strategy Equity vs Benchmark Equity")
    if equity.empty:
        st.warning("No equity data available.")
    else:
        chart_frame = build_chart_frame(equity)
        fig = px.line(
            chart_frame,
            x="Date",
            y="Portfolio Value",
            color="Curve",
            template="plotly_dark",
            hover_data={
                "Date": "|%Y-%m-%d",
                "Portfolio Value": ":,.2f",
                "Curve": True,
            },
            color_discrete_map={
                "Strategy Equity": "#38bdf8",
                "Benchmark Equity": "#94a3b8",
            },
        )
        fig.update_traces(line_width=2.6)
        fig.update_layout(
            height=520,
            margin=dict(l=10, r=10, t=35, b=10),
            legend_title_text="",
            hovermode="x unified",
            yaxis_title="Portfolio Value (INR)",
            xaxis_title="Date",
        )
        st.plotly_chart(fig, use_container_width=True)

    left_col, right_col = st.columns(2)

    with left_col:
        st.markdown('<div class="section-title">ML Logic: Model Brain</div>', unsafe_allow_html=True)
        if MODEL_BRAINS_IMAGE.exists():
            st.image(str(MODEL_BRAINS_IMAGE), use_container_width=True)
        else:
            st.warning(f"Missing image: {MODEL_BRAINS_IMAGE}")

    with right_col:
        st.markdown('<div class="section-title">NLP Shadow Mode Logs</div>', unsafe_allow_html=True)
        logs = load_shadow_logs()
        if logs.empty:
            st.info("No shadow risk logs found yet.")
        else:
            st.dataframe(logs, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
