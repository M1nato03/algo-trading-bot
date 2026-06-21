"""
dashboard_v2.py — Quant Sniper Dynamic v8  ·  Bloomberg Terminal UI
═══════════════════════════════════════════════════════════════════════
Complete redesign: 5-section professional trading terminal dashboard.

Run:
    streamlit run dashboard_v2.py --server.port 8501

Reads:  paper_trades.json, dip_buyer_status.json, dip_buyer_trades.json,
        fear_greed.json, master_regime.json, sentiment_scores.json,
        news_cache.json, manipulation_blacklist.json, market_notes.json,
        portfolio_summary.json

Author: Jenil (IITRAM) — Quant Sniper Algo Trading Portfolio
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta, date

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import streamlit as st
import pytz
try:
    import yfinance as yf
except Exception:
    yf = None

from runtime_utils import configure_utf8, safe_load_json, safe_write_json
from pool_a_trade_sheet_safety import diagnostic_block_reason, is_diagnostic_trade_sheet
try:
    from research.benchmark_governance import (
        BENCHMARK_POLICY_VERSION,
        actionable_dashboard_orders_from_trade_sheet,
        benchmark_policy_metadata,
        dashboard_governance_snapshot,
    )
except Exception:
    BENCHMARK_POLICY_VERSION = "BENCHMARK_GOVERNANCE_UNAVAILABLE"

    def actionable_dashboard_orders_from_trade_sheet(payload):
        return []

    def benchmark_policy_metadata(checklist=None, old_pool_a_stress_summary=None):
        return {
            "benchmark_policy_version": BENCHMARK_POLICY_VERSION,
            "data_integrity_promotable": False,
        }

    def dashboard_governance_snapshot(checklist=None, old_pool_a_stress_summary=None, pool_b_stress_summary=None):
        return {
            "benchmark_policy_version": BENCHMARK_POLICY_VERSION,
            "old_pool_a_dashboard_label": "DATA_INTEGRITY_UNKNOWN | RESEARCH_ONLY_NOT_PROMOTABLE",
            "pool_b_dashboard_label": "DATA_INTEGRITY_UNKNOWN | RESEARCH_ONLY_NOT_PROMOTABLE",
            "all_major_modules_promotable": False,
            "required_benchmark_set": ["NIFTY", "RAW_OLD_POOL_A", "HAIRCUT_OLD_POOL_A"],
        }
try:
    from research.data_freshness_guard import NOT_PROMOTABLE_DUE_TO_STALE_DATA, standard_freshness_result
except Exception:
    NOT_PROMOTABLE_DUE_TO_STALE_DATA = "NOT_PROMOTABLE_DUE_TO_STALE_DATA"
    standard_freshness_result = None
try:
    from research.pool_b_runtime_dashboard_reconciliation import (
        DERIVED_CACHE_RESET_REASON,
        MTM_UNAVAILABLE,
        POSITION_DATA_INCOMPLETE,
        SOURCE_LABEL as POOL_B_RECONSTRUCTED_SOURCE,
        load_pool_b_runtime_view,
        reconcile_pool_b_dashboard_status,
    )
except Exception:
    DERIVED_CACHE_RESET_REASON = "POOL_B_DERIVED_CACHE_MISSING_OR_RESET"
    MTM_UNAVAILABLE = "MTM_UNAVAILABLE"
    POSITION_DATA_INCOMPLETE = "POSITION_DATA_INCOMPLETE"
    POOL_B_RECONSTRUCTED_SOURCE = "RECONSTRUCTED_FROM_DIP_BUYER_TRADES"

    def reconcile_pool_b_dashboard_status(trades_state, status_state):
        return status_state if isinstance(status_state, dict) else {}, {
            "used_fallback": False,
            "reason_code": "POOL_B_RECONCILIATION_UNAVAILABLE",
            "source": "DIP_BUYER_STATUS_JSON",
            "mtm_status": "UNKNOWN",
        }

    def load_pool_b_runtime_view(trades_state, status_state):
        status, reconciliation = reconcile_pool_b_dashboard_status(trades_state, status_state)
        return {
            "status": status,
            "positions": status.get("positions", []) if isinstance(status, dict) else [],
            "slots": status.get("slots", []) if isinstance(status, dict) else [],
            "reconciliation": reconciliation,
            "source": reconciliation.get("source", "DIP_BUYER_STATUS_JSON"),
            "warnings": status.get("warnings", []) if isinstance(status, dict) else [],
        }

configure_utf8()

# ─── Load .env (GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, etc.) ────────────────
try:
    from dotenv import load_dotenv
    _env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    load_dotenv(dotenv_path=_env_path)
except ImportError:
    pass

# ─── Paths ──────────────────────────────────────────────────────────────────
BASE = os.path.dirname(os.path.abspath(__file__))
IST = pytz.timezone("Asia/Kolkata")

# ─── Page Config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Quant Sniper Dynamic v8",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ═══════════════════════════════════════════════════════════════════════════════
# CSS — DARK TERMINAL THEME (Bloomberg + TradingView inspired)
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600;700&family=Inter:wght@300;400;500;600;700;800;900&display=swap');

/* ── Global ─────────────────────────────────────────────── */
.stApp {
    background: #0D1117 !important;
    color: #C9D1D9 !important;
    font-family: 'Inter', sans-serif;
}
section[data-testid="stSidebar"] {
    background: #0D1117 !important;
    border-right: 1px solid #21262D;
}
section[data-testid="stSidebar"] .stMarkdown,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] span {
    color: #8B949E !important;
}
header { visibility: hidden !important; }
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
.block-container { padding-top: 1rem !important; max-width: 100% !important; }

/* ── Tabs ────────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    gap: 0px;
    background: #161B22;
    border-radius: 8px;
    padding: 4px;
    border: 1px solid #21262D;
}
.stTabs [data-baseweb="tab"] {
    background: transparent;
    color: #8B949E;
    border-radius: 6px;
    padding: 8px 20px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.82rem;
    font-weight: 500;
}
.stTabs [aria-selected="true"] {
    background: #21262D !important;
    color: #58A6FF !important;
    border: none;
}

/* ── Metric Cards ─────────────────────────────────────── */
.card {
    background: #161B22;
    border: 1px solid #21262D;
    border-radius: 12px;
    padding: 20px 24px;
}
.card-label {
    font-family: 'Inter', sans-serif;
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    color: #484F58;
    margin-bottom: 6px;
}
.card-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.6rem;
    font-weight: 700;
    line-height: 1.2;
}
.card-sub {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    color: #8B949E;
    margin-top: 6px;
}
.green  { color: #3FB950; }
.red    { color: #F85149; }
.blue   { color: #58A6FF; }
.orange { color: #D29922; }
.cyan   { color: #56D4DD; }
.white  { color: #E6EDF3; }
.muted  { color: #484F58; }

/* ── Header Bar ───────────────────────────────────────── */
.header-bar {
    background: linear-gradient(135deg, #161B22 0%, #0D1117 100%);
    border: 1px solid #21262D;
    border-radius: 12px;
    padding: 16px 28px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 16px;
    margin-bottom: 20px;
}
.header-title {
    font-family: 'Inter', sans-serif;
    font-size: 1.3rem;
    font-weight: 800;
    letter-spacing: -0.5px;
    background: linear-gradient(90deg, #58A6FF, #56D4DD);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.header-item {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.82rem;
}
.badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 0.72rem;
    font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
    letter-spacing: 0.5px;
}
.badge-bull { background: rgba(63,185,80,0.15); color: #3FB950; border: 1px solid rgba(63,185,80,0.3); }
.badge-bear { background: rgba(248,81,73,0.15); color: #F85149; border: 1px solid rgba(248,81,73,0.3); }
.badge-open { background: rgba(63,185,80,0.15); color: #3FB950; }
.badge-closed { background: rgba(139,148,158,0.15); color: #8B949E; }

/* ── Section Title ────────────────────────────────────── */
.section-title {
    font-family: 'Inter', sans-serif;
    font-size: 0.85rem;
    font-weight: 700;
    color: #58A6FF;
    text-transform: uppercase;
    letter-spacing: 2px;
    margin: 28px 0 14px 0;
    padding-bottom: 8px;
    border-bottom: 1px solid #21262D;
}

/* ── Data Tables ──────────────────────────────────────── */
.styled-table {
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
}
.styled-table th {
    background: #21262D;
    color: #8B949E;
    padding: 10px 14px;
    text-align: left;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 1px;
    font-size: 0.7rem;
    border-bottom: 1px solid #30363D;
}
.styled-table th:first-child { border-radius: 8px 0 0 0; }
.styled-table th:last-child  { border-radius: 0 8px 0 0; }
.styled-table td {
    padding: 10px 14px;
    border-bottom: 1px solid #161B22;
    color: #C9D1D9;
}
.styled-table tr:hover td {
    background: rgba(88,166,255,0.04);
}

/* ── Gauge ────────────────────────────────────────────── */
.gauge-container {
    text-align: center;
    padding: 20px;
}

/* ── Footer ───────────────────────────────────────────── */
.footer {
    text-align: center;
    padding: 20px;
    margin-top: 40px;
    border-top: 1px solid #21262D;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    color: #484F58;
}

/* ── Override Streamlit defaults ──────────────────────── */
div[data-testid="stExpander"] { border: 1px solid #21262D !important; border-radius: 8px; }
div[data-testid="stMetricValue"] > div { color: #E6EDF3 !important; font-family: 'JetBrains Mono', monospace !important; }
div[data-testid="stMetricLabel"] > div > div > p { color: #8B949E !important; font-size: 0.75rem !important; }
.stTextArea textarea { background: #0D1117 !important; color: #C9D1D9 !important; border-color: #30363D !important; font-family: 'JetBrains Mono', monospace !important; }
.stButton > button { background: #21262D !important; color: #C9D1D9 !important; border: 1px solid #30363D !important; border-radius: 6px; font-family: 'JetBrains Mono', monospace; }
.stButton > button:hover { background: #30363D !important; border-color: #58A6FF !important; color: #58A6FF !important; }
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# DATA LOADING HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def load_json(path):
    """Safe JSON loader — returns empty dict on any failure."""
    return safe_load_json(path, {}, create_if_missing=False)


def save_json(path, data):
    """Atomic JSON writer."""
    safe_write_json(path, data)


def fmt_inr(val):
    """Format number in Indian ₹ style: ₹12,34,567"""
    try:
        val = float(val)
    except (TypeError, ValueError):
        return "₹0"
    sign = "-" if val < 0 else ""
    val = abs(val)
    s = f"{val:,.2f}"
    parts = s.split(".")
    int_part = parts[0].replace(",", "")
    dec_part = parts[1] if len(parts) > 1 else "00"
    # Indian grouping: last 3 digits, then groups of 2
    if len(int_part) <= 3:
        formatted = int_part
    else:
        last3 = int_part[-3:]
        remaining = int_part[:-3]
        groups = []
        while remaining:
            groups.insert(0, remaining[-2:])
            remaining = remaining[:-2]
        formatted = ",".join(groups) + "," + last3
    return f"{sign}₹{formatted}.{dec_part}"


def fmt_pct(val, sign=True):
    """Format percentage."""
    try:
        val = float(val)
    except (TypeError, ValueError):
        return "0.00%"
    prefix = "+" if val > 0 and sign else ""
    return f"{prefix}{val:.2f}%"


def get_file_age_str(filepath):
    """Return human-readable age of a file."""
    if not os.path.exists(filepath):
        return "Not found", 999
    mtime = os.path.getmtime(filepath)
    age = datetime.now() - datetime.fromtimestamp(mtime)
    days = age.days
    hours = age.seconds // 3600
    if days > 0:
        return f"{days}d {hours}h ago", days
    elif hours > 0:
        return f"{hours}h ago", 0
    else:
        mins = age.seconds // 60
        return f"{mins}m ago", 0


def safe_float(value, default=0.0):
    """Convert values from JSON payloads without letting bad data poison charts."""
    try:
        if value is None:
            return default
        value = float(value)
        if np.isnan(value):
            return default
        return value
    except (TypeError, ValueError):
        return default


def upsert_equity_snapshot(path, snapshot):
    """Persist one marked-to-market portfolio equity snapshot per trading date."""
    data = load_json(path)
    snapshots = data.get("snapshots", []) if isinstance(data, dict) else []
    by_date = {
        row.get("date"): row
        for row in snapshots
        if isinstance(row, dict) and row.get("date")
    }
    by_date[snapshot["date"]] = snapshot
    ordered = [by_date[d] for d in sorted(by_date)]
    save_json(path, {"snapshots": ordered, "last_updated": snapshot.get("generated_at")})
    return ordered


def merge_equity_snapshot_rows(snapshots, snapshot):
    """Merge today's live dashboard snapshot into an in-memory snapshot list."""
    by_date = {
        str(row.get("date")): row
        for row in snapshots
        if isinstance(row, dict) and row.get("date")
    }
    if isinstance(snapshot, dict) and snapshot.get("date"):
        by_date[str(snapshot["date"])] = snapshot
    return [by_date[d] for d in sorted(by_date)]


def normalize_dashboard_ticker(symbol=None, ticker=None):
    """Convert local symbols into Yahoo Finance tickers for dashboard valuation."""
    raw = str(ticker or symbol or "").strip().upper()
    if not raw:
        return ""
    return raw if "." in raw else f"{raw}.NS"


def _trade_price(trade, action):
    if action == "SELL":
        return safe_float(
            trade.get("exit_price")
            or trade.get("price")
            or trade.get("current_price")
            or trade.get("avg_entry")
            or trade.get("entry_price")
        )
    return safe_float(
        trade.get("entry_price")
        or trade.get("avg_entry")
        or trade.get("price")
        or trade.get("current_price")
    )


def _position_shares(position):
    return int(safe_float(position.get("total_shares", position.get("shares", 0))))


def _position_fallback_price(position):
    return safe_float(
        position.get("current_price")
        or position.get("avg_entry")
        or position.get("entry_price")
    )


@st.cache_data(ttl=1800, show_spinner=False)
def dashboard_daily_closes(ticker, start_date, end_date):
    """Daily adjusted closes for mark-to-market equity curves."""
    if yf is None or not ticker:
        return pd.Series(dtype=float)

    try:
        start_dt = pd.to_datetime(start_date).date() - timedelta(days=7)
        end_dt = pd.to_datetime(end_date).date() + timedelta(days=1)
    except Exception:
        return pd.Series(dtype=float)

    try:
        df = yf.download(
            ticker,
            start=start_dt.isoformat(),
            end=end_dt.isoformat(),
            interval="1d",
            auto_adjust=True,
            progress=False,
        )
    except Exception:
        return pd.Series(dtype=float)

    if df is None or df.empty or "Close" not in df.columns:
        return pd.Series(dtype=float)

    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close = pd.to_numeric(close, errors="coerce").dropna()
    if close.empty:
        return pd.Series(dtype=float)

    idx = pd.to_datetime(close.index, errors="coerce")
    try:
        idx = idx.tz_localize(None)
    except (TypeError, AttributeError):
        try:
            idx = idx.tz_convert(None)
        except (TypeError, AttributeError):
            pass
    series = pd.Series(close.values, index=pd.to_datetime(idx).normalize())
    return series.groupby(level=0).last().sort_index()


def _price_on_or_before(series, day, fallback):
    if series is None or series.empty:
        return fallback
    try:
        eligible = series.loc[series.index <= day]
    except Exception:
        return fallback
    if eligible.empty:
        return fallback
    price = safe_float(eligible.iloc[-1])
    return price if price > 0 else fallback


def build_mtm_equity_curve(starting_capital, trades, current_positions, current_equity, as_of_date):
    """
    Reconstruct daily equity from the trade ledger for the portfolio chart.
    Saved dashboard snapshots are only a fallback when this curve cannot be built.
    """
    as_of = pd.to_datetime(as_of_date, errors="coerce")
    if pd.isna(as_of):
        as_of = pd.to_datetime(now_ist.date())
    as_of = as_of.normalize()

    txs = []
    tickers = set()
    fallback_prices = {}

    for order, trade in enumerate(trades or []):
        action = str(trade.get("action", "")).upper()
        if action not in {"BUY", "SELL"}:
            continue
        trade_date = pd.to_datetime(trade.get("date"), errors="coerce")
        if pd.isna(trade_date):
            continue
        ticker = normalize_dashboard_ticker(trade.get("symbol"), trade.get("ticker"))
        shares = int(safe_float(trade.get("shares", trade.get("total_shares", 0))))
        price = _trade_price(trade, action)
        if not ticker or shares <= 0 or price <= 0:
            continue
        cost = safe_float(trade.get("cost_incl_comm"))
        if cost <= 0 and action == "BUY":
            cost = shares * price
        txs.append({
            "date": trade_date.normalize(),
            "order": order,
            "action": action,
            "ticker": ticker,
            "shares": shares,
            "price": price,
            "cost": cost,
        })
        tickers.add(ticker)
        fallback_prices[ticker] = price

    if isinstance(current_positions, dict):
        for key, pos in current_positions.items():
            if not isinstance(pos, dict):
                continue
            ticker = normalize_dashboard_ticker(key, pos.get("ticker"))
            if ticker:
                tickers.add(ticker)
                fallback_prices[ticker] = _position_fallback_price(pos) or fallback_prices.get(ticker, 0)

    live_equity = safe_float(current_equity)
    if not txs and live_equity > 0:
        return pd.Series({as_of: live_equity})
    if not txs:
        return pd.Series(dtype=float)

    txs = sorted(txs, key=lambda item: (item["date"], item["order"]))
    start = min(item["date"] for item in txs)
    all_dates = pd.date_range(start=start, end=as_of, freq="D")
    if all_dates.empty:
        return pd.Series(dtype=float)

    price_map = {
        ticker: dashboard_daily_closes(ticker, start.date().isoformat(), as_of.date().isoformat())
        for ticker in tickers
    }
    by_date = {}
    for tx in txs:
        by_date.setdefault(tx["date"], []).append(tx)

    cash = safe_float(starting_capital)
    holdings = {}
    values = {}

    for day in all_dates:
        for tx in by_date.get(day.normalize(), []):
            ticker = tx["ticker"]
            shares = tx["shares"]
            if tx["action"] == "BUY":
                cash -= tx["cost"] if tx["cost"] > 0 else shares * tx["price"]
                held = holdings.setdefault(ticker, {"shares": 0, "fallback": tx["price"]})
                held["shares"] += shares
                held["fallback"] = tx["price"]
            else:
                cash += shares * tx["price"]
                held = holdings.setdefault(ticker, {"shares": 0, "fallback": tx["price"]})
                held["shares"] = max(0, held["shares"] - shares)
                held["fallback"] = tx["price"]

        mtm = 0.0
        for ticker, held in list(holdings.items()):
            shares = int(held.get("shares", 0))
            if shares <= 0:
                continue
            fallback = safe_float(held.get("fallback")) or fallback_prices.get(ticker, 0)
            px = _price_on_or_before(price_map.get(ticker), day.normalize(), fallback)
            mtm += shares * px

        values[day.normalize()] = round(cash + mtm, 2)

    curve = pd.Series(values).sort_index()
    if live_equity > 0:
        curve.loc[as_of] = round(live_equity, 2)
        curve = curve.sort_index().groupby(level=0).last()
    return curve


def combine_equity_curves(pool_a_curve, pool_b_curve, live_total_equity, as_of_date):
    curves = [
        (pool_a_curve, pool_a_start),
        (pool_b_curve, pool_b_start),
    ]
    valid = [curve for curve, _ in curves if isinstance(curve, pd.Series) and not curve.empty]
    if not valid:
        live_total = safe_float(live_total_equity)
        if live_total > 0:
            as_of = pd.to_datetime(as_of_date, errors="coerce")
            as_of = as_of.normalize() if pd.notna(as_of) else pd.to_datetime(now_ist.date())
            return pd.Series({as_of: live_total})
        return pd.Series(dtype=float)

    as_of = pd.to_datetime(as_of_date, errors="coerce")
    if pd.isna(as_of):
        as_of = max(curve.index.max() for curve in valid)
    as_of = as_of.normalize()

    start = min(curve.index.min() for curve in valid)
    end = max(as_of, max(curve.index.max() for curve in valid))
    all_dates = pd.date_range(start=start, end=end, freq="D")
    total = pd.Series(0.0, index=all_dates)

    for curve, start_value in curves:
        if isinstance(curve, pd.Series) and not curve.empty:
            total += curve.reindex(all_dates).ffill().fillna(start_value)
        else:
            total += safe_float(start_value)

    live_total = safe_float(live_total_equity)
    if live_total > 0:
        total.loc[as_of] = round(live_total, 2)
        total = total.sort_index().groupby(level=0).last()
    return total


def _report_name(path):
    """Short display path for dashboard warnings."""
    try:
        return os.path.relpath(path, BASE)
    except Exception:
        return str(path)


def safe_read_csv(path):
    """Read a report CSV without crashing the dashboard."""
    if not os.path.exists(path):
        return pd.DataFrame(), f"Missing report file: {_report_name(path)}"
    try:
        return pd.read_csv(path), None
    except Exception as exc:
        return pd.DataFrame(), f"Could not read {_report_name(path)}: {exc}"


def safe_read_text(path):
    """Read a markdown/text report without crashing the dashboard."""
    if not os.path.exists(path):
        return "", f"Missing report file: {_report_name(path)}"
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(), None
    except Exception as exc:
        return "", f"Could not read {_report_name(path)}: {exc}"


def count_rows_containing(df, columns, patterns):
    """Count rows where any selected column contains one of the patterns."""
    if df is None or df.empty:
        return 0
    selected = [col for col in columns if col in df.columns]
    if not selected:
        selected = list(df.columns)
    if not selected:
        return 0
    combined = df[selected].astype(str).agg(" ".join, axis=1).str.upper()
    pattern = "|".join(patterns)
    return int(combined.str.contains(pattern, regex=True, na=False).sum())


def count_open_shadow_positions(df):
    """Count open research shadow positions while tolerating schema drift."""
    if df is None or df.empty:
        return 0
    if "status" in df.columns:
        return int(df["status"].astype(str).str.upper().eq("OPEN").sum())
    return len(df)


def data_quality_counts(df):
    """Return PASS/WARN/FAIL counts from the data-quality summary report."""
    if df is None or df.empty:
        return 0, 0, 0
    latest = df.iloc[-1]
    if {"pass_count", "warn_count", "fail_count"}.issubset(df.columns):
        return (
            int(safe_float(latest.get("pass_count"))),
            int(safe_float(latest.get("warn_count"))),
            int(safe_float(latest.get("fail_count"))),
        )
    text = df.astype(str).agg(" ".join, axis=1).str.upper()
    return (
        int(text.str.contains("PASS", na=False).sum()),
        int(text.str.contains("WARN", na=False).sum()),
        int(text.str.contains("FAIL", na=False).sum()),
    )


def dashboard_freshness_result(latest_date_value, max_allowed_lag_days=1):
    """Return the shared freshness schema for dashboard-visible status dates."""
    as_of = datetime.now(IST).date().isoformat()
    if standard_freshness_result is not None:
        return standard_freshness_result(
            latest_date_value,
            as_of,
            max_allowed_lag_days=max_allowed_lag_days,
        )
    return {
        "freshness_status": "UNKNOWN",
        "latest_data_date": str(latest_date_value or ""),
        "as_of_date": as_of,
        "max_allowed_lag_days": max_allowed_lag_days,
        "is_trading_day_assumed": datetime.now(IST).weekday() < 5,
        "promotable": False,
        "reason_codes": ["PROMOTION_BLOCKED_STALE_DATA", "REPORT_ONLY_NOT_PROMOTABLE"],
    }


def freshness_warning_message(label, result):
    reasons = "|".join(result.get("reason_codes", []))
    return (
        f"{label} freshness is `{result.get('freshness_status', 'UNKNOWN')}` "
        f"(latest={result.get('latest_data_date')}, as_of={result.get('as_of_date')}). "
        f"{NOT_PROMOTABLE_DUE_TO_STALE_DATA}; reason_codes={reasons}"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# LOAD ALL DATA
# ═══════════════════════════════════════════════════════════════════════════════

paper_trades   = load_json(os.path.join(BASE, "paper_trades.json"))
dip_status     = load_json(os.path.join(BASE, "dip_buyer_status.json"))
dip_trades     = load_json(os.path.join(BASE, "dip_buyer_trades.json"))
fear_greed     = load_json(os.path.join(BASE, "fear_greed.json"))
master_regime  = load_json(os.path.join(BASE, "master_regime.json"))
sentiment_data = load_json(os.path.join(BASE, "sentiment_scores.json"))
news_cache     = load_json(os.path.join(BASE, "news_cache.json"))
blacklist_data = load_json(os.path.join(BASE, "manipulation_blacklist.json"))
market_notes   = load_json(os.path.join(BASE, "market_notes.json"))
portfolio_sum  = load_json(os.path.join(BASE, "portfolio_summary.json"))
pool_a_ai_sheet = load_json(os.path.join(BASE, "archive", "pool_a_daily_trade_sheet.json"))
pool_a_shadow_state = load_json(os.path.join(BASE, "paper_shadow_pool_a_trades.json"))
pool_a_shadow_perf_df, pool_a_shadow_perf_err = safe_read_csv(
    os.path.join(BASE, "reports", "pool_a_activation", "pool_a_shadow_candidate_performance.csv")
)
pool_a_shadow_vs_df, pool_a_shadow_vs_err = safe_read_csv(
    os.path.join(BASE, "reports", "pool_a_activation", "pool_a_shadow_vs_defensive_daily.csv")
)
pool_a_shadow_report_text, pool_a_shadow_report_err = safe_read_text(
    os.path.join(BASE, "reports", "pool_a_activation", "pool_a_shadow_daily_tracker_report.md")
)
hmm_current_posture_df, hmm_current_posture_err = safe_read_csv(
    os.path.join(BASE, "reports", "hmm_regime", "hmm_current_posture.csv")
)
hmm_recovery_readiness_df, hmm_recovery_readiness_err = safe_read_csv(
    os.path.join(BASE, "reports", "hmm_regime", "hmm_recovery_state_readiness.csv")
)
hmm_validation_report = load_json(os.path.join(BASE, "reports", "hmm", "hmm_regime_detector_validation_report.json"))
v08_shadow_history_df, v08_shadow_history_err = safe_read_csv(
    os.path.join(BASE, "reports", "v0_8_simple_core_shadow", "v0_8_simple_core_shadow_history.csv")
)
v08_shadow_vs_actual_history_df, v08_shadow_vs_actual_history_err = safe_read_csv(
    os.path.join(BASE, "reports", "v0_8_simple_core_shadow", "v0_8_simple_core_shadow_vs_actual_history.csv")
)
v08_shadow_allocation_df, v08_shadow_allocation_err = safe_read_csv(
    os.path.join(BASE, "reports", "v0_8_simple_core_shadow", "v0_8_simple_core_shadow_allocation.csv")
)
v08_shadow_report_text, v08_shadow_report_err = safe_read_text(
    os.path.join(BASE, "reports", "v0_8_simple_core_shadow", "v0_8_simple_core_shadow_report.md")
)
v08_shadow_decision_path = os.path.join(BASE, "reports", "v0_8_simple_core_shadow", "v0_8_simple_core_shadow_decision.json")
v08_shadow_decision = load_json(v08_shadow_decision_path)
dashboard_integrity_checklist_df, dashboard_integrity_checklist_err = safe_read_csv(
    os.path.join(BASE, "reports", "data_integrity", "data_integrity_promotion_checklist.csv")
)
dashboard_old_pool_a_stress_df, dashboard_old_pool_a_stress_err = safe_read_csv(
    os.path.join(BASE, "reports", "data_integrity", "old_pool_a_survivorship_pit_stress_summary.csv")
)
dashboard_pool_b_stress_df, dashboard_pool_b_stress_err = safe_read_csv(
    os.path.join(BASE, "reports", "pool_b_certification", "pool_b_survivorship_pit_stress_summary.csv")
)
dashboard_governance = dashboard_governance_snapshot(
    dashboard_integrity_checklist_df,
    dashboard_old_pool_a_stress_df,
    dashboard_pool_b_stress_df,
)
dashboard_benchmark_policy = benchmark_policy_metadata(
    dashboard_integrity_checklist_df,
    dashboard_old_pool_a_stress_df,
)

# Strategy Arena Registry Panel inputs (read-only research reports).
ARENA_REGISTRY_DIR = os.path.join(
    BASE, "reports", "strategy_arena", "candidate_registry_expansion"
)
arena_registry_df, arena_registry_err = safe_read_csv(
    os.path.join(ARENA_REGISTRY_DIR, "arena_candidate_registry_expanded.csv")
)
arena_family_taxonomy_df, arena_family_taxonomy_err = safe_read_csv(
    os.path.join(ARENA_REGISTRY_DIR, "arena_candidate_family_taxonomy.csv")
)
arena_readiness_matrix_df, arena_readiness_matrix_err = safe_read_csv(
    os.path.join(ARENA_REGISTRY_DIR, "arena_candidate_readiness_matrix.csv")
)
arena_adapter_backlog_df, arena_adapter_backlog_err = safe_read_csv(
    os.path.join(ARENA_REGISTRY_DIR, "arena_candidate_adapter_backlog.csv")
)
arena_governance_blockers_df, arena_governance_blockers_err = safe_read_csv(
    os.path.join(ARENA_REGISTRY_DIR, "arena_candidate_governance_blockers.csv")
)
arena_priority_queue_df, arena_priority_queue_err = safe_read_csv(
    os.path.join(ARENA_REGISTRY_DIR, "arena_candidate_priority_queue.csv")
)
arena_registry_readiness_df, arena_registry_readiness_err = safe_read_csv(
    os.path.join(ARENA_REGISTRY_DIR, "arena_candidate_registry_readiness.csv")
)

# PA52 Prospective OOS Monitor inputs (read-only research reports).
PA52_PROSPECTIVE_OOS_DIR = os.path.join(
    BASE,
    "reports",
    "strategy_arena",
    "price_action_breakout_52w_prospective_oos_monitor",
)
pa52_prospective_readiness_df, pa52_prospective_readiness_err = safe_read_csv(
    os.path.join(PA52_PROSPECTIVE_OOS_DIR, "pa52_prospective_oos_monitor_readiness.csv")
)
pa52_prospective_sample_df, pa52_prospective_sample_err = safe_read_csv(
    os.path.join(PA52_PROSPECTIVE_OOS_DIR, "pa52_prospective_oos_sample_status.csv")
)
pa52_prospective_primary_df, pa52_prospective_primary_err = safe_read_csv(
    os.path.join(
        PA52_PROSPECTIVE_OOS_DIR,
        "pa52_prospective_oos_primary_candidate_tracking.csv",
    )
)
pa52_prospective_router_c_df, pa52_prospective_router_c_err = safe_read_csv(
    os.path.join(PA52_PROSPECTIVE_OOS_DIR, "pa52_prospective_oos_router_c_tracking.csv")
)
pa52_prospective_thresholds_df, pa52_prospective_thresholds_err = safe_read_csv(
    os.path.join(PA52_PROSPECTIVE_OOS_DIR, "pa52_prospective_oos_decision_thresholds.csv")
)
EQUITY_HISTORY_FILE = os.path.join(BASE, "equity_history.json")
DASHBOARD_WRITE_SNAPSHOT = os.getenv("DASHBOARD_WRITE_SNAPSHOT", "false").strip().lower() == "true"

# Derived values
now_ist = datetime.now(IST)
regime_str = master_regime.get("regime", "BULL")
is_bull = regime_str == "BULL"
nifty_val = master_regime.get("nifty", 0)
sma_val = master_regime.get("sma200", 0)
gap_pct = master_regime.get("gap_pct", 0)
fg_score = fear_greed.get("score", 50)
fg_label = fear_greed.get("label", "Neutral")

# Market hours: 9:15 AM – 3:30 PM IST, Mon–Fri
market_open = now_ist.weekday() < 5 and (
    now_ist.replace(hour=9, minute=15) <= now_ist <= now_ist.replace(hour=15, minute=30)
)


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 1 — HEADER BAR
# ═══════════════════════════════════════════════════════════════════════════════

def _latest_close_from_df(df):
    if df is None or df.empty or "Close" not in df.columns:
        return None
    close = pd.to_numeric(df["Close"], errors="coerce").dropna()
    if close.empty:
        return None
    price = safe_float(close.iloc[-1])
    return price if price > 0 else None


@st.cache_data(ttl=300, show_spinner=False)
def dashboard_live_price(ticker):
    """Fetch a fresh dashboard quote without trusting persisted JSON."""
    if yf is None or not ticker:
        return None

    try:
        yf_ticker = yf.Ticker(ticker)
        fast_info = getattr(yf_ticker, "fast_info", {}) or {}
        for key in ("lastPrice", "last_price", "regularMarketPrice", "regular_market_price"):
            try:
                price = safe_float(fast_info.get(key))
            except Exception:
                price = 0
            if price > 0:
                return price
    except Exception:
        pass

    for interval in ("1m", "2m", "5m", "15m"):
        try:
            df = yf.Ticker(ticker).history(period="1d", interval=interval, auto_adjust=True)
            price = _latest_close_from_df(df)
            if price:
                return price
        except Exception:
            pass

    try:
        df = yf.download(ticker, period="5d", interval="1d", auto_adjust=True, progress=False)
        price = _latest_close_from_df(df)
        if price:
            return price
    except Exception:
        pass

    return None


def _set_slot_price(slot, label_prefix, value):
    for key in list(slot.keys()):
        if str(key).startswith(label_prefix):
            slot[key] = round(value, 2)
            return


def _slot_value_by_prefix(slot, *prefixes, default=None):
    for prefix in prefixes:
        for key, value in slot.items():
            if str(key).startswith(prefix):
                return value
    return default


def _pool_b_slot_numbers(slot):
    entry = safe_float(_slot_value_by_prefix(slot, "Entry", default=0))
    current = safe_float(_slot_value_by_prefix(slot, "Current", default=0))
    shares = int(safe_float(_slot_value_by_prefix(slot, "Shares", default=0)))
    invested = safe_float(_slot_value_by_prefix(slot, "Invested", default=0))
    current_value = safe_float(_slot_value_by_prefix(slot, "Current Value", "Value", default=0))
    pnl = safe_float(_slot_value_by_prefix(slot, "PnL", "P&L", default=0))

    if shares <= 0:
        shares = int(safe_float(slot.get("total_shares", slot.get("shares", 0))))
    if invested <= 0 and entry > 0 and shares > 0:
        invested = entry * shares
    if current_value <= 0 and current > 0 and shares > 0:
        current_value = current * shares
    if pnl == 0 and current_value > 0 and invested > 0:
        pnl = current_value - invested

    return entry, current, shares, invested, current_value, pnl


def apply_pool_b_live_price_overlay(status):
    """
    Overlay fresh quotes on Pool B dashboard data.
    This fixes stale GitHub JSON snapshots without mutating the ledger.
    """
    positions = status.get("positions", [])
    if not positions:
        return status, 0

    refreshed = 0
    mtm_value = 0.0
    positions_by_symbol = {}

    for pos in positions:
        ticker = pos.get("ticker")
        live_price = dashboard_live_price(ticker)
        old_current = safe_float(pos.get("current_price"))
        current = live_price if live_price and live_price > 0 else old_current
        shares = int(safe_float(pos.get("total_shares")))
        invested = safe_float(pos.get("avg_entry")) * shares
        market_value = current * shares
        pnl = market_value - invested
        pnl_pct = (pnl / invested * 100) if invested > 0 else 0

        if live_price and abs(live_price - old_current) >= 0.01:
            refreshed += 1

        pos["current_price"] = round(current, 2)
        pos["market_value"] = round(market_value, 2)
        pos["unrealized_pnl"] = round(pnl, 2)
        pos["unrealized_pnl_pct"] = round(pnl_pct, 2)
        mtm_value += market_value

        symbol = str(pos.get("symbol") or ticker or "").replace(".NS", "").replace(".BO", "")
        positions_by_symbol[symbol.upper()] = pos

    for slot in status.get("slots", []):
        symbol = str(slot.get("Symbol", "")).upper()
        pos = positions_by_symbol.get(symbol)
        if not pos:
            continue
        _set_slot_price(slot, "Entry", safe_float(pos.get("avg_entry")))
        _set_slot_price(slot, "Current", safe_float(pos.get("current_price")))

    cash = safe_float(status.get("cash"))
    start = safe_float(status.get("starting_capital"), 500000)
    status["current_equity"] = round(cash + mtm_value, 2)
    status["total_return_pct"] = round((status["current_equity"] - start) / start * 100, 2) if start else 0
    status["dashboard_price_source"] = "live_yfinance_overlay" if refreshed else "saved_snapshot"
    status["dashboard_price_checked_at"] = now_ist.isoformat()
    return status, refreshed


regime_badge = (
    '<span class="badge badge-bull">🟢 BULL</span>' if is_bull
    else '<span class="badge badge-bear">🔴 BEAR</span>'
)
market_badge = (
    '<span class="badge badge-open">● MARKET OPEN</span>' if market_open
    else '<span class="badge badge-closed">○ MARKET CLOSED</span>'
)
nifty_color = "green" if gap_pct >= 0 else "red"
fg_color = "red" if fg_score < 30 else "green" if fg_score > 60 else "orange"

st.markdown(f"""
<div class="header-bar">
    <div>
        <div class="header-title">🎯 Quant Sniper Dynamic v8</div>
        <div style="font-size:0.7rem;color:#484F58;margin-top:2px;font-family:'JetBrains Mono',monospace;">
            Dual-Pool Algorithmic Trading System
        </div>
    </div>
    <div class="header-item">
        <span style="color:#484F58;">🕐</span>
        <span class="white" style="font-weight:600;">{now_ist.strftime("%d %b %Y  %H:%M IST")}</span>
        {market_badge}
    </div>
    <div class="header-item">
        <span style="color:#484F58;">NIFTY 50</span>
        <span class="{nifty_color}" style="font-weight:700;font-size:1rem;">₹{nifty_val:,.0f}</span>
        <span class="{nifty_color}" style="font-size:0.8rem;">({fmt_pct(gap_pct)} vs SMA)</span>
    </div>
    <div class="header-item">
        <span style="color:#484F58;">F&G</span>
        <span class="{fg_color}" style="font-weight:700;">{fg_score:.0f}/100</span>
        <span style="color:#484F58;font-size:0.75rem;">{fg_label}</span>
    </div>
    <div class="header-item">{regime_badge}</div>
</div>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 2 — PORTFOLIO OVERVIEW (3 cards)
# ═══════════════════════════════════════════════════════════════════════════════

if not dashboard_governance.get("all_major_modules_promotable", False):
    st.warning(
        "Benchmark governance: Old Pool A is a provisional benchmark with survivorship/PIT warnings, "
        "Pool B is WATCH with survivorship/PIT stress warnings, and central data-integrity checks "
        "currently block production-promotion labels."
    )
    st.caption(
        f"Policy={dashboard_governance.get('benchmark_policy_version', BENCHMARK_POLICY_VERSION)} | "
        f"Old Pool A={dashboard_governance.get('old_pool_a_dashboard_label')} | "
        f"Pool B={dashboard_governance.get('pool_b_dashboard_label')} | "
        f"Required benchmarks={', '.join(dashboard_governance.get('required_benchmark_set', []))}"
    )

st.markdown('<div class="section-title">📊 Portfolio Overview</div>', unsafe_allow_html=True)

# Compute Pool A value
pool_a_cash = paper_trades.get("cash", 0)
pool_a_positions = paper_trades.get("positions", {})
pool_a_ai_positions = pool_a_ai_sheet.get("open_positions", [])
pool_a_ai_by_ticker = {
    str(pos.get("ticker", "")).upper(): pos
    for pos in pool_a_ai_positions
    if pos.get("ticker")
}

def pool_a_current_price(sym, pos):
    """Return a fresh quote when available, else scanner/current JSON fallback."""
    symbol = str(sym).upper()
    quote_candidates = [symbol] if "." in symbol else [f"{symbol}.NS", symbol]
    for quote_ticker in quote_candidates:
        live_price = dashboard_live_price(quote_ticker)
        if live_price and live_price > 0:
            return live_price

    live = pool_a_ai_by_ticker.get(str(sym).upper(), {})
    price = live.get("current_price", pos.get("current_price", 0))
    try:
        price = float(price)
    except (TypeError, ValueError):
        price = 0
    return price if price > 0 else pos.get("entry_price", 0)

pool_a_invested = sum(
    pos.get("shares", 0) * pos.get("entry_price", 0)
    for pos in pool_a_positions.values()
)
pool_a_live_value = sum(
    pos.get("shares", 0) * pool_a_current_price(sym, pos)
    for sym, pos in pool_a_positions.items()
)
pool_a_start = 500000.0
pool_a_sheet_equity = pool_a_ai_sheet.get("portfolio_equity", 0)
try:
    pool_a_sheet_equity = float(pool_a_sheet_equity)
except (TypeError, ValueError):
    pool_a_sheet_equity = 0
pool_a_live_equity = pool_a_cash + pool_a_live_value
pool_a_equity = pool_a_live_equity if pool_a_positions else pool_a_sheet_equity
if pool_a_equity <= 0:
    pool_a_equity = pool_a_sheet_equity if pool_a_sheet_equity > 0 else pool_a_live_equity

# Pool A activation clarity labels: scanner candidates, shadow state, and actual holdings.
pool_a_sheet_date = pool_a_ai_sheet.get("date", pool_a_ai_sheet.get("as_of_date", "N/A"))
pool_a_buy_orders = pool_a_ai_sheet.get("buy_orders_for_tomorrow", []) if isinstance(pool_a_ai_sheet, dict) else []
pool_a_scanner_symbols = [
    str(order.get("ticker", "")).strip().upper()
    for order in pool_a_buy_orders
    if isinstance(order, dict) and order.get("ticker")
]
pool_a_scanner_count = len(pool_a_scanner_symbols)
pool_a_actual_symbols = [str(sym).upper() for sym in pool_a_positions.keys()]
pool_a_actual_holdings_label = ", ".join(pool_a_actual_symbols) if pool_a_actual_symbols else "None"
pool_a_scanner_label = ", ".join(pool_a_scanner_symbols) if pool_a_scanner_symbols else "None"

pool_a_trade_history = paper_trades.get("trade_history", []) if isinstance(paper_trades, dict) else []
pool_a_last_trade_date = max(
    [str(row.get("date", "")) for row in pool_a_trade_history if isinstance(row, dict) and row.get("date")]
    or [""]
)
pool_a_executor_not_run = bool(pool_a_scanner_count and pool_a_sheet_date and pool_a_last_trade_date != pool_a_sheet_date)
pool_a_regime_blocked = not is_bull
pool_a_defensive_holdings = [
    sym for sym, pos in pool_a_positions.items()
    if isinstance(pos, dict) and (pos.get("strategy") == "BEAR_ETF" or str(sym).upper() in {"GOLDBEES", "EBBETF0430"})
]
pool_a_actual_overlap_with_scanner = sorted(set(pool_a_actual_symbols).intersection(pool_a_scanner_symbols))
pool_a_paper_unchanged = bool(pool_a_scanner_count and not pool_a_actual_overlap_with_scanner)

pool_a_shadow_meta = pool_a_shadow_state.get("metadata", {}) if isinstance(pool_a_shadow_state, dict) else {}
pool_a_shadow_positions = pool_a_shadow_state.get("positions", {}) if isinstance(pool_a_shadow_state, dict) else {}
pool_a_shadow_orders = pool_a_shadow_state.get("orders", []) if isinstance(pool_a_shadow_state, dict) else []
pool_a_shadow_symbols = [str(sym).upper() for sym in pool_a_shadow_positions.keys()]
pool_a_shadow_label = ", ".join(pool_a_shadow_symbols) if pool_a_shadow_symbols else "None"
pool_a_shadow_orders_count = len(pool_a_shadow_orders)

pool_a_activation_labels = []
if pool_a_scanner_count:
    pool_a_activation_labels.append(("SCANNER_CANDIDATES_ONLY", "orange"))
else:
    pool_a_activation_labels.append(("NO_SCANNER_OUTPUT_FOUND", "red"))
if pool_a_executor_not_run:
    pool_a_activation_labels.append(("EXECUTOR_NOT_RUN", "orange"))
if pool_a_regime_blocked:
    pool_a_activation_labels.append(("REGIME_BLOCKED", "red"))
if pool_a_paper_unchanged:
    pool_a_activation_labels.append(("PAPER_PORTFOLIO_UNCHANGED", "blue"))
if pool_a_shadow_positions:
    pool_a_activation_labels.append(("SHADOW_ONLY", "orange"))
if pool_a_shadow_orders_count:
    pool_a_activation_labels.append(("SHADOW_POOL_A_ACTIVE", "green"))
elif not pool_a_shadow_state:
    pool_a_activation_labels.append(("NO_SHADOW_LEDGER_FOUND", "red"))

def pool_a_activation_badges(labels):
    color_map = {
        "green": ("rgba(63,185,80,0.15)", "#3FB950", "rgba(63,185,80,0.35)"),
        "orange": ("rgba(210,153,34,0.15)", "#D29922", "rgba(210,153,34,0.35)"),
        "red": ("rgba(248,81,73,0.15)", "#F85149", "rgba(248,81,73,0.35)"),
        "blue": ("rgba(88,166,255,0.15)", "#58A6FF", "rgba(88,166,255,0.35)"),
    }
    parts = []
    for label, color in labels:
        bg, fg, border = color_map.get(color, color_map["blue"])
        parts.append(
            f'<span class="badge" style="background:{bg};color:{fg};'
            f'border:1px solid {border};margin-right:6px;margin-bottom:6px;">{label}</span>'
        )
    return "".join(parts)


def latest_report_row(df):
    if df is None or df.empty:
        return {}
    if "date" in df.columns:
        tmp = df.copy()
        tmp["_dashboard_date"] = pd.to_datetime(tmp["date"], errors="coerce")
        tmp = tmp.sort_values("_dashboard_date")
        return tmp.iloc[-1].to_dict()
    if "run_date" in df.columns:
        tmp = df.copy()
        tmp["_dashboard_date"] = pd.to_datetime(tmp["run_date"], errors="coerce")
        tmp = tmp.sort_values("_dashboard_date")
        return tmp.iloc[-1].to_dict()
    return df.iloc[-1].to_dict()


def display_pct_or_label(value, label="UNKNOWN", sign=True):
    if value is None:
        return label
    try:
        numeric = float(value)
        if np.isnan(numeric):
            return label
        return fmt_pct(numeric, sign=sign)
    except (TypeError, ValueError):
        return label


def display_text(value, fallback="UNKNOWN"):
    if value is None:
        return fallback
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return fallback
    return text


def display_money_or_label(value, label="UNKNOWN"):
    if value is None:
        return label
    try:
        numeric = float(value)
        if np.isnan(numeric):
            return label
        return f"{numeric:,.2f}"
    except (TypeError, ValueError):
        return label


def display_weight_or_label(value, label="UNKNOWN"):
    if value is None:
        return label
    try:
        numeric = float(value)
        if np.isnan(numeric):
            return label
        return fmt_pct(numeric * 100.0, sign=False)
    except (TypeError, ValueError):
        return label


def display_bool(value):
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    return text in {"true", "1", "yes", "y"}


pool_a_shadow_latest = latest_report_row(pool_a_shadow_vs_df)
pool_a_shadow_return = pool_a_shadow_latest.get("shadow_target_weight_return_pct")
pool_a_shadow_nifty = pool_a_shadow_latest.get("nifty_return_pct")
pool_a_shadow_defensive = pool_a_shadow_latest.get("defensive_sleeve_return_pct")
pool_a_shadow_excess_nifty = pool_a_shadow_latest.get("shadow_vs_nifty_pct")
pool_a_shadow_excess_defensive = pool_a_shadow_latest.get("shadow_vs_defensive_pct")
pool_a_shadow_latest_date = display_text(pool_a_shadow_latest.get("date"), "N/A")

pool_a_shadow_top5 = pd.DataFrame()
pool_a_shadow_top5_hit_count = "UNKNOWN"
pool_a_shadow_forward_limited = True
if pool_a_shadow_perf_df is not None and not pool_a_shadow_perf_df.empty:
    shadow_perf = pool_a_shadow_perf_df.copy()
    if "scanner_rank" in shadow_perf.columns:
        shadow_perf["scanner_rank"] = pd.to_numeric(shadow_perf["scanner_rank"], errors="coerce")
        shadow_perf = shadow_perf.sort_values(["scanner_rank", "symbol"])
    pool_a_shadow_top5 = shadow_perf.head(5).copy()
    if "hit_miss" in pool_a_shadow_top5.columns:
        hits = int(pool_a_shadow_top5["hit_miss"].astype(str).str.upper().eq("HIT").sum())
        pool_a_shadow_top5_hit_count = f"{hits}/{len(pool_a_shadow_top5)}"
    if "day_5_return_pct" in shadow_perf.columns:
        pool_a_shadow_forward_limited = bool(pd.to_numeric(shadow_perf["day_5_return_pct"], errors="coerce").isna().any())

hmm_current_row = latest_report_row(hmm_current_posture_df)
hmm_readiness_row = latest_report_row(hmm_recovery_readiness_df)
hmm_latest_date = display_text(hmm_current_row.get("date") or hmm_readiness_row.get("date"), "N/A")
hmm_semantic_label = display_text(hmm_current_row.get("semantic_label") or hmm_readiness_row.get("semantic_label"))
hmm_posture = display_text(hmm_current_row.get("posture") or hmm_readiness_row.get("hmm_posture"))
hmm_recovery_score = display_text(hmm_current_row.get("recovery_score") or hmm_readiness_row.get("recovery_score"))
hmm_recovery_strength = display_text(hmm_current_row.get("recovery_strength"), "")
hmm_data_freshness = display_text(hmm_current_row.get("data_freshness_status"), "UNKNOWN")
hmm_recommended_status = display_text(hmm_readiness_row.get("recommended_status"), "UNKNOWN")
hmm_recovery_supported = display_bool(hmm_readiness_row.get("recovery_probation_supported", False)) if hmm_readiness_row else False

pool_a_shadow_perf_labels = []
if pool_a_shadow_perf_err or pool_a_shadow_vs_err:
    pool_a_shadow_perf_labels.append(("NO_SHADOW_PERFORMANCE_FOUND", "red"))
if hmm_current_posture_err and hmm_recovery_readiness_err:
    pool_a_shadow_perf_labels.append(("NO_HMM_POSTURE_FOUND", "red"))
if pool_a_shadow_forward_limited:
    pool_a_shadow_perf_labels.append(("SHADOW_FORWARD_DATA_LIMITED", "orange"))
if not hmm_recovery_supported:
    pool_a_shadow_perf_labels.append(("RECOVERY_PROBATION_BLOCKED", "red"))

if hmm_recommended_status == "RISK_OFF_CONFIRMED":
    pool_a_shadow_verdict = (
        "Pool A remains SHADOW_ONLY. Recovery probation is blocked because HMM is RISK_OFF "
        "and top-5 evidence is weak."
    )
elif hmm_recovery_supported:
    pool_a_shadow_verdict = (
        "Pool A remains SHADOW_ONLY. Recovery evidence is improving, but this dashboard does not unlock paper execution."
    )
else:
    pool_a_shadow_verdict = (
        "Pool A remains SHADOW_ONLY. Recovery probation is blocked pending stronger HMM and shadow evidence."
    )

v08_shadow_latest = latest_report_row(v08_shadow_history_df)
v08_shadow_vs_latest = latest_report_row(v08_shadow_vs_actual_history_df)
v08_shadow_allocation_latest = latest_report_row(v08_shadow_allocation_df)
if not v08_shadow_latest and v08_shadow_allocation_latest:
    v08_shadow_latest = v08_shadow_allocation_latest

v08_allowed_action = display_text(
    v08_shadow_latest.get("allowed_action")
    or v08_shadow_allocation_latest.get("allowed_action")
    or v08_shadow_decision.get("allowed_action"),
    "UNKNOWN",
)
v08_hmm_posture = display_text(
    v08_shadow_latest.get("hmm_posture")
    or v08_shadow_allocation_latest.get("hmm_posture")
    or v08_shadow_decision.get("hmm_posture"),
    "UNKNOWN",
)
v08_hmm_label = display_text(
    v08_shadow_latest.get("hmm_semantic_label")
    or v08_shadow_allocation_latest.get("hmm_semantic_label")
    or v08_shadow_decision.get("hmm_semantic_label"),
    "UNKNOWN",
)
v08_old_pool_a_alloc = v08_shadow_latest.get("old_pool_a_allocation", v08_shadow_allocation_latest.get("old_pool_a_allocation"))
v08_defensive_alloc = v08_shadow_latest.get("defensive_allocation", v08_shadow_allocation_latest.get("defensive_allocation"))
v08_gold_alloc = v08_shadow_latest.get("gold_allocation", v08_shadow_allocation_latest.get("gold_allocation"))
v08_bond_alloc = v08_shadow_latest.get("bharat_bond_allocation", v08_shadow_allocation_latest.get("bharat_bond_allocation"))
v08_shadow_value = v08_shadow_latest.get("shadow_total_value")
v08_actual_value = v08_shadow_latest.get("actual_paper_total_value")
v08_shadow_minus_actual = v08_shadow_vs_latest.get("shadow_minus_actual_value")
v08_shadow_return = v08_shadow_latest.get("shadow_return_since_start_pct")
v08_actual_return = v08_shadow_latest.get("actual_return_since_start_pct")
v08_shadow_excess = v08_shadow_latest.get("shadow_excess_vs_actual_pct", v08_shadow_vs_latest.get("shadow_excess_vs_actual_pct"))
v08_comparison_status = display_text(v08_shadow_vs_latest.get("comparison_status"), "UNKNOWN")
v08_decision_reasons = "|".join(v08_shadow_decision.get("reason_codes", [])) if isinstance(v08_shadow_decision, dict) else ""
v08_reason_codes = display_text(
    v08_shadow_latest.get("reason_codes")
    or v08_shadow_allocation_latest.get("reason_codes")
    or v08_decision_reasons,
    "UNKNOWN",
)

v08_shadow_labels = []
if v08_shadow_history_err:
    v08_shadow_labels.append(("NO_V0_8_SHADOW_HISTORY_FOUND", "red"))
if not os.path.exists(v08_shadow_decision_path):
    v08_shadow_labels.append(("NO_V0_8_SHADOW_DECISION_FOUND", "red"))
if v08_allowed_action == "SHADOW_ONLY":
    v08_shadow_labels.append(("V0_8_SHADOW_ONLY", "orange"))
if safe_float(v08_old_pool_a_alloc, -1) == 0 and safe_float(v08_defensive_alloc, -1) == 1:
    v08_shadow_labels.append(("V0_8_DEFENSIVE_ONLY", "blue"))
    v08_shadow_labels.append(("V0_8_POOL_A_INACTIVE", "orange"))

if v08_hmm_posture == "RISK_OFF" and safe_float(v08_old_pool_a_alloc, -1) == 0:
    v08_shadow_verdict = (
        "V0.8 Simple Core is currently defensive-only. It is tracking as shadow baseline "
        "and has not activated Pool A."
    )
else:
    v08_shadow_verdict = (
        "V0.8 Simple Core is tracking as a shadow baseline only. Dashboard display does not unlock paper execution."
    )

v08_history_table = pd.DataFrame()
if v08_shadow_history_df is not None and not v08_shadow_history_df.empty:
    v08_history_table = v08_shadow_history_df.copy()
    if "run_date" in v08_history_table.columns:
        v08_history_table["_run_date"] = pd.to_datetime(v08_history_table["run_date"], errors="coerce")
        v08_history_table = v08_history_table.sort_values("_run_date").drop(columns=["_run_date"])
    v08_history_table = v08_history_table.tail(5)
    keep_cols = [
        "run_date",
        "hmm_posture",
        "old_pool_a_allocation",
        "defensive_allocation",
        "shadow_total_value",
        "actual_paper_total_value",
        "shadow_excess_vs_actual_pct",
    ]
    v08_history_table = v08_history_table[[col for col in keep_cols if col in v08_history_table.columns]]
    for col in ["old_pool_a_allocation", "defensive_allocation"]:
        if col in v08_history_table.columns:
            v08_history_table[col] = v08_history_table[col].map(display_weight_or_label)
    for col in ["shadow_total_value", "actual_paper_total_value"]:
        if col in v08_history_table.columns:
            v08_history_table[col] = v08_history_table[col].map(display_money_or_label)
    if "shadow_excess_vs_actual_pct" in v08_history_table.columns:
        v08_history_table["shadow_excess_vs_actual_pct"] = v08_history_table["shadow_excess_vs_actual_pct"].map(display_pct_or_label)

pool_b_runtime_view = load_pool_b_runtime_view(dip_trades, dip_status)
dip_status = pool_b_runtime_view["status"]
pool_b_reconciliation = pool_b_runtime_view["reconciliation"]
pool_b_slots = pool_b_runtime_view["slots"]
pool_b_view_positions = pool_b_runtime_view["positions"]
pool_b_reconstructed_from_ledger = bool(pool_b_reconciliation.get("used_fallback"))
if pool_b_reconstructed_from_ledger:
    st.warning(
        f"{DERIVED_CACHE_RESET_REASON}: Pool B derived dashboard cache is missing/reset. "
        f"Using {POOL_B_RECONSTRUCTED_SOURCE} so open positions are not displayed as a clean default."
    )

dip_status, pool_b_live_refreshed = apply_pool_b_live_price_overlay(dip_status)

# Pool B value
pool_b_equity = dip_status.get("current_equity", 500000)
pool_b_cash = dip_status.get("cash", 0)
pool_b_start = dip_status.get("starting_capital", 500000)
pool_b_pnl = dip_status.get("total_pnl", 0)
pool_b_realized_pnl = dip_status.get("realized_pnl", 0)
pool_b_unrealized_pnl = dip_status.get("unrealized_pnl")
pool_b_return = dip_status.get("total_return_pct", 0)
pool_b_open = dip_status.get("open_positions", 0)
pool_b_max = dip_status.get("max_positions", 8)
pool_b_source_label = dip_status.get("dashboard_source", "DIP_BUYER_STATUS_JSON")
pool_b_mtm_status = dip_status.get("mtm_status", "MTM_AVAILABLE")
pool_b_return_text = MTM_UNAVAILABLE if pool_b_mtm_status == MTM_UNAVAILABLE else fmt_pct(pool_b_return)
pool_b_unrealized_text = MTM_UNAVAILABLE if pool_b_unrealized_pnl is None else fmt_inr(pool_b_unrealized_pnl)

# Total portfolio
total_equity = pool_a_equity + pool_b_equity
total_start = pool_a_start + pool_b_start
total_pnl = total_equity - total_start
total_pnl_pct = (total_pnl / total_start) * 100 if total_start else 0

# Dashboard value source reconciliation.
# Runtime accounting includes Pool A plus Pool B ledgers; V0.8 actual paper is
# the paper_trades defensive ledger only.
actual_paper_ledger_value = safe_float(v08_actual_value, 0)
runtime_ledger_value = safe_float(total_equity, 0)
runtime_vs_actual_diff = runtime_ledger_value - actual_paper_ledger_value if actual_paper_ledger_value > 0 else 0
runtime_vs_actual_diff_pct = (
    abs(runtime_vs_actual_diff) / actual_paper_ledger_value * 100.0
    if actual_paper_ledger_value > 0
    else 0
)
pool_a_vs_actual_diff = safe_float(pool_a_equity, 0) - actual_paper_ledger_value if actual_paper_ledger_value > 0 else 0
pool_a_vs_actual_diff_pct = (
    abs(pool_a_vs_actual_diff) / actual_paper_ledger_value * 100.0
    if actual_paper_ledger_value > 0
    else 0
)
value_source_mismatch = (
    actual_paper_ledger_value > 0
    and (abs(runtime_vs_actual_diff) > 100 or runtime_vs_actual_diff_pct > 0.1)
)
pool_a_price_source_mismatch = (
    actual_paper_ledger_value > 0
    and (abs(pool_a_vs_actual_diff) > 100 or pool_a_vs_actual_diff_pct > 0.1)
)

snapshot_date = now_ist.date().isoformat()
latest_equity_snapshot = {
    "date": snapshot_date,
    "pool_a_equity": round(safe_float(pool_a_equity), 2),
    "pool_b_equity": round(safe_float(pool_b_equity), 2),
    "total_equity": round(safe_float(total_equity), 2),
    "total_start": round(safe_float(total_start), 2),
    "generated_at": now_ist.isoformat(),
    "source": "dashboard_live_mark_to_market",
    "pool_a_source_date": pool_a_ai_sheet.get("as_of_date") or pool_a_ai_sheet.get("date"),
    "pool_b_source_date": dip_status.get("last_scan"),
    "pool_b_price_source": dip_status.get("dashboard_price_source", "saved_snapshot"),
}
if DASHBOARD_WRITE_SNAPSHOT:
    equity_snapshots = upsert_equity_snapshot(EQUITY_HISTORY_FILE, latest_equity_snapshot)
else:
    equity_history = load_json(EQUITY_HISTORY_FILE)
    equity_snapshots = (
        equity_history.get("snapshots", [])
        if isinstance(equity_history, dict)
        else []
    )
equity_snapshots = merge_equity_snapshot_rows(equity_snapshots, latest_equity_snapshot)

pool_a_history = paper_trades.get("trade_history", [])
pool_b_history = dip_trades.get("trade_history", [])
pool_a_equity_curve = build_mtm_equity_curve(
    pool_a_start,
    pool_a_history,
    pool_a_positions,
    pool_a_equity,
    snapshot_date,
)
pool_b_equity_curve = build_mtm_equity_curve(
    pool_b_start,
    pool_b_history,
    dip_trades.get("positions", {}),
    pool_b_equity,
    snapshot_date,
)
portfolio_equity_curve = combine_equity_curves(
    pool_a_equity_curve,
    pool_b_equity_curve,
    total_equity,
    snapshot_date,
)

# Portfolio summary fallback from pre-computed file
ps_return = portfolio_sum.get("total_return_pct", total_pnl_pct)

pnl_class = "green" if total_pnl >= 0 else "red"
pool_a_pnl = pool_a_equity - pool_a_start
pool_a_pnl_class = "green" if pool_a_pnl >= 0 else "red"
pool_b_pnl_class = "green" if pool_b_pnl >= 0 else "red"

# Next quarterly rebalance countdown
quarter_months = [1, 4, 7, 10]  # Jan, Apr, Jul, Oct
current_month = now_ist.month
next_q = min((m for m in quarter_months if m > current_month), default=quarter_months[0])
next_q_year = now_ist.year if next_q > current_month else now_ist.year + 1
try:
    next_rebalance = datetime(next_q_year, next_q, 5, tzinfo=IST)
    days_to_rebalance = (next_rebalance.date() - now_ist.date()).days
except Exception:
    days_to_rebalance = 0

c1, c2, c3 = st.columns(3)

if value_source_mismatch:
    st.warning(
        "Portfolio value sources are not aligned. Portfolio Overview is RUNTIME_POOL_ACCOUNTING "
        "(Pool A runtime ledger + Pool B runtime ledger), while V0.8 Actual Paper is ACTUAL_PAPER_LEDGER "
        "from paper_trades defensive holdings. Check reports/dashboard_integrity/dashboard_value_reconciliation_report.md."
    )

with c1:
    st.markdown(f"""
    <div class="card">
        <div class="card-label">Runtime Ledger Total</div>
        <div class="card-value white">{fmt_inr(total_equity)}</div>
        <div class="card-sub">
            All-time P&L: <span class="{pnl_class}">{fmt_inr(total_pnl)} ({fmt_pct(total_pnl_pct)})</span>
            <br><span class="muted">Source: RUNTIME_POOL_ACCOUNTING, not actual paper ledger</span>
        </div>
        <div style="margin-top:14px;display:flex;gap:20px;">
            <div>
                <div class="card-label" style="margin-bottom:2px;">Pool A Runtime Ledger</div>
                <span class="{pool_a_pnl_class}" style="font-family:'JetBrains Mono',monospace;font-size:0.85rem;font-weight:600;">{fmt_inr(pool_a_equity)}</span>
            </div>
            <div>
                <div class="card-label" style="margin-bottom:2px;">Pool B Runtime Ledger</div>
                <span class="{pool_b_pnl_class}" style="font-family:'JetBrains Mono',monospace;font-size:0.85rem;font-weight:600;">{fmt_inr(pool_b_equity)}</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

with c2:
    # Pool A holdings display
    holdings_list = list(pool_a_positions.keys())
    if holdings_list:
        holdings_str = ", ".join(holdings_list[:4])
        if len(holdings_list) > 4:
            holdings_str += f" +{len(holdings_list)-4}"
    else:
        holdings_str = "No positions"

    # Determine if we're in defensive mode
    is_defensive = any(
        pos.get("strategy") == "BEAR_ETF" for pos in pool_a_positions.values()
    )
    mode_label = "🛡️ DEFENSIVE" if is_defensive else "🚀 MOMENTUM"
    mode_color = "orange" if is_defensive else "green"

    # Allocation breakdown
    alloc_labels = list(pool_a_positions.keys()) if pool_a_positions else ["Cash"]
    alloc_values = [
        pos.get("shares", 0) * pool_a_current_price(sym, pos)
        for sym, pos in pool_a_positions.items()
    ] if pool_a_positions else [pool_a_cash]
    if pool_a_cash > 100:
        alloc_labels.append("Cash")
        alloc_values.append(pool_a_cash)

    fig_alloc = go.Figure(go.Pie(
        labels=alloc_labels,
        values=alloc_values,
        hole=0.65,
        marker=dict(colors=["#58A6FF", "#3FB950", "#D29922", "#F85149", "#56D4DD", "#8B949E", "#484F58"]),
        textinfo="label",
        textfont=dict(size=10, family="JetBrains Mono", color="#C9D1D9"),
        hovertemplate="%{label}: ₹%{value:,.0f}<extra></extra>",
    ))
    fig_alloc.update_layout(
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=180,
        margin=dict(l=10, r=10, t=10, b=10),
        annotations=[dict(
            text=f"<b>Pool A Ledger</b>",
            x=0.5, y=0.5, font=dict(size=13, color="#8B949E", family="Inter"),
            showarrow=False,
        )],
    )

    st.markdown(f"""
    <div class="card">
        <div class="card-label">Pool A — Momentum</div>
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:4px;">
            <span class="card-value {mode_color}" style="font-size:1.1rem;">{mode_label}</span>
        </div>
        <div class="card-sub">{holdings_str}</div>
        <div class="card-sub">Source: ACTUAL_PAPER_LEDGER / scanner mark-to-market</div>
    </div>
    """, unsafe_allow_html=True)
    st.plotly_chart(fig_alloc, use_container_width=True, config={"displayModeBar": False})

with c3:
    vault_balance = dip_status.get("vault_balance", 50000)
    vault_total = dip_status.get("vault_total", 50000)
    vault_pct = (vault_balance / vault_total * 100) if vault_total > 0 else 100
    vault_color = "green" if vault_pct > 50 else "orange" if vault_pct > 20 else "red"

    st.markdown(f"""
    <div class="card">
        <div class="card-label">Pool B — Mean Reversion</div>
        <div class="card-value {pool_b_pnl_class}" style="font-size:1.2rem;">{fmt_inr(pool_b_equity)}</div>
        <div class="card-sub">
            Return: <span class="{pool_b_pnl_class}">{pool_b_return_text}</span>
            &nbsp;|&nbsp; Win Rate: {dip_status.get('win_rate_pct', 0):.0f}%
            <br><span class="muted">Source: {pool_b_source_label}, separate from paper_trades.json</span>
            <br><span class="orange">{dashboard_governance.get('pool_b_dashboard_label')}</span>
        </div>
        <div style="margin-top:14px;display:flex;gap:20px;">
            <div>
                <div class="card-label" style="margin-bottom:2px;">Open Positions</div>
                <span class="blue" style="font-family:'JetBrains Mono',monospace;font-size:1rem;font-weight:700;">{pool_b_open}/{pool_b_max}</span>
            </div>
            <div>
                <div class="card-label" style="margin-bottom:2px;">Emergency Vault</div>
                <span class="{vault_color}" style="font-family:'JetBrains Mono',monospace;font-size:1rem;font-weight:700;">{fmt_inr(vault_balance)}</span>
                <div class="card-sub">{vault_pct:.0f}% available</div>
            </div>
        </div>
        <div style="margin-top:14px;">
            <div class="card-label" style="margin-bottom:2px;">Next Rebalance</div>
            <span class="cyan" style="font-family:'JetBrains Mono',monospace;font-size:0.9rem;font-weight:600;">
                {days_to_rebalance} days
            </span>
            <span class="muted" style="font-size:0.75rem;"> (5th {['Jan','Apr','Jul','Oct'][quarter_months.index(next_q)]} {next_q_year})</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 3 — TABBED CHARTS
# ═══════════════════════════════════════════════════════════════════════════════

st.markdown('<div class="section-title">Pool A Activation Status</div>', unsafe_allow_html=True)
activation_badges = pool_a_activation_badges(pool_a_activation_labels)
shadow_source_date = pool_a_shadow_meta.get("source_trade_sheet_date", "N/A")
shadow_created_at = pool_a_shadow_meta.get("created_at", "N/A")
regime_detail = (
    f"{regime_str} | is_bull={is_bull} | NIFTY {safe_float(nifty_val):,.2f} "
    f"vs SMA200 {safe_float(sma_val):,.2f} ({safe_float(gap_pct):+.2f}%)"
)

st.markdown(f"""
<div class="card" style="margin-bottom:18px;">
    <div style="display:flex;justify-content:space-between;gap:16px;align-items:flex-start;flex-wrap:wrap;">
        <div>
            <div class="card-label">Activation Labels</div>
            <div style="margin-top:8px;line-height:2.0;">{activation_badges}</div>
            <div class="card-sub" style="margin-top:8px;max-width:980px;">
                Scanner candidates are not actual portfolio positions unless the executor runs and regime permits activation.
            </div>
        </div>
        <div style="min-width:260px;">
            <div class="card-label">Runtime Regime</div>
            <div class="card-value {'green' if is_bull else 'red'}" style="font-size:1.05rem;">{regime_detail}</div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

act1, act2, act3, act4 = st.columns(4)
with act1:
    st.metric("Scanner Candidates", pool_a_scanner_count)
with act2:
    st.metric("Actual Paper Holdings", len(pool_a_actual_symbols))
with act3:
    st.metric("Shadow Orders", pool_a_shadow_orders_count)
with act4:
    st.metric("Executor State", "Not run" if pool_a_executor_not_run else "Unknown/ran")

activation_rows = [
    {"Field": "Scanner Date", "Value": pool_a_sheet_date},
    {"Field": "Scanner Candidates", "Value": pool_a_scanner_label},
    {"Field": "Actual Paper Holdings", "Value": pool_a_actual_holdings_label},
    {"Field": "Defensive Holdings", "Value": ", ".join(pool_a_defensive_holdings) if pool_a_defensive_holdings else "None"},
    {"Field": "Shadow Holdings", "Value": pool_a_shadow_label},
    {"Field": "Shadow Source Date", "Value": shadow_source_date},
    {"Field": "Shadow Created At", "Value": shadow_created_at},
    {"Field": "Last Actual Paper Trade Date", "Value": pool_a_last_trade_date or "N/A"},
]
st.dataframe(pd.DataFrame(activation_rows), use_container_width=True, hide_index=True)

st.markdown('<div class="section-title">Pool A Shadow Performance</div>', unsafe_allow_html=True)
shadow_perf_badges = pool_a_activation_badges(pool_a_shadow_perf_labels)
if shadow_perf_badges:
    st.markdown(
        f'<div style="margin-bottom:10px;line-height:2.0;">{shadow_perf_badges}</div>',
        unsafe_allow_html=True,
    )

sp1, sp2, sp3, sp4, sp5 = st.columns(5)
with sp1:
    st.metric("Shadow Basket", display_pct_or_label(pool_a_shadow_return))
with sp2:
    st.metric("NIFTY", display_pct_or_label(pool_a_shadow_nifty))
with sp3:
    st.metric("Defensive Sleeve", display_pct_or_label(pool_a_shadow_defensive))
with sp4:
    st.metric("Excess vs NIFTY", display_pct_or_label(pool_a_shadow_excess_nifty))
with sp5:
    st.metric("Top 5 Hits", pool_a_shadow_top5_hit_count)

sp6, sp7, sp8, sp9 = st.columns(4)
with sp6:
    st.metric("Excess vs Defensive", display_pct_or_label(pool_a_shadow_excess_defensive))
with sp7:
    st.metric("HMM Posture", hmm_posture)
with sp8:
    st.metric("Recovery Status", hmm_recommended_status)
with sp9:
    st.metric("HMM Date", hmm_latest_date)

st.markdown(f"""
<div class="card" style="margin-bottom:14px;">
    <div class="card-label">Shadow / HMM Verdict</div>
    <div class="card-sub" style="font-size:0.86rem;color:#C9D1D9;max-width:1100px;">
        {pool_a_shadow_verdict}
    </div>
    <div class="card-sub" style="margin-top:10px;">
        Latest shadow window: {pool_a_shadow_latest_date} |
        HMM label: {hmm_semantic_label} |
        Recovery score: {hmm_recovery_score}{(" / " + hmm_recovery_strength) if hmm_recovery_strength else ""} |
        Data freshness: {hmm_data_freshness}
    </div>
</div>
""", unsafe_allow_html=True)

hmm_dashboard_freshness = dashboard_freshness_result(
    hmm_current_row.get("date") or hmm_readiness_row.get("date") or hmm_readiness_row.get("status_date"),
    max_allowed_lag_days=1,
)
if hmm_data_freshness.upper() not in {"FRESH", "PASS", "CURRENT"} or not hmm_dashboard_freshness.get("promotable", False):
    st.warning(freshness_warning_message("HMM posture/dashboard recovery state", hmm_dashboard_freshness))
if hmm_validation_report:
    hmm_decision = hmm_validation_report.get("decision", {})
    hmm_integrity = hmm_validation_report.get("integrity", {})
    st.caption(
        "HMM validation: "
        f"{hmm_decision.get('final_role_decision', 'UNKNOWN')} | "
        f"{hmm_decision.get('hard_gate_status', 'HARD_GATE_BLOCKED')} | "
        f"{hmm_integrity.get('module_status_label', 'RESEARCH_ONLY_NOT_PROMOTABLE')}"
    )

if not pool_a_shadow_top5.empty:
    top5_display = pool_a_shadow_top5.copy()
    top5_display["return_pct"] = pd.to_numeric(top5_display.get("current_return_pct"), errors="coerce")
    top5_display = top5_display.rename(
        columns={
            "scanner_rank": "rank",
            "symbol": "symbol",
            "hit_miss": "hit/miss",
        }
    )
    top5_display = top5_display[["rank", "symbol", "return_pct", "hit/miss"]]
    top5_display["return_pct"] = top5_display["return_pct"].map(lambda value: display_pct_or_label(value))
    st.dataframe(top5_display, use_container_width=True, hide_index=True)
else:
    st.info("NO_SHADOW_PERFORMANCE_FOUND")

st.markdown('<div class="section-title">V0.8 Simple Core Shadow Baseline</div>', unsafe_allow_html=True)
v08_badges = pool_a_activation_badges(v08_shadow_labels)
if v08_badges:
    st.markdown(
        f'<div style="margin-bottom:10px;line-height:2.0;">{v08_badges}</div>',
        unsafe_allow_html=True,
    )

v08_cols_1 = st.columns(5)
with v08_cols_1[0]:
    st.metric("Allowed Action", v08_allowed_action)
with v08_cols_1[1]:
    st.metric("HMM Posture", v08_hmm_posture)
with v08_cols_1[2]:
    st.metric("HMM Label", v08_hmm_label)
with v08_cols_1[3]:
    st.metric("Old Pool A", display_weight_or_label(v08_old_pool_a_alloc))
with v08_cols_1[4]:
    st.metric("Defensive", display_weight_or_label(v08_defensive_alloc))
st.caption(f"Old Pool A benchmark governance: {dashboard_governance.get('old_pool_a_dashboard_label')}")

v08_cols_2 = st.columns(5)
with v08_cols_2[0]:
    st.metric("Gold", display_weight_or_label(v08_gold_alloc))
with v08_cols_2[1]:
    st.metric("Bharat Bond", display_weight_or_label(v08_bond_alloc))
with v08_cols_2[2]:
    st.metric("Shadow Baseline Ledger", display_money_or_label(v08_shadow_value))
with v08_cols_2[3]:
    st.metric("Actual Paper Ledger", display_money_or_label(v08_actual_value))
with v08_cols_2[4]:
    st.metric("Shadow - Actual", display_money_or_label(v08_shadow_minus_actual))

v08_cols_3 = st.columns(4)
with v08_cols_3[0]:
    st.metric("Shadow Since Start", display_pct_or_label(v08_shadow_return))
with v08_cols_3[1]:
    st.metric("Actual Since Start", display_pct_or_label(v08_actual_return))
with v08_cols_3[2]:
    st.metric("Excess vs Actual", display_pct_or_label(v08_shadow_excess))
with v08_cols_3[3]:
    st.metric("Comparison", v08_comparison_status)

st.markdown(f"""
<div class="card" style="margin-bottom:14px;">
    <div class="card-label">V0.8 Shadow Verdict</div>
    <div class="card-sub" style="font-size:0.86rem;color:#C9D1D9;max-width:1100px;">
        {v08_shadow_verdict}
    </div>
    <div class="card-sub" style="margin-top:10px;word-break:break-word;">
        Reason codes: {v08_reason_codes}
    </div>
    <div class="card-sub" style="margin-top:8px;">
        Source labels: SHADOW_BASELINE_LEDGER vs ACTUAL_PAPER_LEDGER. These do not include the Pool B runtime ledger shown in Portfolio Overview.
    </div>
</div>
""", unsafe_allow_html=True)

if not v08_history_table.empty:
    st.dataframe(v08_history_table, use_container_width=True, hide_index=True)
else:
    st.info("NO_V0_8_SHADOW_HISTORY_FOUND")

st.markdown('<div class="section-title">📈 Analytics &amp; Intelligence</div>', unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8 = st.tabs([
    "📈 Performance", "💼 Holdings", "🐻 Pool B Dip Buyer",
    "🧠 Sentiment", "⚙️ System Health", "🤖 ML & Macro",
    "Research Lab", "Strategy Arena Registry"
])

# ─── Plotly defaults ─────────────────────────────────────────────────────────
PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#0D1117",
    font=dict(family="JetBrains Mono", size=11, color="#8B949E"),
    xaxis=dict(gridcolor="#161B22", zerolinecolor="#21262D"),
    yaxis=dict(gridcolor="#161B22", zerolinecolor="#21262D"),
    margin=dict(l=50, r=20, t=40, b=40),
    legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=10)),
    hovermode="x unified",
)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1 — PORTFOLIO PERFORMANCE
# ═══════════════════════════════════════════════════════════════════════════════
with tab1:
    st.markdown("#### Portfolio Equity Curve")

    # Use the reconstructed trade-ledger curve for the full older history.
    # Saved dashboard snapshots are fallback-only because recovered snapshots can be partial.
    equity_rows = [
        row for row in equity_snapshots
        if isinstance(row, dict) and row.get("date") and safe_float(row.get("total_equity")) > 0
    ]
    equity_series = pd.Series(dtype=float)
    snapshot_series = pd.Series(dtype=float)

    eq_df = pd.DataFrame(equity_rows)
    if not eq_df.empty:
        eq_df["date"] = pd.to_datetime(eq_df["date"], errors="coerce")
        eq_df["total_equity"] = pd.to_numeric(eq_df["total_equity"], errors="coerce")
        eq_df = eq_df.dropna(subset=["date", "total_equity"]).sort_values("date")
        if not eq_df.empty:
            eq_df["date"] = eq_df["date"].dt.normalize()
            sparse_equity = pd.Series(eq_df["total_equity"].values, index=eq_df["date"])
            snapshot_series = sparse_equity.sort_index().groupby(level=0).last()

    if isinstance(portfolio_equity_curve, pd.Series) and not portfolio_equity_curve.empty:
        equity_series = pd.to_numeric(portfolio_equity_curve.copy(), errors="coerce").dropna()
        equity_series = equity_series[equity_series > 0]
        if not equity_series.empty:
            equity_series.index = pd.to_datetime(equity_series.index, errors="coerce")
            equity_series = equity_series[pd.notna(equity_series.index)]
            if not equity_series.empty:
                equity_series.index = equity_series.index.normalize()
                equity_series = equity_series.sort_index().groupby(level=0).last()

    if equity_series.empty and not snapshot_series.empty:
        equity_series = snapshot_series.copy()

    if equity_series.empty:
        pnl_by_date = {}
        for t in pool_a_history:
            d = t.get("date", "")
            pnl = t.get("pnl", 0) or 0
            if d and pnl:
                pnl_by_date.setdefault(d, 0)
                pnl_by_date[d] += pnl

        for t in pool_b_history:
            d = t.get("date", "")
            pnl = t.get("pnl", 0) or 0
            if d and pnl:
                pnl_by_date.setdefault(d, 0)
                pnl_by_date[d] += pnl

        if pnl_by_date:
            dates_sorted = sorted(pnl_by_date.keys())
            start_date = pd.to_datetime(dates_sorted[0])
            end_date = pd.to_datetime(dates_sorted[-1])
            all_dates = pd.date_range(start=start_date, end=end_date, freq="D")

            sparse_cum = {}
            running = 0
            for d in dates_sorted:
                running += pnl_by_date[d]
                sparse_cum[pd.to_datetime(d)] = running
            cum_series = pd.Series(sparse_cum).reindex(all_dates).ffill().fillna(0)
            equity_series = cum_series + total_start
            for row in equity_rows:
                snap_date = pd.to_datetime(row.get("date"), errors="coerce")
                snap_equity = safe_float(row.get("total_equity"))
                if pd.notna(snap_date) and snap_equity > 0:
                    equity_series.loc[snap_date] = snap_equity
            equity_series = equity_series.sort_index()
            equity_series = equity_series.groupby(level=0).last()

    live_snapshot_date = pd.to_datetime(snapshot_date, errors="coerce")
    live_snapshot_equity = safe_float(latest_equity_snapshot.get("total_equity"))
    if pd.notna(live_snapshot_date) and live_snapshot_equity > 0:
        if equity_series.empty:
            equity_series = pd.Series({live_snapshot_date: live_snapshot_equity})
        else:
            equity_series.loc[live_snapshot_date] = live_snapshot_equity
            equity_series = equity_series.sort_index()
            equity_series = equity_series.groupby(level=0).last()

    if equity_series is not None and not equity_series.empty:
        dd_series = ((equity_series - equity_series.cummax()) / equity_series.cummax() * 100)

        fig_eq = make_subplots(
            rows=2, cols=1, shared_xaxes=True,
            row_heights=[0.72, 0.28],
            vertical_spacing=0.04,
        )

        # Invisible baseline FIRST (tonexty fills relative to previous trace)
        fig_eq.add_trace(go.Scatter(
            x=equity_series.index, y=[total_start]*len(equity_series),
            mode="lines", line=dict(width=0), showlegend=False,
            hoverinfo="skip",
        ), row=1, col=1)

        # Equity area chart — TradingView style (fills down to baseline)
        fig_eq.add_trace(go.Scatter(
            x=equity_series.index, y=equity_series.values,
            mode="lines",
            name="Portfolio Equity",
            showlegend=False,
            line=dict(color="#58A6FF", width=2),
            fill="tonexty",
            fillcolor="rgba(88,166,255,0.12)",
            hovertemplate="Equity: ₹%{y:,.0f}<extra></extra>",
        ), row=1, col=1)

        # Starting capital reference line
        fig_eq.add_hline(y=total_start, line_dash="dot", line_color="#484F58",
                         annotation_text="Start", annotation_position="top left",
                         row=1, col=1)

        # Drawdown area chart
        fig_eq.add_trace(go.Scatter(
            x=dd_series.index, y=dd_series.values,
            mode="lines",
            name="Drawdown",
            showlegend=False,
            line=dict(color="#F85149", width=1.5),
            fill="tozeroy",
            fillcolor="rgba(248,81,73,0.12)",
            hovertemplate="Drawdown: %{y:.2f}%<extra></extra>",
        ), row=2, col=1)

        # Tight Y-axis range so small gains are visible (not squashed at top)
        y_all = equity_series.dropna()
        eq_min = float(y_all.min())
        eq_max = float(y_all.max())
        eq_pad = max((eq_max - eq_min) * 0.3, 5000)  # at least ₹5K padding
        dd_min = float(dd_series.min())
        dd_pad = max(abs(dd_min) * 0.15, 0.1)
        equity_layout = {
            **PLOTLY_LAYOUT,
            "height": 520,
            "margin": dict(l=86, r=44, t=18, b=44),
            "showlegend": False,
            "hoverlabel": dict(bgcolor="#161B22", font_size=11, font_family="JetBrains Mono"),
        }
        fig_eq.update_layout(**equity_layout)
        fig_eq.update_xaxes(showspikes=True, spikecolor="#30363D", spikethickness=1,
                            spikedash="dot", spikemode="across",
                            showgrid=False, row=1, col=1)
        fig_eq.update_xaxes(showspikes=True, spikecolor="#30363D", spikethickness=1,
                            spikedash="dot", spikemode="across",
                            tickformat="%d %b", row=2, col=1)
        fig_eq.update_yaxes(showspikes=True, spikecolor="#30363D", spikethickness=1,
                            spikedash="dot", title_text="Equity",
                            title_standoff=12,
                            automargin=True,
                            separatethousands=True,
                            range=[eq_min - eq_pad, eq_max + eq_pad], row=1, col=1)
        fig_eq.update_yaxes(title_text="Drawdown %",
                            title_standoff=14,
                            automargin=True,
                            range=[dd_min - dd_pad, max(0.1, dd_pad)],
                            zeroline=True, zerolinecolor="#30363D",
                            row=2, col=1)
        st.plotly_chart(fig_eq, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No equity snapshots yet - equity curve will appear after the dashboard records a portfolio snapshot.")

    # Summary metrics row
    mc1, mc2, mc3, mc4 = st.columns(4)
    with mc1:
        st.metric("Total Return", fmt_pct(total_pnl_pct), fmt_inr(total_pnl))
    with mc2:
        st.metric("Pool A Return", fmt_pct((pool_a_equity/pool_a_start - 1) * 100))
    with mc3:
        st.metric("Pool B Return", pool_b_return_text)
    with mc4:
        st.metric("Win Rate (Pool B)", f"{dip_status.get('win_rate_pct', 0):.0f}%")

    # Pool A Trade history table
    st.markdown('<div class="section-title" style="margin-top:20px;">Pool A Trade History</div>',
                unsafe_allow_html=True)

    if pool_a_history:
        th_rows_a = []
        for t in reversed(pool_a_history):
            action = t.get("action", "")
            pnl = t.get("pnl", "")
            pnl_str = f"₹{pnl:+,.0f}" if pnl else "—"
            
            # calculate pnl_pct if not provided
            pnl_pct_v = t.get("pnl_pct", "")
            if not pnl_pct_v and action == "SELL" and t.get("entry_price") and t.get("exit_price"):
                pnl_pct_v = ((t.get("exit_price") - t.get("entry_price")) / t.get("entry_price")) * 100
                
            pnl_pct_str = f"{pnl_pct_v:+.1f}%" if isinstance(pnl_pct_v, (int, float)) else "—"
            
            price = t.get("exit_price", t.get("entry_price", 0))
            
            th_rows_a.append({
                "Date": t.get("date", ""),
                "Action": f"{'🟢' if action == 'BUY' else '🔴'} {action}",
                "Symbol": t.get("symbol", ""),
                "Shares": t.get("shares", ""),
                "Price": f"₹{price:,.2f}",
                "P&L": pnl_str,
                "P&L %": pnl_pct_str,
                "Strategy": t.get("strategy", "MOMENTUM"),
            })
        df_th_a = pd.DataFrame(th_rows_a)
        st.dataframe(df_th_a, use_container_width=True, hide_index=True)
    else:
        st.info("No closed Pool A trades yet.")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2 — CURRENT HOLDINGS
# ═══════════════════════════════════════════════════════════════════════════════
with tab2:
    st.markdown("#### Current Portfolio Holdings")

    # Pool A Holdings
    st.markdown('<div class="section-title" style="margin-top:10px;">Pool A — Momentum / Defensive</div>',
                unsafe_allow_html=True)

    if pool_a_positions:
        rows_a = []
        for sym, pos in pool_a_positions.items():
            entry = pos.get("entry_price", 0)
            shares = pos.get("shares", 0)
            current = pool_a_current_price(sym, pos)
            live_value = shares * current
            invested_value = shares * entry
            pnl = live_value - invested_value
            pnl_pct = (pnl / invested_value * 100) if invested_value > 0 else 0
            pnl_emoji = "🟢" if pnl >= 0 else "🔴"
            strategy = pos.get("strategy", "MOMENTUM")
            alloc = pos.get("allocation", 0)
            rows_a.append({
                "Symbol": sym,
                "Strategy": strategy,
                "Shares": shares,
                "Entry ₹": f"₹{entry:,.2f}",
                "Current INR": fmt_inr(current),
                "Live Value": fmt_inr(live_value),
                "Invested": fmt_inr(invested_value),
                "Unrealized P&L": f"{pnl_emoji} {fmt_inr(pnl)} ({fmt_pct(pnl_pct)})",
                "Allocation": f"{alloc:.0f}%",
                "Entry Date": pos.get("entry_date", "N/A"),
            })
        df_a = pd.DataFrame(rows_a)
        st.dataframe(
            df_a, use_container_width=True, hide_index=True,
            column_config={
                "Symbol": st.column_config.TextColumn("Symbol", width="small"),
                "Strategy": st.column_config.TextColumn("Strategy", width="small"),
            }
        )
    else:
        st.info("No Pool A positions currently open.")

    # Pool A AI Trade Sheet
    st.markdown('<div class="section-title">Pool A AI Trade Sheet</div>',
                unsafe_allow_html=True)

    if pool_a_ai_sheet:
        ai_date = pool_a_ai_sheet.get("date", pool_a_ai_sheet.get("as_of_date", "N/A"))
        diagnostic_sheet = is_diagnostic_trade_sheet(pool_a_ai_sheet)
        raw_buy_orders = pool_a_ai_sheet.get("buy_orders_for_tomorrow", [])
        raw_exit_orders = pool_a_ai_sheet.get("exit_orders_for_tomorrow", [])
        buy_orders = actionable_dashboard_orders_from_trade_sheet(pool_a_ai_sheet)
        exit_orders = [] if diagnostic_sheet else raw_exit_orders
        top_signals = pool_a_ai_sheet.get("top_signals", [])
        max_positions = pool_a_ai_sheet.get("max_positions", 10)

        ts1, ts2, ts3, ts4 = st.columns(4)
        with ts1:
            st.metric("AI Sheet Date", ai_date)
        with ts2:
            st.metric("Live Pool A Equity", fmt_inr(pool_a_equity))
        with ts3:
            st.metric("Open / Max Slots", f"{len(pool_a_ai_sheet.get('open_positions', []))} / {max_positions}")
        with ts4:
            st.metric("Buy / Sell Orders", f"{len(buy_orders)} / {len(exit_orders)}")

        ai_sheet_freshness = dashboard_freshness_result(ai_date, max_allowed_lag_days=0)
        if not ai_sheet_freshness.get("promotable", False):
            st.warning(freshness_warning_message("Pool A scanner trade sheet", ai_sheet_freshness))

        if diagnostic_sheet:
            st.error(
                "Pool A scanner output is DIAGNOSTIC_ONLY. Live market features were unavailable, "
                "so this sheet is non-tradable and must not be used for buy/sell decisions."
            )
            st.caption(
                f"Diagnostic reason: {diagnostic_block_reason(pool_a_ai_sheet)} | "
                f"Status: {pool_a_ai_sheet.get('status', 'UNKNOWN')} | "
                f"trade_allowed={pool_a_ai_sheet.get('trade_allowed', False)} | "
                f"paper_execution_allowed={pool_a_ai_sheet.get('paper_execution_allowed', False)} | "
                f"shadow_allowed={pool_a_ai_sheet.get('shadow_allowed', False)}"
            )
            if raw_buy_orders or raw_exit_orders:
                st.warning("Diagnostic sheet contained raw order arrays, so the dashboard suppressed them.")

        if exit_orders:
            exit_rows = []
            for order in exit_orders:
                exit_rows.append({
                    "Action": "SELL",
                    "Ticker": order.get("ticker", ""),
                    "Reason": order.get("exit_reason", ""),
                    "Qty": order.get("shares", 0),
                    "Exit Price": fmt_inr(order.get("suggested_exit_price", 0)),
                    "Est. Net P&L": fmt_inr(order.get("estimated_net_pnl", 0)),
                })
            st.markdown("**Sell Orders For Tomorrow**")
            st.dataframe(pd.DataFrame(exit_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No Pool A AI sell orders for tomorrow.")

        if buy_orders:
            buy_rows = []
            for order in buy_orders:
                buy_rows.append({
                    "Action": "BUY",
                    "Ticker": order.get("ticker", ""),
                    "AI Prob": fmt_pct(order.get("probability", 0) * 100, sign=False),
                    "Qty": order.get("target_shares", order.get("shares", 0)),
                    "Ref Price": fmt_inr(order.get("current_price", order.get("entry_reference_price", 0))),
                    "Allocation": fmt_inr(order.get("target_allocation", order.get("position_value", 0))),
                    "SL": fmt_inr(order.get("stop_loss_price", 0)),
                    "TP": fmt_inr(order.get("take_profit_price", 0)),
                })
            st.markdown("**Buy Orders For Tomorrow**")
            st.dataframe(pd.DataFrame(buy_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No Pool A AI buy orders crossed the threshold.")

        if top_signals:
            signal_rows = []
            for signal in top_signals:
                signal_rows.append({
                    "Ticker": signal.get("ticker", ""),
                    "Current Price": fmt_inr(signal.get("current_price", 0)),
                    "AI Probability": fmt_pct(signal.get("probability", 0) * 100, sign=False),
                })
            st.markdown("**Top AI Signals**")
            st.dataframe(pd.DataFrame(signal_rows), use_container_width=True, hide_index=True)
    else:
        st.warning("Pool A AI trade sheet not found. Run archive/pool_a_daily_scanner_api.py or the GitHub workflow.")

    # Pool B Holdings
    st.markdown('<div class="section-title">Pool B — Dip Buyer Positions</div>',
                unsafe_allow_html=True)

    pool_b_positions = dip_status.get("positions", [])
    if pool_b_positions:
        rows_b = []
        for pos in pool_b_positions:
            entry = pos.get("avg_entry", 0)
            current = pos.get("current_price", 0)
            pnl_pct_val = ((current - entry) / entry * 100) if entry > 0 else 0
            pnl_emoji = "🟢" if pnl_pct_val >= 0 else "🔴"

            # Sentiment lookup
            sentiment_scores = sentiment_data.get("scores", {})
            sym_name = pos.get("symbol", "")
            sent = sentiment_scores.get(sym_name, {})
            sent_score = sent.get("weighted", 0) if sent else 0
            sent_emoji = "😊" if sent_score > 0.1 else "😨" if sent_score < -0.1 else "😐"

            # Tranche status
            t_str = ""
            if pos.get("t1"): t_str += "T1 "
            if pos.get("t2"): t_str += "T2 "
            if pos.get("t3"): t_str += "T3 "
            if not t_str: t_str = "—"

            rows_b.append({
                "Symbol": pos.get("symbol", ""),
                "Entry ₹": f"₹{entry:,.2f}",
                "Current ₹": f"₹{current:,.2f}",
                "P&L %": f"{pnl_emoji} {pnl_pct_val:+.2f}%",
                "Dist SMA": f"{pos.get('dist_to_sma200_pct', 0):.1f}%",
                "RSI": f"{pos.get('rsi', 0):.1f}",
                "Tranches": t_str.strip(),
                "Sentiment": f"{sent_emoji} {sent_score:+.3f}",
            })

        df_b = pd.DataFrame(rows_b)
        st.dataframe(df_b, use_container_width=True, hide_index=True)
    else:
        st.info("No Pool B positions currently open.")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3 — POOL B DIP BUYER
# ═══════════════════════════════════════════════════════════════════════════════
with tab3:
    st.markdown("#### Pool B — Dip Buyer Engine")

    # Summary row
    db1, db2, db3, db4, db5 = st.columns(5)
    with db1:
        st.metric("Pool B Equity", fmt_inr(pool_b_equity))
    with db2:
        st.metric("Realized P&L", fmt_inr(pool_b_realized_pnl))
    with db3:
        st.metric("Unrealized / MTM P&L", pool_b_unrealized_text)
    with db4:
        st.metric("Total P&L", fmt_inr(pool_b_pnl), delta=pool_b_return_text)
    with db5:
        vault_delta = fmt_inr(vault_total - vault_balance) if vault_total != vault_balance else "Fully charged"
        st.metric("Open / Vault", f"{pool_b_open}/{pool_b_max}", delta=fmt_inr(vault_balance))

    if pool_b_reconstructed_from_ledger:
        st.warning(
            f"{DERIVED_CACHE_RESET_REASON}: summary reconstructed from dip_buyer_trades.json. "
            "Rebuild derived Pool B dashboard caches separately if you want refreshed local cache files."
        )
    if pool_b_mtm_status == MTM_UNAVAILABLE:
        st.warning("MTM_UNAVAILABLE: Pool B prices are not available, so return is not shown as a fake 0.00%.")

    # Slot status — visual
    st.markdown('<div class="section-title" style="margin-top:20px;">Slot Grid</div>',
                unsafe_allow_html=True)

    slots = pool_b_slots
    if slots:
        slot_cols = st.columns(min(len(slots), 4))
        for i, slot in enumerate(slots):
            sym = slot.get("Symbol", "—")
            is_empty = sym in ["— empty —", "—", ""]
            is_empty = slot.get("Status") == "EMPTY" or sym in ["Cash", "", "N/A"]
            col_idx = i % len(slot_cols)
            with slot_cols[col_idx]:
                if is_empty:
                    st.markdown(f"""
                    <div class="card" style="text-align:center;height:110px;opacity:0.4;">
                        <div class="card-label">Slot {slot.get('Slot', i+1)}</div>
                        <div style="font-size:1.5rem;margin-top:16px;">—</div>
                        <div class="card-sub">Available</div>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    entry = slot.get("Entry ₹", 0) or 0
                    curr = slot.get("Current ₹", 0) or 0
                    entry, curr, shares, invested, current_value, pnl_inr = _pool_b_slot_numbers(slot)
                    pnl_s = ((curr - entry)/entry*100) if entry > 0 and curr > 0 else None
                    mtm_status = slot.get("MTM Status", MTM_UNAVAILABLE)
                    data_status = slot.get("Data Status", POSITION_DATA_INCOMPLETE)
                    if data_status == POSITION_DATA_INCOMPLETE and entry > 0:
                        data_status = "OK"
                    if data_status == POSITION_DATA_INCOMPLETE or entry <= 0:
                        pc = "orange"
                        pnl_line = POSITION_DATA_INCOMPLETE
                        value_line = POSITION_DATA_INCOMPLETE
                    elif mtm_status == MTM_UNAVAILABLE or curr <= 0:
                        pc = "orange"
                        pnl_line = MTM_UNAVAILABLE
                        value_line = f"Entry {fmt_inr(entry)} | Current: MTM unavailable"
                    else:
                        pc = "green" if pnl_s >= 0 else "red"
                        pnl_line = f"{pnl_s:+.2f}% | {fmt_inr(slot.get('PnL INR'))}"
                        value_line = (
                            f"{fmt_inr(entry)} -> {fmt_inr(curr)} | "
                            f"Val {fmt_inr(slot.get('Invested INR'))} -> {fmt_inr(slot.get('Current Value INR'))}"
                        )
                    if pnl_s is not None and mtm_status != MTM_UNAVAILABLE and curr > 0:
                        pc = "green" if pnl_s >= 0 else "red"
                        pnl_line = f"{pnl_s:+.2f}% | {fmt_inr(pnl_inr)}"
                        value_line = (
                            f"{fmt_inr(entry)} -> {fmt_inr(curr)} | "
                            f"Val {fmt_inr(invested)} -> {fmt_inr(current_value)}"
                        )
                    if shares > 0:
                        slot["Shares"] = shares
                    t_badges = ""
                    if slot.get("T1"): t_badges += '<span class="badge badge-bull" style="font-size:0.6rem;margin-right:3px;">T1</span>'
                    if slot.get("T2"): t_badges += '<span class="badge" style="font-size:0.6rem;background:rgba(210,153,34,0.15);color:#D29922;margin-right:3px;">T2</span>'
                    if slot.get("T3"): t_badges += '<span class="badge badge-bear" style="font-size:0.6rem;">T3</span>'
                    st.markdown(f"""
                    <div class="card" style="height:128px;">
                        <div class="card-label">Slot {slot.get('Slot', i+1)} - {sym} {t_badges}</div>
                        <div class="card-value {pc}" style="font-size:0.95rem;">{pnl_line}</div>
                        <div class="card-sub">{value_line}<br>{slot.get('Shares', 'N/A')} sh | {slot.get('Entry Date', 'N/A')} | {slot.get('Source', '')}</div>
                    </div>
                    """, unsafe_allow_html=True)
                    continue
                    st.markdown(f"""
                    <div class="card" style="height:110px;">
                        <div class="card-label">Slot {slot.get('Slot', i+1)} · {sym} {t_badges}</div>
                        <div class="card-value {pc}" style="font-size:1rem;">{pnl_s:+.2f}%</div>
                        <div class="card-sub">₹{entry:,.0f} → ₹{curr:,.0f}</div>
                    </div>
                    """, unsafe_allow_html=True)

    # Pool B equity curve from trade history plus today's live mark-to-market.
    st.markdown('<div class="section-title" style="margin-top:24px;">Pool B Equity Curve</div>',
                unsafe_allow_html=True)
    if pool_b_reconstructed_from_ledger:
        st.caption(
            f"Equity curve source: {POOL_B_RECONSTRUCTED_SOURCE}. "
            "Derived Pool B cache is missing/reset, so the curve is reconstructed from trade history plus current ledger MTM."
        )

    equity_b_series = (
        pool_b_equity_curve.copy()
        if isinstance(pool_b_equity_curve, pd.Series)
        else pd.Series(dtype=float)
    )
    sells_b = [t for t in pool_b_history if t.get("action") == "SELL" and t.get("pnl")]
    if equity_b_series.empty and sells_b:
        # Build dense daily timeline for Pool B (same technique as Tab 1)
        pnl_b_by_date = {}
        for t in sells_b:
            d = t["date"]
            pnl_b_by_date.setdefault(d, 0)
            pnl_b_by_date[d] += t["pnl"]

        dates_b_sorted = sorted(pnl_b_by_date.keys())
        start_b = pd.to_datetime(dates_b_sorted[0])
        end_b = pd.to_datetime(dates_b_sorted[-1])
        all_dates_b = pd.date_range(start=start_b, end=end_b, freq="D")

        sparse_b = {}
        run_b = 0
        for d in dates_b_sorted:
            run_b += pnl_b_by_date[d]
            sparse_b[pd.to_datetime(d)] = run_b
        cum_b_series = pd.Series(sparse_b).reindex(all_dates_b).ffill().fillna(0)
        equity_b_series = cum_b_series + pool_b_start

    pool_b_snapshot_date = pd.to_datetime(snapshot_date, errors="coerce")
    pool_b_current_equity = safe_float(pool_b_equity, pool_b_start)
    if pd.notna(pool_b_snapshot_date) and pool_b_current_equity > 0:
        if equity_b_series.empty:
            history_dates = [
                pd.to_datetime(t.get("date"), errors="coerce")
                for t in pool_b_history
                if t.get("date")
            ]
            valid_history_dates = [d for d in history_dates if pd.notna(d)]
            start_b = min(valid_history_dates) if valid_history_dates else pool_b_snapshot_date
            equity_b_series = pd.Series({start_b: pool_b_start})
        equity_b_series.loc[pool_b_snapshot_date] = pool_b_current_equity
        equity_b_series = equity_b_series.sort_index()
        equity_b_series = equity_b_series.groupby(level=0).last()
        all_dates_b = pd.date_range(
            start=equity_b_series.index.min(),
            end=equity_b_series.index.max(),
            freq="D",
        )
        equity_b_series = equity_b_series.reindex(all_dates_b).ffill()

    if not equity_b_series.empty:
        fig_b = go.Figure()
        # Invisible baseline FIRST for tonexty fill
        fig_b.add_trace(go.Scatter(
            x=equity_b_series.index, y=[pool_b_start]*len(equity_b_series),
            mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip",
        ))
        fig_b.add_trace(go.Scatter(
            x=equity_b_series.index, y=equity_b_series.values,
            mode="lines",
            line=dict(color="#3FB950", width=2.5),
            fill="tonexty",
            fillcolor="rgba(63,185,80,0.15)",
            name="Pool B Equity",
            hovertemplate="₹%{y:,.0f}<extra>Pool B</extra>",
        ))
        fig_b.add_hline(y=pool_b_start, line_dash="dot", line_color="#484F58",
                        annotation_text="Starting Capital")
        # Tight Y-axis range for Pool B too
        eqb_min = float(equity_b_series.min())
        eqb_max = float(equity_b_series.max())
        eqb_pad = max((eqb_max - eqb_min) * 0.3, 3000)
        fig_b.update_layout(
            **PLOTLY_LAYOUT, height=320, title="Pool B Equity Curve",
            hoverlabel=dict(bgcolor="#161B22", font_size=11, font_family="JetBrains Mono"),
        )
        fig_b.update_xaxes(showspikes=True, spikecolor="#30363D", spikethickness=1,
                           spikedash="dot", spikemode="across")
        fig_b.update_yaxes(showspikes=True, spikecolor="#30363D", spikethickness=1,
                           spikedash="dot", range=[eqb_min - eqb_pad, eqb_max + eqb_pad])
        st.plotly_chart(fig_b, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No Pool B equity data yet.")

    # Trade history table
    st.markdown('<div class="section-title" style="margin-top:20px;">Trade History</div>',
                unsafe_allow_html=True)

    if pool_b_history:
        th_rows = []
        for t in reversed(pool_b_history):
            action = t.get("action", "")
            pnl = t.get("pnl", "")
            pnl_str = f"₹{pnl:+,.0f}" if pnl else "—"
            pnl_pct_v = t.get("pnl_pct", "")
            pnl_pct_str = f"{pnl_pct_v:+.1f}%" if pnl_pct_v else "—"
            th_rows.append({
                "Date": t.get("date", ""),
                "Action": f"{'🟢' if action == 'BUY' else '🔴'} {action}",
                "Symbol": t.get("symbol", ""),
                "Shares": t.get("shares", ""),
                "Price": f"₹{t.get('entry_price', t.get('exit_price', 0)):,.2f}",
                "P&L": pnl_str,
                "P&L %": pnl_pct_str,
                "Tranche": f"T{t.get('tranche', '')}" if t.get("tranche") else "—",
            })
        df_th = pd.DataFrame(th_rows)
        st.dataframe(df_th, use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 4 — SENTIMENT DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════
with tab4:
    st.markdown("#### Sentiment Intelligence")

    # ── Fear & Greed: Gauge (left) + Components as horizontal bar chart (right) ──
    gauge_col, comp_col = st.columns([1, 1])

    with gauge_col:
        fig_gauge = go.Figure(go.Indicator(
            mode="gauge",
            value=fg_score,
            title={"text": "India Fear & Greed", "font": {"size": 13, "color": "#8B949E", "family": "Inter"}},
            gauge={
                "axis": {"range": [0, 100], "tickwidth": 1, "tickcolor": "#30363D",
                         "tickfont": {"color": "#484F58", "size": 9}},
                "bar": {"color": "#58A6FF", "thickness": 0.25},
                "bgcolor": "#161B22",
                "borderwidth": 0,
                "steps": [
                    {"range": [0, 20], "color": "rgba(248,81,73,0.25)"},
                    {"range": [20, 40], "color": "rgba(210,153,34,0.2)"},
                    {"range": [40, 60], "color": "rgba(139,148,158,0.12)"},
                    {"range": [60, 80], "color": "rgba(63,185,80,0.18)"},
                    {"range": [80, 100], "color": "rgba(63,185,80,0.3)"},
                ],
                "threshold": {
                    "line": {"color": "#E6EDF3", "width": 2},
                    "thickness": 0.75,
                    "value": fg_score,
                },
            },
        ))
        fig_gauge.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=210,
            margin=dict(l=30, r=30, t=48, b=4),
            font=dict(family="JetBrains Mono"),
        )
        st.plotly_chart(fig_gauge, use_container_width=True, config={"displayModeBar": False})

        # Score readout is kept outside the semicircle so it never collides with the gauge arc.
        fg_lbl_color = "#F85149" if fg_score < 30 else "#3FB950" if fg_score > 60 else "#D29922"
        st.markdown(f"""
        <div style="text-align:center;margin-top:-6px;padding-bottom:16px;font-family:'JetBrains Mono',monospace;">
            <div style="font-size:1.65rem;font-weight:800;line-height:1;color:#E6EDF3;">
                {fg_score:.1f}<span style="font-size:0.95rem;color:#8B949E;">/100</span>
            </div>
            <div style="font-size:0.86rem;font-weight:700;color:{fg_lbl_color};margin-top:8px;">
                {fg_label}
            </div>
        </div>
        """, unsafe_allow_html=True)

    with comp_col:
        # Component breakdown as a horizontal bar chart (no overlap possible)
        components = fear_greed.get("components", {})
        if components:
            comp_names = [n.replace("_", " ").title() for n in components.keys()]
            comp_vals = [v.get("normalized", 50) for v in components.values()]
            comp_colors = ["#F85149" if v < 30 else "#3FB950" if v > 60 else "#D29922" for v in comp_vals]

            fig_comp = go.Figure(go.Bar(
                y=comp_names, x=comp_vals,
                orientation="h",
                marker=dict(color=comp_colors, line=dict(width=0)),
                text=[f"{v:.0f}" for v in comp_vals],
                textposition="outside",
                textfont=dict(size=10, color="#C9D1D9", family="JetBrains Mono"),
                hovertemplate="%{y}: %{x:.0f}/100<extra></extra>",
            ))
            fig_comp.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#0D1117",
                font=dict(family="JetBrains Mono", size=11, color="#8B949E"),
                xaxis=dict(range=[0, 110], gridcolor="#161B22", title="Score /100"),
                yaxis=dict(gridcolor="#161B22"),
                margin=dict(l=10, r=40, t=30, b=30),
                height=250,
                title=dict(text="F&G Components", font=dict(size=12, color="#484F58")),
            )
            st.plotly_chart(fig_comp, use_container_width=True, config={"displayModeBar": False})

    # ── Row 2: Per-stock sentiment chart (full width) ─────────────────────────
    scores = sentiment_data.get("scores", {})
    if scores:
        st.markdown('<div class="section-title" style="margin-top:40px;">Per-Stock Sentiment Scores</div>',
                    unsafe_allow_html=True)
        updated_at = sentiment_data.get("updated_at", "")
        try:
            sentiment_age_hours = (
                datetime.now() - pd.to_datetime(updated_at).to_pydatetime()
            ).total_seconds() / 3600
        except Exception:
            sentiment_age_hours = None

        model_name = sentiment_data.get("model", "unknown")
        total_headlines = safe_float(sentiment_data.get("total_headlines"), 0)
        st.caption(
            f"Model: {model_name} | Headlines: {int(total_headlines)} | Updated: {updated_at or 'unknown'}"
        )
        if sentiment_age_hours is not None and sentiment_age_hours > 36:
            st.warning(
                f"Sentiment data is stale ({sentiment_age_hours:.0f}h old). "
                "Run `python sentiment_engine.py --run` or re-run the daily workflow."
            )

        def sentiment_chart_value(row):
            return safe_float(
                row.get("total_score", row.get("weighted_sentiment", row.get("weighted", 0.0)))
            )

        sentiment_rows = [
            (name, data, sentiment_chart_value(data))
            for name, data in scores.items()
            if isinstance(data, dict)
        ]
        sorted_scores = sorted(sentiment_rows, key=lambda item: item[2])
        names = [item[0] for item in sorted_scores]
        weighted = [item[2] for item in sorted_scores]
        colors = ["#F85149" if w < -0.1 else "#3FB950" if w > 0.1 else "#8B949E" for w in weighted]

        if weighted and max(abs(w) for w in weighted) == 0:
            st.warning(
                "All sentiment scores are zero. The sentiment engine did not produce "
                "numeric model scores in the latest run."
            )

        fig_sent = go.Figure(go.Bar(
            x=weighted, y=names,
            orientation="h",
            marker=dict(color=colors),
            text=[f"{w:+.3f}" for w in weighted],
            textposition="outside",
            textfont=dict(size=9, color="#8B949E", family="JetBrains Mono"),
            customdata=[
                [
                    item[1].get("headline_count", 0),
                    item[1].get("sentiment_label", "neutral"),
                    item[1].get("risk_action", "NO_ACTION"),
                ]
                for item in sorted_scores
            ],
            hovertemplate=(
                "%{y}<br>Score: %{x:+.3f}<br>"
                "Headlines: %{customdata[0]}<br>"
                "Label: %{customdata[1]}<br>"
                "Risk: %{customdata[2]}<extra></extra>"
            ),
            cliponaxis=False,
        ))
        sent_layout = dict(PLOTLY_LAYOUT)
        sent_layout.update(
            height=max(280, len(names) * 30),
            xaxis_title="Combined Sentiment Score",
            hovermode="closest",
        )
        fig_sent.update_layout(sent_layout)
        st.plotly_chart(fig_sent, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("📭 No sentiment scores available. Run `python sentiment_engine.py --run` to generate.")

    # ── Row 3: Recent headlines feed (full width) ─────────────────────────────
    headlines = news_cache.get("headlines", [])
    if headlines:
        st.markdown('<div class="section-title" style="margin-top:24px;">📰 Recent Headlines</div>',
                    unsafe_allow_html=True)

        # Display in a 2-column grid for better use of space
        h_left, h_right = st.columns(2)
        for i, h in enumerate(headlines[:10]):
            title = h.get("title", "")
            source = h.get("source", "")
            date_str = h.get("date", "")[:10]
            col = h_left if i % 2 == 0 else h_right
            with col:
                st.markdown(f"""
                <div style="padding:10px 14px;margin-bottom:8px;background:#161B22;border:1px solid #21262D;border-radius:8px;font-size:0.78rem;">
                    <div style="color:#C9D1D9;line-height:1.4;">{title[:100]}</div>
                    <div style="color:#484F58;font-size:0.68rem;margin-top:4px;font-family:'JetBrains Mono',monospace;">{source} · {date_str}</div>
                </div>
                """, unsafe_allow_html=True)

    # ── Row 4: Manipulation blacklist ─────────────────────────────────────────
    blacklist_stocks = blacklist_data.get("stocks", {})
    if blacklist_stocks:
        st.markdown('<div class="section-title" style="margin-top:20px;">🚨 Manipulation Blacklist</div>',
                    unsafe_allow_html=True)
        bl_rows = []
        for sym, info in blacklist_stocks.items():
            bl_rows.append({
                "Symbol": sym,
                "Flagged": info.get("flagged_date", "N/A"),
                "Expires": info.get("expires", "N/A"),
                "Reason": info.get("reason", "Pump & dump detection"),
            })
        st.dataframe(pd.DataFrame(bl_rows), use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 5 — SYSTEM HEALTH
# ═══════════════════════════════════════════════════════════════════════════════
with tab5:
    st.markdown("#### System Health Monitor")

    # File freshness grid
    st.markdown('<div class="section-title">Data Freshness</div>', unsafe_allow_html=True)

    health_files = [
        ("paper_trades.json", "Pool A State"),
        ("dip_buyer_status.json", "Pool B Status"),
        ("dip_buyer_trades.json", "Pool B Trades"),
        ("master_regime.json", "Regime Engine"),
        ("fear_greed.json", "Fear & Greed"),
        ("sentiment_scores.json", "Sentiment Scores"),
        ("news_cache.json", "News Cache"),
        ("manipulation_blacklist.json", "Blacklist"),
    ]

    hcols = st.columns(4)
    stale_health_files = []
    for i, (fname, label) in enumerate(health_files):
        fpath = os.path.join(BASE, fname)
        age_str, age_days = get_file_age_str(fpath)
        exists = os.path.exists(fpath)

        if not exists:
            status = "🔴"
            color = "red"
            stale_health_files.append(f"{label}:missing")
        elif age_days > 3:
            status = "🟡"
            color = "orange"
            stale_health_files.append(f"{label}:{age_str}")
        else:
            status = "🟢"
            color = "green"

        with hcols[i % 4]:
            st.markdown(f"""
            <div class="card" style="margin-bottom:10px;padding:14px 16px;">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <div>
                        <div class="card-label">{label}</div>
                        <div style="font-family:'JetBrains Mono',monospace;font-size:0.78rem;color:#C9D1D9;">
                            {fname}
                        </div>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-size:1.2rem;">{status}</div>
                        <div class="{color}" style="font-family:'JetBrains Mono',monospace;font-size:0.72rem;">
                            {age_str}
                        </div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

    if stale_health_files:
        st.warning(
            "Dashboard data freshness warning: "
            + ", ".join(stale_health_files[:8])
            + f". {NOT_PROMOTABLE_DUE_TO_STALE_DATA} applies to stale status conclusions."
        )

    # Regime confirmation engine status
    st.markdown('<div class="section-title" style="margin-top:20px;">Regime Confirmation Engine</div>',
                unsafe_allow_html=True)

    conf_count = master_regime.get("confirmation_count", 0)
    pending = master_regime.get("pending_regime")
    regime_warn = master_regime.get("warning")
    regime_ts = master_regime.get("timestamp", "N/A")

    rc1, rc2, rc3 = st.columns(3)
    with rc1:
        status_label = "Stable" if not pending else f"Pending → {pending}"
        status_color = "green" if not pending else "orange"
        st.metric("Confirmation Status", status_label, f"{conf_count}/2 days")
    with rc2:
        try:
            ts_disp = datetime.fromisoformat(regime_ts).strftime("%d %b %Y %H:%M IST")
        except Exception:
            ts_disp = regime_ts
        st.metric("Last Regime Update", ts_disp)
    with rc3:
        st.metric("Source", master_regime.get("source", "N/A"))

    if regime_warn:
        st.warning(f"🔄 Regime Engine: {regime_warn}")

    # API Key status
    st.markdown('<div class="section-title" style="margin-top:20px;">API & Dependency Status</div>',
                unsafe_allow_html=True)

    api1, api2, api3, api4 = st.columns(4)
    with api1:
        gemini_ok = bool(os.environ.get("GEMINI_API_KEY"))
        st.metric("Gemini API", "🟢 Connected" if gemini_ok else "🔴 Missing Key")
    with api2:
        tg_ok = bool(os.environ.get("TELEGRAM_BOT_TOKEN"))
        st.metric("Telegram Bot", "🟢 Active" if tg_ok else "🟡 Local Only")
    with api3:
        try:
            import yfinance
            st.metric("yfinance", f"🟢 v{yfinance.__version__}")
        except Exception:
            st.metric("yfinance", "🔴 Not Installed")
    with api4:
        try:
            import transformers
            st.metric("FinBERT", "🟢 Available")
        except Exception:
            st.metric("FinBERT", "🟡 Gemini Fallback")

    # Error log (last 10 lines from error.log)
    st.markdown('<div class="section-title" style="margin-top:20px;">Recent Errors</div>',
                unsafe_allow_html=True)

    error_log_path = os.path.join(BASE, "error.log")
    if os.path.exists(error_log_path):
        try:
            with open(error_log_path, "r", encoding="utf-8") as f:
                error_lines = f.readlines()[-10:]
            if error_lines:
                st.code("".join(error_lines), language="log")
            else:
                st.success("✅ No recent errors.")
        except Exception:
            st.success("✅ Error log clean or unreadable.")
    else:
        st.success("✅ No error log found — system running cleanly.")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 6 — ML & MACRO
# ═══════════════════════════════════════════════════════════════════════════════
with tab6:
    st.markdown("#### Model Health & Macro Indicators")
    
    col_ml, col_macro = st.columns([1, 1])
    
    with col_ml:
        st.markdown('<div class="section-title">🤖 Random Forest Health</div>', unsafe_allow_html=True)
        health_file = os.path.join(BASE, "model_health.json")
        if os.path.exists(health_file):
            mh = load_json(health_file)
            st.markdown(f"""
            <div class="card" style="margin-bottom:14px;">
                <div class="card-label">Last Retraining / Update</div>
                <div style="font-family:'JetBrains Mono',monospace;font-size:1.1rem;color:#C9D1D9;">
                    {mh.get("last_updated", "N/A")}
                </div>
                <div class="card-sub">Total predictions logged: {mh.get("total_predictions", 0)}</div>
            </div>
            """, unsafe_allow_html=True)
            
            # Show 5d accuracy if available
            acc_5d = mh.get("accuracy_5d")
            res_5d = mh.get("resolved_count_5d", 0)
            if acc_5d is not None:
                cm = mh.get("confusion_5d", {})
                st.markdown(f"""
                <div style="display:flex; gap:10px; margin-bottom:14px;">
                    <div class="card" style="flex:1;">
                        <div class="card-label">5D Accuracy</div>
                        <div class="card-value {'green' if acc_5d >= 50 else 'red'}">{acc_5d}%</div>
                        <div class="card-sub">{res_5d} resolved</div>
                    </div>
                    <div class="card" style="flex:1;">
                        <div class="card-label">Precision</div>
                        <div class="card-value cyan">{mh.get("precision_5d", "N/A")}%</div>
                    </div>
                    <div class="card" style="flex:1;">
                        <div class="card-label">Recall</div>
                        <div class="card-value cyan">{mh.get("recall_5d", "N/A")}%</div>
                    </div>
                </div>
                <div class="card" style="margin-bottom:14px;">
                    <div class="card-label">Confusion Matrix (5D)</div>
                    <div style="font-family:'JetBrains Mono',monospace;font-size:0.9rem;display:flex;justify-content:space-around;">
                        <div><span style="color:#8B949E;">TP:</span> <span class="green">{cm.get("TP",0)}</span></div>
                        <div><span style="color:#8B949E;">FP:</span> <span class="red">{cm.get("FP",0)}</span></div>
                        <div><span style="color:#8B949E;">TN:</span> <span class="green">{cm.get("TN",0)}</span></div>
                        <div><span style="color:#8B949E;">FN:</span> <span class="orange">{cm.get("FN",0)}</span></div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.info("5D Accuracy pending. Not enough resolved predictions yet.")
                
            # Top Features
            top_features = mh.get("top_features", [])
            if top_features:
                st.markdown('<div class="card-label" style="margin-top:10px;">Top 3 Drivers</div>', unsafe_allow_html=True)
                for i, feat in enumerate(top_features):
                    st.markdown(f"<div style='font-family:\"JetBrains Mono\";font-size:0.85rem;margin-bottom:4px;'><span style='color:#58A6FF;'>#{i+1}</span> {feat}</div>", unsafe_allow_html=True)
        else:
            st.warning("model_health.json not found. Run ML accuracy tracker.")

    with col_macro:
        st.markdown('<div class="section-title">🌍 Macro Indicators</div>', unsafe_allow_html=True)
        
        reg_feat_file = os.path.join(BASE, "regime_features.json")
        reg_sig_file = os.path.join(BASE, "regime_signal.json")
        
        if os.path.exists(reg_feat_file) and os.path.exists(reg_sig_file):
            rf = load_json(reg_feat_file)
            rs = load_json(reg_sig_file)
            
            vix = rf.get("india_vix_lag1", 0)
            fii = rf.get("fii_net_flow_lag1", 0)
            dii = rf.get("dii_net_flow_lag1", 0)
            nifty_ret = rf.get("nifty_1m_return_lag1", 0)
            multiplier = rs.get("position_size_multiplier", 1.0)
            
            st.markdown(f"""
            <div class="card" style="margin-bottom:14px;border-left: 4px solid {'#3FB950' if multiplier >= 1 else '#F85149'};">
                <div class="card-label">Position Size Multiplier</div>
                <div class="card-value {'green' if multiplier >= 1 else 'red'}">{multiplier}x</div>
                <div class="card-sub">Rationale: {rs.get("rationale", "N/A")}</div>
            </div>
            
            <div style="display:flex; gap:10px; margin-bottom:14px;">
                <div class="card" style="flex:1;">
                    <div class="card-label">India VIX</div>
                    <div class="card-value {'red' if vix > 20 else 'green'}">{vix:.2f}</div>
                </div>
                <div class="card" style="flex:1;">
                    <div class="card-label">NIFTY 1M Ret</div>
                    <div class="card-value {'green' if nifty_ret > 0 else 'red'}">{nifty_ret:.1f}%</div>
                </div>
            </div>
            
            <div style="display:flex; gap:10px;">
                <div class="card" style="flex:1;">
                    <div class="card-label">FII Net Flow</div>
                    <div class="card-value {'green' if fii > 0 else 'red'}" style="font-size:1.2rem;">₹{fii:,.0f}</div>
                    <div class="card-sub">Cr</div>
                </div>
                <div class="card" style="flex:1;">
                    <div class="card-label">DII Net Flow</div>
                    <div class="card-value {'green' if dii > 0 else 'red'}" style="font-size:1.2rem;">₹{dii:,.0f}</div>
                    <div class="card-sub">Cr</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
        else:
            st.warning("Macro regime files not found. Run extended data pipeline Part B & C.")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 7 — RESEARCH LAB (READ-ONLY)
# ═══════════════════════════════════════════════════════════════════════════════
with tab7:
    st.markdown("#### Research Lab")
    st.caption(
        "Read-only research telemetry. This tab only reads existing report files; "
        "it does not run scanners, place orders, or update production state."
    )

    breakout_dir = os.path.join(BASE, "reports", "breakout_shadow_tracking")
    review_dir = os.path.join(BASE, "reports", "breakout_reviews")
    fundamental_dir = os.path.join(BASE, "reports", "fundamental_scorecard")
    data_quality_dir = os.path.join(BASE, "reports", "data_quality")
    valuation_dir = os.path.join(BASE, "reports", "valuation_model")
    data_integrity_dir = os.path.join(BASE, "reports", "data_integrity")

    breakout_daily_report, breakout_daily_err = safe_read_text(
        os.path.join(breakout_dir, "breakout_daily_run_report.md")
    )
    breakout_today_df, breakout_today_err = safe_read_csv(
        os.path.join(breakout_dir, "breakout_shadow_today.csv")
    )
    trade_plans_df, trade_plans_err = safe_read_csv(
        os.path.join(breakout_dir, "breakout_trade_plans.csv")
    )
    shadow_positions_df, shadow_positions_err = safe_read_csv(
        os.path.join(breakout_dir, "breakout_shadow_positions.csv")
    )
    review_today_report, review_today_err = safe_read_text(
        os.path.join(review_dir, "breakout_review_today.md")
    )
    review_summary_df, review_summary_err = safe_read_csv(
        os.path.join(review_dir, "breakout_review_summary.csv")
    )
    review_journal_df, review_journal_err = safe_read_csv(
        os.path.join(review_dir, "breakout_candidate_journal.csv")
    )
    scorecard_v2_path = os.path.join(
        fundamental_dir, "fundamental_scorecard_v2_breakout_candidates.csv"
    )
    scorecard_v1_path = os.path.join(
        fundamental_dir, "fundamental_scorecard_breakout_candidates.csv"
    )
    fundamental_scores_df, fundamental_scores_err = safe_read_csv(scorecard_v2_path)
    scorecard_source = "Fundamental Scorecard v2"
    scorecard_notice = None
    if fundamental_scores_err:
        fallback_df, fallback_err = safe_read_csv(scorecard_v1_path)
        if fallback_err:
            fundamental_scores_df = pd.DataFrame()
            fundamental_scores_err = (
                f"{fundamental_scores_err}; fallback unavailable: {fallback_err}"
            )
            scorecard_source = "Unavailable"
        else:
            fundamental_scores_df = fallback_df
            fundamental_scores_err = None
            scorecard_source = "Fundamental Scorecard v1 fallback"
            scorecard_notice = (
                "Fundamental Scorecard v2 candidate file is missing; showing v1 fallback."
            )
    data_quality_report, data_quality_report_err = safe_read_text(
        os.path.join(data_quality_dir, "data_quality_report.md")
    )
    data_quality_summary_df, data_quality_summary_err = safe_read_csv(
        os.path.join(data_quality_dir, "data_quality_summary.csv")
    )
    valuation_snapshot_df, valuation_snapshot_err = safe_read_csv(
        os.path.join(valuation_dir, "valuation_reverse_dcf_snapshot.csv")
    )
    valuation_report, valuation_report_err = safe_read_text(
        os.path.join(valuation_dir, "valuation_reverse_dcf_report.md")
    )
    guard_snapshot_df, guard_snapshot_err = safe_read_csv(
        os.path.join(data_integrity_dir, "corporate_action_data_guard_snapshot.csv")
    )
    guard_review_queue_df, guard_review_queue_err = safe_read_csv(
        os.path.join(data_integrity_dir, "symbol_manual_review_queue.csv")
    )
    guard_report, guard_report_err = safe_read_text(
        os.path.join(data_integrity_dir, "corporate_action_data_guard_report.md")
    )
    integrity_checklist_df, integrity_checklist_err = safe_read_csv(
        os.path.join(data_integrity_dir, "data_integrity_promotion_checklist.csv")
    )
    integrity_checklist_report, integrity_checklist_report_err = safe_read_text(
        os.path.join(data_integrity_dir, "data_integrity_promotion_checklist.md")
    )

    report_warnings = [
        err for err in [
            breakout_daily_err, breakout_today_err, trade_plans_err,
            shadow_positions_err, review_today_err, review_summary_err,
            review_journal_err, fundamental_scores_err, data_quality_report_err,
            data_quality_summary_err, valuation_snapshot_err, valuation_report_err,
            guard_snapshot_err, guard_review_queue_err, guard_report_err,
            integrity_checklist_err, integrity_checklist_report_err,
        ]
        if err
    ]
    for warning in report_warnings:
        st.warning(warning)
    if scorecard_notice:
        st.info(scorecard_notice)

    def lab_ticker_key(value):
        return str(value).upper().replace(".NS", "").replace(".BO", "").strip()

    def build_candidate_decisions(trade_df, score_df, journal_df, valuation_df):
        """Merge technical breakout plan state with scorecard recommendation state."""
        tech_cols = ["ticker", "breakout_status", "action"]
        if trade_df is not None and not trade_df.empty and "ticker" in trade_df.columns:
            tech = trade_df[[col for col in tech_cols if col in trade_df.columns]].copy()
            tech["ticker_key"] = tech["ticker"].map(lab_ticker_key)
        else:
            tech = pd.DataFrame(columns=["ticker", "ticker_key"])

        score_cols = [
            "ticker", "breakout_status", "breakout_action", "final_blended_score",
            "grade", "recommendation", "key_strengths", "key_risks",
        ]
        if score_df is not None and not score_df.empty and "ticker" in score_df.columns:
            scores = score_df[[col for col in score_cols if col in score_df.columns]].copy()
            scores["ticker_key"] = scores["ticker"].map(lab_ticker_key)
        else:
            scores = pd.DataFrame(columns=["ticker", "ticker_key"])

        if tech.empty and scores.empty:
            return pd.DataFrame(columns=[
                "ticker", "breakout_status", "action", "final_blended_score",
                "grade", "recommendation", "key_strengths", "key_risks",
                "valuation_classification", "valuation_risk_score",
                "implied_growth_base", "cashflow_source",
            ])

        merged = pd.merge(
            tech,
            scores,
            on="ticker_key",
            how="outer",
            suffixes=("", "_score"),
        )
        if "ticker_score" in merged.columns:
            merged["ticker"] = merged.get("ticker", "").fillna(merged["ticker_score"])

        if "breakout_status_score" in merged.columns:
            merged["breakout_status"] = merged.get("breakout_status", "").fillna(
                merged["breakout_status_score"]
            )
        if "action" not in merged.columns:
            merged["action"] = ""
        if "breakout_action" in merged.columns:
            merged["action"] = merged["action"].fillna(merged["breakout_action"])
            merged.loc[merged["action"].astype(str).str.strip().eq(""), "action"] = (
                merged["breakout_action"]
            )

        valuation_cols = [
            "ticker", "valuation_classification", "valuation_risk_score",
            "implied_growth_base", "cashflow_source",
        ]
        if journal_df is not None and not journal_df.empty and "ticker" in journal_df.columns:
            journal_val = journal_df[[col for col in valuation_cols if col in journal_df.columns]].copy()
            if "date" in journal_df.columns:
                journal_val["date"] = pd.to_datetime(journal_df["date"], errors="coerce")
                journal_val = journal_val.sort_values("date").drop(columns=["date"])
            journal_val["ticker_key"] = journal_val["ticker"].map(lab_ticker_key)
            journal_val = journal_val.drop_duplicates("ticker_key", keep="last")
            merged = pd.merge(
                merged,
                journal_val.drop(columns=["ticker"], errors="ignore"),
                on="ticker_key",
                how="left",
                suffixes=("", "_journal"),
            )

        if valuation_df is not None and not valuation_df.empty and "ticker" in valuation_df.columns:
            valuation_cols = [
                "ticker", "valuation_classification", "valuation_risk_score",
                "implied_growth_base", "cashflow_source",
            ]
            val_context = valuation_df[[col for col in valuation_cols if col in valuation_df.columns]].copy()
            val_context["ticker_key"] = val_context["ticker"].map(lab_ticker_key)
            val_context = val_context.drop_duplicates("ticker_key", keep="last")
            merged = pd.merge(
                merged,
                val_context.drop(columns=["ticker"], errors="ignore"),
                on="ticker_key",
                how="left",
                suffixes=("", "_valuation"),
            )
            for col in [
                "valuation_classification", "valuation_risk_score",
                "implied_growth_base", "cashflow_source",
            ]:
                fallback_col = f"{col}_valuation"
                if fallback_col in merged.columns:
                    if col not in merged.columns:
                        merged[col] = merged[fallback_col]
                    else:
                        merged[col] = merged[col].replace("", np.nan).fillna(merged[fallback_col])

        for col in [
            "ticker", "breakout_status", "action", "final_blended_score",
            "grade", "recommendation", "key_strengths", "key_risks",
            "valuation_classification", "valuation_risk_score",
            "implied_growth_base", "cashflow_source",
        ]:
            if col not in merged.columns:
                merged[col] = ""

        merged["ticker"] = merged["ticker"].astype(str).str.upper()
        merged["action"] = merged["action"].fillna("").astype(str)
        merged["breakout_status"] = merged["breakout_status"].fillna("").astype(str)
        merged["recommendation"] = merged["recommendation"].fillna("DATA_INSUFFICIENT").astype(str)
        merged["final_blended_score"] = pd.to_numeric(
            merged["final_blended_score"], errors="coerce"
        ).round(1)
        merged["valuation_risk_score"] = pd.to_numeric(
            merged["valuation_risk_score"], errors="coerce"
        )
        merged["implied_growth_base"] = pd.to_numeric(
            merged["implied_growth_base"], errors="coerce"
        )

        display_cols = [
            "ticker", "breakout_status", "action", "final_blended_score",
            "grade", "recommendation", "key_strengths", "key_risks",
            "valuation_classification", "valuation_risk_score",
            "implied_growth_base", "cashflow_source",
        ]
        return merged[display_cols].sort_values(
            by=["action", "final_blended_score", "ticker"],
            ascending=[True, False, True],
            na_position="last",
        ).reset_index(drop=True)

    def recommendation_style(value):
        label = str(value).upper()
        if label == "FUNDAMENTALLY_OK":
            return "color: #3FB950; font-weight: 700;"
        if label == "WATCH_WITH_CAUTION":
            return "color: #D29922; font-weight: 700;"
        if label == "AVOID_FUNDAMENTAL_RISK":
            return "color: #F85149; font-weight: 700;"
        if label == "DATA_INSUFFICIENT":
            return "color: #8B949E; font-weight: 700;"
        return ""

    def render_decision_table(title, df, empty_message):
        st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
        if df is None or df.empty:
            st.info(empty_message)
            return
        if hasattr(df.style, "map"):
            styled = df.style.map(recommendation_style, subset=["recommendation"])
        else:
            styled = df.style.applymap(recommendation_style, subset=["recommendation"])
        formatters = {}
        if "final_blended_score" in df.columns:
            formatters["final_blended_score"] = "{:.1f}"
        if "valuation_risk_score" in df.columns:
            formatters["valuation_risk_score"] = "{:.0f}"
        if "implied_growth_base" in df.columns:
            formatters["implied_growth_base"] = "{:.2f}%"
        if formatters:
            styled = styled.format(formatters, na_rep="N/A")
        st.dataframe(styled, use_container_width=True, hide_index=True)

    candidate_decisions_df = build_candidate_decisions(
        trade_plans_df,
        fundamental_scores_df,
        review_journal_df,
        valuation_snapshot_df,
    )
    action_state = candidate_decisions_df["action"].astype(str).str.upper()
    recommendation_state = candidate_decisions_df["recommendation"].astype(str).str.upper()

    candidates_today = len(candidate_decisions_df)
    watch_count = int(action_state.eq("WATCH").sum())
    ready_count = int(action_state.eq("READY_IF_TRIGGERED").sum())
    fundamentally_ok_count = int(recommendation_state.eq("FUNDAMENTALLY_OK").sum())
    fundamental_block_count = int(
        recommendation_state.isin(["AVOID_FUNDAMENTAL_RISK", "DATA_INSUFFICIENT"]).sum()
    )
    open_shadow_count = count_open_shadow_positions(shadow_positions_df)
    dq_pass, dq_warn, dq_fail = data_quality_counts(data_quality_summary_df)

    st.markdown('<div class="section-title">Research Summary</div>', unsafe_allow_html=True)
    st.caption(f"Scorecard source: {scorecard_source}")
    lab_cols = st.columns(7)
    with lab_cols[0]:
        st.metric("Total Candidates", candidates_today)
    with lab_cols[1]:
        st.metric("WATCH Candidates", watch_count)
    with lab_cols[2]:
        st.metric("READY_IF_TRIGGERED", ready_count)
    with lab_cols[3]:
        st.metric("Fundamentally OK", fundamentally_ok_count)
    with lab_cols[4]:
        st.metric("Fundamental Blocks", fundamental_block_count)
    with lab_cols[5]:
        st.metric("Open Shadow Positions", open_shadow_count)
    with lab_cols[6]:
        st.metric("Data Quality FAIL", dq_fail)

    st.markdown("""
    <div style="display:flex;flex-wrap:wrap;gap:12px;margin:10px 0 6px 0;font-family:'JetBrains Mono',monospace;font-size:0.78rem;">
        <span style="color:#3FB950;">● FUNDAMENTALLY_OK</span>
        <span style="color:#D29922;">● WATCH_WITH_CAUTION</span>
        <span style="color:#F85149;">● AVOID_FUNDAMENTAL_RISK</span>
        <span style="color:#8B949E;">● DATA_INSUFFICIENT</span>
    </div>
    """, unsafe_allow_html=True)

    render_decision_table(
        "Today's Candidate Decisions",
        candidate_decisions_df,
        "No candidate decision rows available yet.",
    )

    active_watchlist_df = candidate_decisions_df[
        action_state.eq("WATCH")
        | recommendation_state.eq("WATCH_WITH_CAUTION")
    ].copy()
    render_decision_table(
        "Active Watchlist",
        active_watchlist_df,
        "No active watchlist candidates today.",
    )

    technically_ready_blocked_df = candidate_decisions_df[
        action_state.eq("READY_IF_TRIGGERED")
        & recommendation_state.isin(["AVOID_FUNDAMENTAL_RISK", "DATA_INSUFFICIENT"])
    ].copy()
    render_decision_table(
        "Technically Ready but Fundamentally Blocked",
        technically_ready_blocked_df,
        "No technically ready candidates are fundamentally blocked today.",
    )

    def valuation_style(value):
        label = str(value).upper()
        if label == "UNDERVALUED_OR_REASONABLE":
            return "color: #3FB950; font-weight: 700;"
        if label == "FAIRLY_PRICED":
            return "color: #58A6FF; font-weight: 700;"
        if label == "GROWTH_EXPECTATION_HIGH":
            return "color: #D29922; font-weight: 700;"
        if label == "GROWTH_EXPECTATION_EXTREME":
            return "color: #F85149; font-weight: 700;"
        if label in {"NOT_APPLICABLE_FINANCIALS", "DATA_INSUFFICIENT"}:
            return "color: #8B949E; font-weight: 700;"
        return ""

    def format_valuation_snapshot(df):
        cols = [
            "ticker", "sector", "industry", "valuation_classification",
            "valuation_risk_score", "implied_growth_base", "cashflow_source",
            "cashflow_yield_pct",
        ]
        if df is None or df.empty:
            return pd.DataFrame(columns=cols)
        out = df[[col for col in cols if col in df.columns]].copy()
        for col in cols:
            if col not in out.columns:
                out[col] = np.nan
        out["valuation_risk_score"] = pd.to_numeric(out["valuation_risk_score"], errors="coerce")
        out["implied_growth_base"] = pd.to_numeric(out["implied_growth_base"], errors="coerce")
        out["cashflow_yield_pct"] = pd.to_numeric(out["cashflow_yield_pct"], errors="coerce")
        return out[cols]

    def render_valuation_table(title, df, empty_message):
        st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
        if df is None or df.empty:
            st.info(empty_message)
            return
        if hasattr(df.style, "map"):
            styled = df.style.map(
                valuation_style,
                subset=["valuation_classification"],
            )
        else:
            styled = df.style.applymap(
                valuation_style,
                subset=["valuation_classification"],
            )
        styled = styled.format({
            "valuation_risk_score": "{:.0f}",
            "implied_growth_base": "{:.2f}%",
            "cashflow_yield_pct": "{:.2f}%",
        }, na_rep="N/A")
        st.dataframe(styled, use_container_width=True, hide_index=True)

    valuation_display_df = format_valuation_snapshot(valuation_snapshot_df)
    valuation_class_state = (
        valuation_display_df["valuation_classification"].fillna("").astype(str).str.upper()
        if not valuation_display_df.empty
        else pd.Series(dtype=str)
    )

    st.markdown('<div class="section-title">Valuation / Reverse DCF</div>', unsafe_allow_html=True)
    st.caption("Reverse DCF is context only. It is not a hard gate and does not trigger execution.")

    val_cols = st.columns(6)
    valuation_counts = valuation_class_state.value_counts().to_dict()
    with val_cols[0]:
        st.metric(
            "UNDERVALUED_OR_REASONABLE",
            int(valuation_counts.get("UNDERVALUED_OR_REASONABLE", 0)),
        )
    with val_cols[1]:
        st.metric("FAIRLY_PRICED", int(valuation_counts.get("FAIRLY_PRICED", 0)))
    with val_cols[2]:
        st.metric(
            "GROWTH_EXPECTATION_HIGH",
            int(valuation_counts.get("GROWTH_EXPECTATION_HIGH", 0)),
        )
    with val_cols[3]:
        st.metric(
            "GROWTH_EXPECTATION_EXTREME",
            int(valuation_counts.get("GROWTH_EXPECTATION_EXTREME", 0)),
        )
    with val_cols[4]:
        st.metric(
            "NOT_APPLICABLE_FINANCIALS",
            int(valuation_counts.get("NOT_APPLICABLE_FINANCIALS", 0)),
        )
    with val_cols[5]:
        st.metric("DATA_INSUFFICIENT", int(valuation_counts.get("DATA_INSUFFICIENT", 0)))

    render_valuation_table(
        "Reverse DCF Snapshot",
        valuation_display_df,
        "No Reverse DCF snapshot rows available yet.",
    )

    if valuation_display_df.empty:
        reasonable_df = valuation_display_df.copy()
        aggressive_df = valuation_display_df.copy()
    else:
        reasonable_df = valuation_display_df[
            valuation_class_state.eq("UNDERVALUED_OR_REASONABLE")
        ].sort_values(
            by=["valuation_risk_score", "implied_growth_base", "ticker"],
            ascending=[False, True, True],
            na_position="last",
        ).head(20)
        aggressive_df = valuation_display_df[
            valuation_class_state.isin(["GROWTH_EXPECTATION_HIGH", "GROWTH_EXPECTATION_EXTREME"])
        ].sort_values(
            by=["implied_growth_base", "ticker"],
            ascending=[False, True],
            na_position="last",
        ).head(20)

    val_left, val_right = st.columns(2)
    with val_left:
        render_valuation_table(
            "Most Reasonable Valuations",
            reasonable_df,
            "No undervalued/reasonable valuations in the current snapshot.",
        )
    with val_right:
        render_valuation_table(
            "Highest Growth Expectations",
            aggressive_df,
            "No high/extreme implied growth expectations in the current snapshot.",
        )

    with st.expander("Reverse DCF Report", expanded=False):
        if valuation_report:
            st.markdown(valuation_report)
        else:
            st.info("Reverse DCF markdown report is not available yet.")

    def render_report_table(title, df, empty_message):
        st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
        if df is None or df.empty:
            st.info(empty_message)
            return
        st.dataframe(df, use_container_width=True, hide_index=True)

    render_report_table(
        "Shadow Positions",
        shadow_positions_df,
        "No open shadow positions in the current report.",
    )

    with st.expander("Breakout Shadow Candidates Today", expanded=False):
        if breakout_today_df.empty:
            st.info("No shadow candidates available yet.")
        else:
            st.dataframe(breakout_today_df, use_container_width=True, hide_index=True)

    with st.expander("Breakout Review Summary", expanded=False):
        if review_summary_df.empty:
            st.info("No breakout review summary available yet.")
        else:
            st.dataframe(review_summary_df, use_container_width=True, hide_index=True)

    st.markdown('<div class="section-title">Data Quality</div>', unsafe_allow_html=True)
    if data_quality_summary_df.empty:
        st.info("No data quality summary available yet.")
    else:
        st.dataframe(data_quality_summary_df, use_container_width=True, hide_index=True)

    st.markdown('<div class="section-title">Breakout Daily Run Report</div>', unsafe_allow_html=True)
    if breakout_daily_report:
        st.markdown(breakout_daily_report)
    else:
        st.info("Breakout daily run report is not available yet.")

    st.markdown('<div class="section-title">Breakout Review Today</div>', unsafe_allow_html=True)
    if review_today_report:
        st.markdown(review_today_report)
    else:
        st.info("Breakout review report is not available yet.")

    st.markdown('<div class="section-title">Data Quality Report</div>', unsafe_allow_html=True)
    if data_quality_report:
        st.markdown(data_quality_report)
    else:
        st.info("Data quality report is not available yet.")

    # ── Corporate Action & Data Integrity Guard (read-only) ──────────────────
    st.markdown('<div class="section-title">🛡️ Corporate Action & Data Integrity Guard</div>', unsafe_allow_html=True)
    st.caption(
        "Research-only. Identifies data anomalies, unadjusted corporate actions, and bad OHLC that could "
        "cause false Pool B / breakout signals. Does not affect live trading."
    )

    if guard_snapshot_df is not None and not guard_snapshot_df.empty and "guard_state" in guard_snapshot_df.columns:
        if integrity_checklist_df is not None and not integrity_checklist_df.empty:
            integrity_counts = integrity_checklist_df["integrity_status"].astype(str).value_counts().to_dict()
            non_promotable = integrity_checklist_df[
                integrity_checklist_df.get("promotable", pd.Series(dtype=object)).astype(str).str.lower().ne("true")
            ]
            st.warning(
                "DATA_INTEGRITY_WARN: "
                f"{len(non_promotable)} module(s) are RESEARCH_ONLY_NOT_PROMOTABLE. "
                f"Status counts: {integrity_counts}"
            )
            show_cols = [
                col
                for col in ["module", "integrity_status", "promotable", "module_status_label", "reason_codes", "next_required_fix"]
                if col in integrity_checklist_df.columns
            ]
            st.dataframe(integrity_checklist_df[show_cols], use_container_width=True, hide_index=True)
            with st.expander("Data Integrity Promotion Checklist", expanded=False):
                if integrity_checklist_report:
                    st.markdown(integrity_checklist_report)
                else:
                    st.info("Promotion checklist markdown is not available yet.")

        guard_state_counts = guard_snapshot_df["guard_state"].value_counts().to_dict()
        blocks_now = len(
            guard_snapshot_df[
                guard_snapshot_df.get("recommended_action", pd.Series(dtype=str)) == "BLOCK_NEW_ENTRIES"
                if "recommended_action" in guard_snapshot_df.columns
                else pd.Series(False, index=guard_snapshot_df.index)
            ]
        )

        guard_metric_cols = st.columns(6)
        with guard_metric_cols[0]:
            st.metric("DATA_OK", int(guard_state_counts.get("DATA_OK", 0)))
        with guard_metric_cols[1]:
            st.metric("DATA_WARNING", int(guard_state_counts.get("DATA_WARNING", 0)))
        with guard_metric_cols[2]:
            st.metric("CORP_ACTION", int(guard_state_counts.get("CORPORATE_ACTION_RECENT", 0)))
        with guard_metric_cols[3]:
            st.metric("ADJ_UNVERIFIED", int(guard_state_counts.get("ADJUSTMENT_UNVERIFIED", 0)))
        with guard_metric_cols[4]:
            st.metric("BAD_OHLC", int(guard_state_counts.get("BAD_OHLC", 0)))
        with guard_metric_cols[5]:
            st.metric("BLOCK_NEW_ENTRIES", int(guard_state_counts.get("BLOCK_NEW_ENTRIES", 0)),
                      delta=None if blocks_now == 0 else f"{blocks_now} blocked",
                      delta_color="inverse")

        if blocks_now > 0:
            st.error(
                f"⛔ {blocks_now} symbol(s) have BLOCK_NEW_ENTRIES status. "
                "Do not trust affected symbols for new Pool B/breakout entries until reviewed."
            )

        if guard_review_queue_df is not None and not guard_review_queue_df.empty:
            st.markdown("**Manual Review Queue**")
            st.dataframe(guard_review_queue_df, use_container_width=True, hide_index=True)
        else:
            st.success("✅ No symbols in manual review queue.")

        with st.expander("Corporate Action Guard Report", expanded=False):
            if guard_report:
                st.markdown(guard_report)
            else:
                st.info("Guard markdown report is not available yet.")
    else:
        st.info("Corporate Action & Data Integrity Guard report not yet generated. Run `python research/corporate_action_data_guard.py --max-symbols 200` first.")

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 8 — STRATEGY ARENA REGISTRY (READ-ONLY)
# ═══════════════════════════════════════════════════════════════════════════════

with tab8:
    st.markdown("#### Strategy Arena Registry")
    st.caption(
        "Read-only tournament control table for inspecting strategy candidates, "
        "governance blockers, adapters, and research priorities."
    )
    st.error(
        "This dashboard is research-only and does not authorize live trading, "
        "broker execution, tiny paper, or production routing."
    )

    arena_report_errors = [
        error
        for error in [
            arena_registry_err,
            arena_family_taxonomy_err,
            arena_readiness_matrix_err,
            arena_adapter_backlog_err,
            arena_governance_blockers_err,
            arena_priority_queue_err,
            arena_registry_readiness_err,
        ]
        if error
    ]
    arena_required_columns = {
        "strategy_id",
        "family",
        "current_status",
        "arena_rank_eligible",
        "promotion_eligible",
        "priority",
        "blockers",
        "exact_next_task",
    }
    arena_missing_columns = sorted(arena_required_columns - set(arena_registry_df.columns))

    if arena_report_errors or arena_registry_df.empty or arena_missing_columns:
        st.warning(
            "Arena registry reports are missing or incomplete. Run "
            "`python research/arena_candidate_registry_expansion.py`, then refresh this page."
        )
        if arena_report_errors:
            with st.expander("Missing or unreadable report details", expanded=False):
                for error in arena_report_errors:
                    st.code(error)
        if arena_missing_columns:
            st.code("Missing registry columns: " + ", ".join(arena_missing_columns))
    else:
        if st.button("Refresh registry reports", key="arena_registry_refresh"):
            st.rerun()

        st.markdown("---")
        st.markdown("#### PA52 Prospective OOS Monitor")
        st.caption(
            "Fresh post-freeze evidence tracker for the frozen PA52 primary and "
            "Router C WATCH alternate."
        )
        st.error(
            "Research-only monitor. It does not authorize live trading, broker "
            "execution, tiny paper, or production routing."
        )

        pa52_monitor_errors = [
            error
            for error in [
                pa52_prospective_readiness_err,
                pa52_prospective_sample_err,
                pa52_prospective_primary_err,
                pa52_prospective_router_c_err,
                pa52_prospective_thresholds_err,
            ]
            if error
        ]
        pa52_required_columns = {
            "latest_available_data_date",
            "freeze_date",
            "eligible_trade_count",
            "eligible_day_count",
            "sample_status",
            "recertification_ready",
            "final_monitor_label",
            "exact_next_task",
        }
        pa52_missing_columns = sorted(
            pa52_required_columns - set(pa52_prospective_readiness_df.columns)
        )

        if (
            pa52_monitor_errors
            or pa52_prospective_readiness_df.empty
            or pa52_missing_columns
        ):
            st.warning(
                "PA52 prospective OOS monitor reports are missing or incomplete. Run "
                "`python research/price_action_52w_prospective_oos_monitor.py`, "
                "then refresh this page."
            )
            if pa52_monitor_errors:
                with st.expander(
                    "Missing or unreadable PA52 monitor details", expanded=False
                ):
                    for error in pa52_monitor_errors:
                        st.code(error)
            if pa52_missing_columns:
                st.code(
                    "Missing PA52 monitor columns: "
                    + ", ".join(pa52_missing_columns)
                )
        else:
            if st.button(
                "Refresh PA52 prospective OOS reports",
                key="pa52_prospective_oos_refresh",
            ):
                st.rerun()

            pa52_readiness = pa52_prospective_readiness_df.iloc[0].to_dict()
            pa52_sample = (
                pa52_prospective_sample_df.iloc[0].to_dict()
                if not pa52_prospective_sample_df.empty
                else {}
            )
            pa52_latest_date = str(
                pa52_readiness.get("latest_available_data_date", "UNAVAILABLE")
            )
            pa52_freeze_date = str(pa52_readiness.get("freeze_date", "UNAVAILABLE"))
            pa52_first_eligible = str(
                pa52_sample.get("first_eligible_oos_date", "UNAVAILABLE")
            )
            pa52_eligible_days = int(
                safe_float(pa52_readiness.get("eligible_day_count", 0))
            )
            pa52_eligible_trades = int(
                safe_float(pa52_readiness.get("eligible_trade_count", 0))
            )
            pa52_sample_status = str(
                pa52_readiness.get("sample_status", "UNAVAILABLE")
            )
            pa52_recertification_ready = str(
                pa52_readiness.get("recertification_ready", False)
            )
            pa52_final_label = str(
                pa52_readiness.get("final_monitor_label", "UNAVAILABLE")
            )
            pa52_exact_next_task = str(
                pa52_readiness.get("exact_next_task", "UNAVAILABLE")
            )

            pa52_cards_a = st.columns(5)
            pa52_cards_a[0].metric("Latest data", pa52_latest_date)
            pa52_cards_a[1].metric("Freeze date", pa52_freeze_date)
            pa52_cards_a[2].metric("First eligible", pa52_first_eligible)
            pa52_cards_a[3].metric("Eligible days", pa52_eligible_days)
            pa52_cards_a[4].metric("Eligible trades", pa52_eligible_trades)

            pa52_cards_b = st.columns(3)
            pa52_cards_b[0].metric("Sample status", pa52_sample_status)
            pa52_cards_b[1].metric(
                "Recertification ready", pa52_recertification_ready
            )
            pa52_cards_b[2].metric("Final monitor label", pa52_final_label)

            if pa52_sample_status == "INSUFFICIENT_SAMPLE":
                st.warning(
                    "PA52 prospective OOS sample is insufficient. Continue accumulating "
                    "fresh observations from 2026-06-22 onward before recertification."
                )
            elif pa52_sample_status == "PRELIMINARY_WATCH":
                st.warning(
                    "PA52 prospective evidence reached a preliminary threshold, but "
                    "the primary and Router C comparison is not recertification-ready."
                )
            elif pa52_sample_status == "RECERTIFICATION_READY":
                st.success(
                    "PA52 prospective evidence is ready for research recertification. "
                    "This does not grant promotion or execution permission."
                )

            st.info(f"Exact next task: `{pa52_exact_next_task}`")

            def render_pa52_monitor_table(title, frame, key, empty_message):
                if frame is None or frame.empty:
                    st.info(empty_message)
                    return
                with st.expander(title, expanded=True):
                    st.dataframe(frame, use_container_width=True, hide_index=True)
                    st.download_button(
                        f"Download {title} CSV",
                        data=frame.to_csv(index=False).encode("utf-8"),
                        file_name=f"{key}.csv",
                        mime="text/csv",
                        key=f"pa52_monitor_download_{key}",
                    )

            render_pa52_monitor_table(
                "Primary PA52 tracking",
                pa52_prospective_primary_df,
                "pa52_prospective_primary_tracking",
                "Primary PA52 tracking is unavailable.",
            )
            render_pa52_monitor_table(
                "Router C tracking",
                pa52_prospective_router_c_df,
                "pa52_prospective_router_c_tracking",
                "Router C tracking is unavailable.",
            )
            render_pa52_monitor_table(
                "Prospective OOS decision thresholds",
                pa52_prospective_thresholds_df,
                "pa52_prospective_decision_thresholds",
                "Prospective OOS decision thresholds are unavailable.",
            )

        st.markdown("---")
        readiness_row = (
            arena_registry_readiness_df.iloc[0].to_dict()
            if not arena_registry_readiness_df.empty
            else {}
        )

        def arena_count(column, label):
            if column not in arena_registry_df.columns:
                return 0
            return int(arena_registry_df[column].astype(str).eq(label).sum())

        candidate_count = int(readiness_row.get("candidate_count", len(arena_registry_df)))
        family_count = (
            len(arena_family_taxonomy_df)
            if not arena_family_taxonomy_df.empty
            else int(arena_registry_df["family"].nunique())
        )
        rank_ready_count = int(
            readiness_row.get(
                "rank_ready_count", arena_count("current_status", "RANK_READY_SHADOW")
            )
        )
        watch_count = int(
            readiness_row.get(
                "watch_count", arena_count("current_status", "WATCH_ALTERNATE")
            )
        )
        blocked_count = int(
            readiness_row.get(
                "governance_blocked_count",
                arena_registry_df["current_status"]
                .astype(str)
                .isin(["GOVERNANCE_BLOCKED", "PIT_BLOCKED"])
                .sum(),
            )
        )
        p0_count = int(readiness_row.get("p0_count", arena_count("priority", "P0")))
        p1_count = int(readiness_row.get("p1_count", arena_count("priority", "P1")))
        final_registry_label = str(
            readiness_row.get("final_registry_label", "REGISTRY_LABEL_UNAVAILABLE")
        )
        recommended_next_task = str(
            readiness_row.get("recommended_next_task", "NEXT_TASK_UNAVAILABLE")
        )

        summary_a = st.columns(7)
        summary_a[0].metric("Candidates", candidate_count)
        summary_a[1].metric("Families", family_count)
        summary_a[2].metric("Rank-ready", rank_ready_count)
        summary_a[3].metric("WATCH", watch_count)
        summary_a[4].metric("Governance/PIT blocked", blocked_count)
        summary_a[5].metric("P0", p0_count)
        summary_a[6].metric("P1", p1_count)

        summary_b = st.columns(2)
        summary_b[0].metric("Final registry label", final_registry_label)
        summary_b[1].metric("Recommended next task", recommended_next_task)

        permission_cols = st.columns(4)
        permission_cols[0].metric("Promotion", "BLOCKED")
        permission_cols[1].metric("Tiny paper", "BLOCKED")
        permission_cols[2].metric("Production", "BLOCKED")
        permission_cols[3].metric("Live router", "BLOCKED")
        st.warning(
            "All registry candidates remain blocked from promotion, tiny paper, "
            "production use, and live routing."
        )

        priority_options = sorted(arena_registry_df["priority"].dropna().astype(str).unique())
        family_options = sorted(arena_registry_df["family"].dropna().astype(str).unique())
        status_options = sorted(
            arena_registry_df["current_status"].dropna().astype(str).unique()
        )
        blocker_options = (
            sorted(
                arena_governance_blockers_df["blocker_category"]
                .dropna()
                .astype(str)
                .unique()
            )
            if "blocker_category" in arena_governance_blockers_df.columns
            else []
        )

        st.markdown('<div class="section-title">Registry Filters</div>', unsafe_allow_html=True)
        filter_row_1 = st.columns(3)
        selected_priorities = filter_row_1[0].multiselect(
            "Priority", priority_options, default=priority_options, key="arena_priority_filter"
        )
        selected_families = filter_row_1[1].multiselect(
            "Family", family_options, default=family_options, key="arena_family_filter"
        )
        selected_statuses = filter_row_1[2].multiselect(
            "Status", status_options, default=status_options, key="arena_status_filter"
        )

        filter_row_2 = st.columns(3)
        selected_rank_eligible = filter_row_2[0].selectbox(
            "Arena rank eligible", ["All", "True", "False"], key="arena_rank_filter"
        )
        selected_promotion_eligible = filter_row_2[1].selectbox(
            "Promotion eligible", ["All", "True", "False"], key="arena_promotion_filter"
        )
        selected_blockers = filter_row_2[2].multiselect(
            "Blocker type", blocker_options, default=[], key="arena_blocker_filter"
        )

        filtered_registry = arena_registry_df.copy()
        filtered_registry = filtered_registry[
            filtered_registry["priority"].astype(str).isin(selected_priorities)
            & filtered_registry["family"].astype(str).isin(selected_families)
            & filtered_registry["current_status"].astype(str).isin(selected_statuses)
        ]
        if selected_rank_eligible != "All":
            filtered_registry = filtered_registry[
                filtered_registry["arena_rank_eligible"]
                .astype(str)
                .str.lower()
                .eq(selected_rank_eligible.lower())
            ]
        if selected_promotion_eligible != "All":
            filtered_registry = filtered_registry[
                filtered_registry["promotion_eligible"]
                .astype(str)
                .str.lower()
                .eq(selected_promotion_eligible.lower())
            ]
        if selected_blockers and not arena_governance_blockers_df.empty:
            blocker_ids = arena_governance_blockers_df[
                arena_governance_blockers_df["blocker_category"]
                .astype(str)
                .isin(selected_blockers)
            ]["strategy_id"].astype(str)
            filtered_registry = filtered_registry[
                filtered_registry["strategy_id"].astype(str).isin(blocker_ids)
            ]

        def render_arena_table(title, frame, key, empty_message):
            st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
            if frame is None or frame.empty:
                st.info(empty_message)
                return
            with st.expander(f"Expand {title}", expanded=True):
                st.dataframe(frame, use_container_width=True, hide_index=True)
                st.download_button(
                    f"Download displayed {title} CSV",
                    data=frame.to_csv(index=False).encode("utf-8"),
                    file_name=f"{key}.csv",
                    mime="text/csv",
                    key=f"arena_download_{key}",
                )

        render_arena_table(
            "Top Priority Queue",
            arena_priority_queue_df.head(15),
            "arena_top_priority_queue",
            "Priority queue is unavailable.",
        )
        render_arena_table(
            "Rank-ready Shadow Candidates",
            arena_registry_df[
                arena_registry_df["current_status"].astype(str).eq("RANK_READY_SHADOW")
            ],
            "arena_rank_ready_shadow",
            "No rank-ready shadow candidates.",
        )
        render_arena_table(
            "WATCH Alternates",
            arena_registry_df[
                arena_registry_df["current_status"].astype(str).eq("WATCH_ALTERNATE")
            ],
            "arena_watch_alternates",
            "No WATCH alternates.",
        )
        render_arena_table(
            "Governance/PIT Blocked Candidates",
            arena_registry_df[
                arena_registry_df["current_status"]
                .astype(str)
                .isin(["GOVERNANCE_BLOCKED", "PIT_BLOCKED"])
            ],
            "arena_governance_pit_blocked",
            "No governance/PIT blocked candidates.",
        )
        render_arena_table(
            "Adapter Backlog",
            arena_adapter_backlog_df,
            "arena_adapter_backlog",
            "Adapter backlog is unavailable.",
        )
        render_arena_table(
            f"Full Candidate Registry — {len(filtered_registry)} displayed",
            filtered_registry,
            "arena_candidate_registry_filtered",
            "No candidates match the selected filters.",
        )


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 4 — SIDEBAR: MANUAL OVERRIDES
# ═══════════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown("""
    <div style="padding:12px 0 16px 0;">
        <div style="font-family:'Inter',sans-serif;font-size:1.1rem;font-weight:800;
                    background:linear-gradient(90deg,#58A6FF,#56D4DD);
                    -webkit-background-clip:text;-webkit-text-fill-color:transparent;">
            🎯 Control Panel
        </div>
        <div style="font-size:0.7rem;color:#484F58;font-family:'JetBrains Mono',monospace;">
            Quant Sniper v8 · Manual Overrides
        </div>
    </div>
    """, unsafe_allow_html=True)

    snapshot_status = "enabled" if DASHBOARD_WRITE_SNAPSHOT else "disabled"
    st.caption(f"Dashboard write snapshot: {snapshot_status}")

    st.markdown("---")

    # Market Notes
    st.markdown("##### 📝 Market Notes")
    existing_notes = market_notes.get("notes", "")
    new_notes = st.text_area(
        "Jenil's Market Notes",
        value=existing_notes,
        height=120,
        placeholder="Write your market observations here...",
        label_visibility="collapsed",
    )
    if st.button("💾 Save Notes", use_container_width=True):
        notes_data = {
            "notes": new_notes,
            "updated_at": datetime.now(IST).isoformat(),
            "updated_by": "Jenil (Manual)",
        }
        save_json(os.path.join(BASE, "market_notes.json"), notes_data)
        st.success("Notes saved!")
        st.rerun()

    st.markdown("---")

    # Manual Veto
    st.markdown("##### 🚫 Manual Stock Veto")
    veto_ticker = st.text_input(
        "Blacklist a ticker",
        placeholder="e.g. YESBANK",
        label_visibility="collapsed",
    )
    if st.button("⛔ Add to Blacklist", use_container_width=True) and veto_ticker:
        bl = load_json(os.path.join(BASE, "manipulation_blacklist.json"))
        stocks = bl.get("stocks", {})
        stocks[veto_ticker.upper()] = {
            "flagged_date": datetime.now(IST).isoformat()[:10],
            "expires": (datetime.now(IST) + timedelta(days=30)).isoformat()[:10],
            "reason": "Manual veto by Jenil",
        }
        bl["stocks"] = stocks
        bl["updated_at"] = datetime.now(IST).isoformat()
        save_json(os.path.join(BASE, "manipulation_blacklist.json"), bl)
        st.success(f"🚫 {veto_ticker.upper()} blacklisted for 30 days")
        st.rerun()

    st.markdown("---")

    # Quick actions
    st.markdown("##### ⚡ Quick Actions")
    if st.button("🔄 Force Regime Refresh", use_container_width=True):
        st.info("Run: `python regime_manager.py --force`")

    if st.button("🧠 Run Sentiment Engine", use_container_width=True):
        st.info("Run: `python sentiment_engine.py --run`")

    st.markdown("---")

    # System info
    st.markdown(f"""
    <div style="font-size:0.68rem;color:#484F58;font-family:'JetBrains Mono',monospace;line-height:1.8;">
        <div>Python {sys.version.split()[0]}</div>
        <div>Streamlit {st.__version__}</div>
        <div>Last scan: {dip_status.get('last_scan', 'N/A')}</div>
        <div>Scan count: {dip_status.get('scan_count', 0)}</div>
    </div>
    """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 5 — FOOTER
# ═══════════════════════════════════════════════════════════════════════════════

st.markdown(f"""
<div class="footer">
    <div style="margin-bottom:6px;">
        <span style="color:#58A6FF;font-weight:600;">Quant Sniper Dynamic v8</span>
        <span style="color:#484F58;"> · Built by Jenil (IITRAM, Ahmedabad)</span>
    </div>
    <div>
        ⚠️ PAPER TRADING ONLY — This system uses simulated trades for research and education.
        No real money is deployed. Past performance does not guarantee future results.
    </div>
    <div style="margin-top:4px;">
        Last refreshed: {now_ist.strftime("%d %b %Y %H:%M:%S IST")}
        &nbsp;·&nbsp; Auto-refresh: 5 min
    </div>
</div>
""", unsafe_allow_html=True)

# ─── Auto-refresh every 5 minutes ──────────────────────────────────────────
st.markdown("""
<script>
    setTimeout(function() {
        window.location.reload();
    }, 300000);  // 5 minutes = 300,000 ms
</script>
""", unsafe_allow_html=True)
