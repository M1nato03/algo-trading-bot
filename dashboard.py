import streamlit as st
import json
import pandas as pd
import os
from datetime import datetime, date

# ─────────────────────────────────────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Quant Sniper | Dashboard",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ─────────────────────────────────────────────────────────────────────────────
# CUSTOM CSS  – dark, clean terminal aesthetic
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap');

/* Base */
html, body, [class*='css'] {
    font-family: 'Inter', sans-serif;
    background-color: #0d1117;
    color: #e6edf3;
}

/* Header bar */
.header-bar {
    background: linear-gradient(135deg, #161b22 0%, #1a2236 100%);
    border: 1px solid #30363d;
    border-radius: 12px;
    padding: 20px 28px;
    margin-bottom: 24px;
    display: flex;
    align-items: center;
    gap: 16px;
}
.header-title {
    font-size: 1.7rem;
    font-weight: 700;
    background: linear-gradient(90deg, #58a6ff, #79c0ff);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    letter-spacing: -0.5px;
}
.header-sub {
    font-size: 0.8rem;
    color: #8b949e;
    font-family: 'JetBrains Mono', monospace;
    margin-top: 2px;
}

/* Metric cards */
.metric-card {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 10px;
    padding: 18px 20px;
    text-align: center;
    transition: border-color 0.2s;
}
.metric-card:hover { border-color: #58a6ff; }
.metric-label {
    font-size: 0.72rem;
    color: #8b949e;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    font-weight: 600;
    margin-bottom: 6px;
}
.metric-value {
    font-size: 1.6rem;
    font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
    line-height: 1.1;
}
.metric-value.green { color: #3fb950; }
.metric-value.red   { color: #f85149; }
.metric-value.blue  { color: #58a6ff; }
.metric-value.yellow{ color: #d29922; }
.metric-sub {
    font-size: 0.7rem;
    color: #8b949e;
    margin-top: 4px;
}

/* Section headers */
.section-title {
    font-size: 0.85rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: #8b949e;
    margin: 24px 0 12px 0;
    display: flex;
    align-items: center;
    gap: 8px;
}
.section-title::after {
    content: '';
    flex: 1;
    height: 1px;
    background: #21262d;
}

/* Regime badge */
.regime-badge {
    display: inline-block;
    padding: 6px 14px;
    border-radius: 20px;
    font-size: 0.78rem;
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
    letter-spacing: 0.5px;
}
.regime-bear  { background: rgba(248,81,73,0.15); border: 1px solid #f85149; color: #f85149; }
.regime-bull  { background: rgba(63,185,80,0.15); border: 1px solid #3fb950; color: #3fb950; }

/* Trade history cards */
.trade-card {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 8px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.trade-buy  { border-left: 3px solid #3fb950; }
.trade-sell { border-left: 3px solid #f85149; }

/* Severity badge */
.sev-critical { background: rgba(248,81,73,0.18); color: #f85149; border: 1px solid #f85149; }
.sev-high     { background: rgba(210,153,34,0.18); color: #d29922; border: 1px solid #d29922; }
.sev-medium   { background: rgba(88,166,255,0.15); color: #58a6ff; border: 1px solid #58a6ff; }
.sev-badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.5px;
    font-family: 'JetBrains Mono', monospace;
}

/* Hide streamlit chrome */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}
.block-container { padding-top: 1.5rem; }

/* Dataframe styling override */
div[data-testid="stDataFrame"] > div {
    border: 1px solid #30363d !important;
    border-radius: 8px;
    overflow: hidden;
}
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def load_json(path):
    """Load a JSON file; return None if missing or invalid."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None

def fmt_inr(val):
    """Format a number in Indian style with ₹ prefix."""
    try:
        val = float(val)
        if abs(val) >= 1e7:
            return f"₹{val/1e7:.2f} Cr"
        elif abs(val) >= 1e5:
            return f"₹{val/1e5:.2f} L"
        else:
            return f"₹{val:,.2f}"
    except Exception:
        return str(val)

def days_since(date_str):
    """Return number of days since a date string YYYY-MM-DD."""
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        return (date.today() - d).days
    except Exception:
        return None

def next_rebalance_info(last_rebalance_str, cycle_days=63):
    """Return (days_left, next_date_str) for the next rebalance."""
    try:
        last = datetime.strptime(last_rebalance_str, "%Y-%m-%d").date()
        next_r = last + pd.Timedelta(days=cycle_days)
        days_left = (next_r - date.today()).days
        return max(days_left, 0), next_r.strftime("%d %b %Y")
    except Exception:
        return None, "N/A"


# ─────────────────────────────────────────────────────────────────────────────
# LOAD ALL DATA
# ─────────────────────────────────────────────────────────────────────────────
BASE = os.path.dirname(os.path.abspath(__file__))

paper_trades    = load_json(os.path.join(BASE, "paper_trades.json"))
portfolio_summ  = load_json(os.path.join(BASE, "portfolio_summary.json"))
universe        = load_json(os.path.join(BASE, "approved_universe.json"))
anomalies       = load_json(os.path.join(BASE, "anomalies.json"))
kelly_data      = load_json(os.path.join(BASE, "kelly_analysis.json"))
dip_buyer_data  = load_json(os.path.join(BASE, "dip_buyer_status.json"))  # Pool B — generated by bear_dip_buyer_v4.py


# ─────────────────────────────────────────────────────────────────────────────
# HEADER
# ─────────────────────────────────────────────────────────────────────────────
last_updated = datetime.now().strftime("%d %b %Y, %H:%M IST")
st.markdown(f"""
<div class="header-bar">
    <div>
        <div class="header-title">🎯 Quant Sniper Dashboard</div>
        <div class="header-sub">
            NSE India · RF Sniper v5 (Threshold 0.60) · Last loaded: {last_updated}
        </div>
    </div>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1 ── PORTFOLIO KPI CARDS  (Dual-Pool Architecture)
# ─────────────────────────────────────────────────────────────────────────────
st.markdown('<div class="section-title">📊 Portfolio Overview — Dual Pool</div>', unsafe_allow_html=True)

# ── Pool A equity math (paper_trader.py) ─────────────────────────────────────
STARTING_CAPITAL_A = 5_00_000.0

all_trades = paper_trades.get("trade_history", []) if paper_trades else []
realised_pnl = sum(
    t.get("pnl", 0) for t in all_trades
    if t.get("exit_price") is not None
)
open_positions = paper_trades.get("positions", {}) if paper_trades else {}
active_holdings_value = sum(
    pos.get("shares", 0) * pos.get("entry_price", 0)
    for pos in open_positions.values()
) if isinstance(open_positions, dict) else 0.0
active_pos = len(open_positions) if isinstance(open_positions, dict) else 0

# BUG FIX (HR-5): Old model derived equity as STARTING_CAPITAL + realised PnL
# ignoring any cash the strategy had actually recorded, making all KPIs wrong.
# Fix: read the actual cash balance from paper_trades, then add mark-to-market
# value of open positions to arrive at true current equity.
available_cash = float(paper_trades.get("cash", STARTING_CAPITAL_A)) if paper_trades else STARTING_CAPITAL_A
pool_a_equity  = available_cash + active_holdings_value
total_ret_a    = ((pool_a_equity - STARTING_CAPITAL_A) / STARTING_CAPITAL_A) * 100
equity = pool_a_equity
cash   = available_cash

# ── Pool B equity (pool_b_scanner.py — Bear Market Dip Buyer) ─────────────────
STARTING_CAPITAL_B = 1_50_000.0
if dip_buyer_data:
    pool_b_equity = dip_buyer_data.get("current_equity", STARTING_CAPITAL_B)
else:
    pool_b_equity = STARTING_CAPITAL_B
total_ret_b = ((pool_b_equity - STARTING_CAPITAL_B) / STARTING_CAPITAL_B) * 100
total_equity = pool_a_equity + pool_b_equity

# ── Win rate ──────────────────────────────────────────────────────────────────
win_rate = 0.0
if portfolio_summ and portfolio_summ.get("win_rate", 0.0):
    win_rate = portfolio_summ.get("win_rate", 0.0)
else:
    sells = [t for t in all_trades if t.get("action") == "SELL"]
    if sells:
        wins     = sum(1 for t in sells if t.get("pnl", 0) > 0)
        win_rate = (wins / len(sells)) * 100

last_rebal = paper_trades.get("last_rebalance", "") if paper_trades else ""
days_left, next_date_str = next_rebalance_info(last_rebal)

# ── 5 KPI cards ──────────────────────────────────────────────────────────────
c1, c2, c3, c4, c5 = st.columns(5)

with c1:
    st.markdown(f"""
    <div class="metric-card">
      <div class="metric-label">Total Equity</div>
      <div class="metric-value blue">{fmt_inr(total_equity)}</div>
      <div class="metric-sub">Pool A + Pool B combined</div>
    </div>""", unsafe_allow_html=True)

with c2:
    color_a = "green" if total_ret_a >= 0 else "red"
    sign_a  = "+" if total_ret_a >= 0 else ""
    st.markdown(f"""
    <div class="metric-card">
      <div class="metric-label">Pool A Equity</div>
      <div class="metric-value {color_a}">{fmt_inr(pool_a_equity)}</div>
      <div class="metric-sub">{sign_a}{total_ret_a:.2f}% · Momentum / Gold-Debt</div>
    </div>""", unsafe_allow_html=True)

with c3:
    color_b = "green" if total_ret_b >= 0 else "red"
    sign_b  = "+" if total_ret_b >= 0 else ""
    st.markdown(f"""
    <div class="metric-card">
      <div class="metric-label">Pool B Equity</div>
      <div class="metric-value {color_b}">{fmt_inr(pool_b_equity)}</div>
      <div class="metric-sub">{sign_b}{total_ret_b:.2f}% · Pool B Scanner (Bear Regime)</div>
    </div>""", unsafe_allow_html=True)

with c4:
    wr_color = "green" if win_rate >= 55 else ("yellow" if win_rate >= 45 else "red")
    st.markdown(f"""
    <div class="metric-card">
      <div class="metric-label">Win Rate</div>
      <div class="metric-value {wr_color}">{win_rate:.1f}%</div>
      <div class="metric-sub">Pool A closed trades</div>
    </div>""", unsafe_allow_html=True)

with c5:
    dl_color = "green" if days_left and days_left > 14 else "yellow"
    st.markdown(f"""
    <div class="metric-card">
      <div class="metric-label">Next Rebalance</div>
      <div class="metric-value {dl_color}">{days_left if days_left is not None else 'N/A'} days</div>
      <div class="metric-sub">{next_date_str}</div>
    </div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)



tab_a, tab_b, tab_system = st.tabs(["🛡️ Pool A (Momentum)", "🐻 Pool B (Mean Reversion)", "⚙️ System Data"])

with tab_a:
    # ─────────────────────────────────────────────────────────────────────────────
    # SECTION 2 ── POOL A: MARKET REGIME & CORE ENGINE
    # ─────────────────────────────────────────────────────────────────────────────
    st.markdown('<div class="section-title">🌍 Pool A: Market Regime &amp; Core Engine</div>', unsafe_allow_html=True)

    # Determine regime: prefer master_regime.json (Single Source of Truth)
    # Fall back to daily_prices.json, then paper_trades, then safe defaults.
    master_regime  = load_json(os.path.join(BASE, "master_regime.json"))
    daily_prices   = load_json(os.path.join(BASE, "daily_prices.json"))

    if master_regime and master_regime.get("regime"):
        regime_str = master_regime.get("regime", "BULL")
        nifty_val  = master_regime.get("nifty", 0)
        sma_val    = master_regime.get("sma200", 0)
        gap_pct    = master_regime.get("gap_pct", 0)
    elif daily_prices and daily_prices.get("latest", {}).get("regime"):
        _r         = daily_prices["latest"]["regime"]
        regime_str = _r.get("regime", "BULL")
        nifty_val  = _r.get("nifty", 0)
        sma_val    = _r.get("sma200", 0)
        gap_pct    = _r.get("gap_pct", 0)
    else:
        regime_str = paper_trades.get("regime", "BULL") if paper_trades else "BULL"
        nifty_val  = 0
        sma_val    = 0
        gap_pct    = 0

    is_bull = (regime_str.upper() == "BULL")

    r_col, cash_col = st.columns([2, 1])

    with r_col:
        if is_bull:
            # ── BULL: show active momentum positions ─────────────────────────────
            st.markdown(f"""
            <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:18px 20px;">
                <span class="regime-badge regime-bull">🟢 BULL — ML Sniper ACTIVE</span>
                <p style="color:#8b949e;font-size:0.78rem;margin-top:10px;">
                NIFTY 50 is trading <strong>above</strong> its 200-SMA
                {f'(NIFTY {nifty_val:,.0f} vs SMA {sma_val:,.0f} · {gap_pct:+.2f}%)' if nifty_val else ''}.
                Momentum engine is firing and filtering with strict <strong>0.60 probability</strong> ML models. Top-6 inverse-vol positions active.
                </p>
            </div>
            """, unsafe_allow_html=True)
            # Show current momentum positions from paper_trades
            if open_positions:
                st.markdown("**Active Momentum Positions (Pool A)**")
                pos_rows = []
                for ticker, pos in (open_positions.items() if isinstance(open_positions, dict) else []):
                    pos_rows.append({
                        "Symbol":    ticker,
                        "Shares":    pos.get("shares", 0),
                        "Entry ₹":   round(pos.get("entry_price", 0), 2),
                        "Value ₹":   round(pos.get("shares", 0) * pos.get("entry_price", 0), 2),
                    })
                if pos_rows:
                    st.dataframe(pd.DataFrame(pos_rows), hide_index=True, use_container_width=True)
            else:
                st.info("No open positions in paper_trades.json.")
        else:
            # ── BEAR: show 70/30 defensive allocation card ────────────────────────
            st.markdown(f"""
            <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:18px 20px;">
                <span class="regime-badge regime-bear">🔴 BEAR — Defensive Rotation ACTIVE</span>
                <p style="color:#8b949e;font-size:0.78rem;margin-top:10px;">
                NIFTY 50 is trading <strong>below</strong> its 200-SMA
                {f'(NIFTY {nifty_val:,.0f} vs SMA {sma_val:,.0f} · {gap_pct:+.2f}%)' if nifty_val else ''}.
                ML Sniper is offline. Capital rotated to safe-haven assets.
                </p>
                <div style="display:flex;gap:12px;margin-top:14px;">
                    <div style="flex:1;background:#0d1117;border:1px solid #3fb950;border-radius:8px;padding:14px;text-align:center;">
                        <div style="font-size:0.68rem;color:#8b949e;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px;">Allocation 1</div>
                        <div style="font-size:1.2rem;font-weight:700;font-family:'JetBrains Mono',monospace;color:#3fb950;">70%</div>
                        <div style="font-size:0.82rem;color:#e6edf3;font-weight:600;margin-top:4px;">GOLDBEES.NS</div>
                        <div style="font-size:0.68rem;color:#8b949e;margin-top:2px;">Gold ETF — Safe Haven</div>
                    </div>
                    <div style="flex:1;background:#0d1117;border:1px solid #58a6ff;border-radius:8px;padding:14px;text-align:center;">
                        <div style="font-size:0.68rem;color:#8b949e;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px;">Allocation 2</div>
                        <div style="font-size:1.2rem;font-weight:700;font-family:'JetBrains Mono',monospace;color:#58a6ff;">30%</div>
                        <div style="font-size:0.82rem;color:#e6edf3;font-weight:600;margin-top:4px;">EBBETF0430.NS</div>
                        <div style="font-size:0.68rem;color:#8b949e;margin-top:2px;">Bharat Bond 2030 — Debt</div>
                    </div>
                    <div style="flex:1;background:#0d1117;border:1px solid #30363d;border-radius:8px;padding:14px;text-align:center;">
                        <div style="font-size:0.68rem;color:#8b949e;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px;">Avg Return</div>
                        <div style="font-size:1.2rem;font-weight:700;font-family:'JetBrains Mono',monospace;color:#d29922;">+5.66%</div>
                        <div style="font-size:0.68rem;color:#8b949e;margin-top:4px;">3-period walk-forward avg</div>
                        <div style="font-size:0.68rem;color:#8b949e;margin-top:2px;">Max DD: 7.75%</div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

    with cash_col:
        st.markdown('<div class="section-title">💰 Pool A Cash</div>', unsafe_allow_html=True)
        cash_pct = (available_cash / pool_a_equity * 100) if pool_a_equity > 0 else 100
        st.markdown(f"""
        <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:18px 20px;height:140px;">
            <div class="metric-label">Available Cash</div>
            <div class="metric-value blue" style="font-size:1.4rem;">{fmt_inr(cash)}</div>
            <div class="metric-sub" style="margin-top:6px;">{cash_pct:.1f}% of Pool A in cash</div>
            <div class="metric-sub" style="margin-top:4px;">Momentum positions: {active_pos}</div>
        </div>
        """, unsafe_allow_html=True)

    # ── Regime Confirmation Status Panel (v2 — edge-case awareness) ──
    st.markdown('<div class="section-title">🔍 Regime Confirmation Engine</div>', unsafe_allow_html=True)

    # Pull confirmation fields from master_regime.json (written by regime_manager v2)
    conf_count   = master_regime.get("confirmation_count", 0) if master_regime else 0
    pending_reg  = master_regime.get("pending_regime")        if master_regime else None
    regime_warn  = master_regime.get("warning")               if master_regime else None
    regime_src   = master_regime.get("source", "cache")       if master_regime else "cache"
    regime_ts    = master_regime.get("timestamp", "N/A")      if master_regime else "N/A"
    regime_chg   = master_regime.get("regime_changed", False) if master_regime else False

    # Stale-data check: parse timestamp and warn if >3 calendar days old
    _stale_warn = None
    try:
        import pytz
        _ist = pytz.timezone("Asia/Kolkata")
        from datetime import timezone
        _ts  = datetime.fromisoformat(regime_ts)
        if _ts.tzinfo is None:
            _ts = _ist.localize(_ts)
        _days_old = (datetime.now(_ist) - _ts).days
        if _days_old > 3:
            _stale_warn = f"⚠️ Regime data is {_days_old} days old — run regime_manager.py --force to refresh."
    except Exception:
        _days_old = None

    conf_max   = 2  # CONFIRMATION_DAYS constant from regime_manager
    conf_pct   = min((conf_count / conf_max) * 100, 100)
    conf_color = "#3fb950" if not pending_reg else "#d29922"

    # Confirmation progress bar
    rc1, rc2, rc3 = st.columns(3)
    with rc1:
        status_label = "Stable" if not pending_reg else f"Pending {pending_reg}"
        status_color = "#3fb950" if not pending_reg else "#d29922"
        st.markdown(f'''
        <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:16px 18px;">
            <div class="metric-label">Confirmation Status</div>
            <div style="font-size:1rem;font-weight:700;color:{status_color};font-family:\\'JetBrains Mono\\',monospace;margin-top:4px;">{status_label}</div>
            <div style="background:#21262d;border-radius:4px;height:5px;margin-top:10px;overflow:hidden;">
                <div style="background:{conf_color};height:5px;width:{conf_pct:.0f}%;border-radius:4px;transition:width 0.3s;"></div>
            </div>
            <div class="metric-sub" style="margin-top:5px;">{conf_count}/{conf_max} days confirmed</div>
        </div>
        ''', unsafe_allow_html=True)
    with rc2:
        data_age  = f"{_days_old}d old" if _days_old is not None else "N/A"
        age_color = "#f85149" if (_days_old or 0) > 3 else "#3fb950" if (_days_old or 0) == 0 else "#d29922"
        st.markdown(f'''
        <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:16px 18px;">
            <div class="metric-label">Data Freshness</div>
            <div style="font-size:1rem;font-weight:700;color:{age_color};font-family:\\'JetBrains Mono\\',monospace;margin-top:4px;">{data_age}</div>
            <div class="metric-sub" style="margin-top:4px;">Source: {regime_src}</div>
            <div class="metric-sub" style="margin-top:2px;">{'🔄 Regime changed this run' if regime_chg else 'No regime change'}</div>
        </div>
        ''', unsafe_allow_html=True)
    with rc3:
        # Format IST timestamp nicely
        try:
            _ts_disp = datetime.fromisoformat(regime_ts).strftime("%d %b %Y %H:%M IST")
        except Exception:
            _ts_disp = regime_ts
        st.markdown(f'''
        <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:16px 18px;">
            <div class="metric-label">Last Regime Update</div>
            <div style="font-size:0.85rem;font-weight:600;color:#8b949e;font-family:\\'JetBrains Mono\\',monospace;margin-top:4px;">{_ts_disp}</div>
            <div class="metric-sub" style="margin-top:4px;">master_regime.json</div>
        </div>
        ''', unsafe_allow_html=True)

    # Stale data warning banner
    if _stale_warn:
        st.warning(_stale_warn)

    # Edge-case warning from regime_manager (oscillation, boundary, fetch failure)
    if regime_warn:
        st.info(f"🔄 Regime Engine: {regime_warn}")

    st.markdown("<br>", unsafe_allow_html=True)



    # ─────────────────────────────────────────────────────────────────────────────
    # SECTION 3 ── UNIVERSE + TRADE HISTORY
    # ─────────────────────────────────────────────────────────────────────────────
    left_col, right_col = st.columns([1, 2])

    with left_col:
        st.markdown('<div class="section-title">🛡️ Approved Universe</div>', unsafe_allow_html=True)
        if universe:
            # Strip exchange suffix for display
            clean = [t.replace(".NS", "").replace(".BO", "") for t in universe]
            df_uni = pd.DataFrame({"#": range(1, len(clean)+1), "Ticker": clean})
            st.dataframe(
                df_uni,
                use_container_width=True,
                height=380,
                hide_index=True,
            )
            st.caption(f"Total: {len(universe)} stocks | Source: approved_universe.json")
        else:
            st.warning("approved_universe.json not found.")

    with right_col:
        st.markdown('<div class="section-title">📋 Trade History</div>', unsafe_allow_html=True)
        if paper_trades:
            history = paper_trades.get("trade_history", [])
            if history:
                rows = []
                for t in reversed(history):  # newest first
                    pnl    = t.get("pnl", 0)
                    action = t.get("action", "")
                    exit_px = t.get("exit_price")
                    rows.append({
                        "Date":        t.get("date", ""),
                        "Action":      action,
                        "Symbol":      t.get("symbol", ""),
                        "Shares":      t.get("shares", 0),
                        # Consistently format as strings so PyArrow never sees mixed types
                        "Entry ₹":     f"₹{t.get('entry_price', 0):.2f}",
                        "Exit ₹":      f"₹{exit_px:.2f}" if exit_px else "-",
                        "P&L ₹":       f"₹{pnl:+.2f}" if pnl != 0 else "-",
                        "Drivers":     t.get("rationale", "-").replace("Driven by: ", "") if t.get("rationale") and t.get("rationale") != "N/A" else "-",
                    })
                df_hist = pd.DataFrame(rows)

                # Colour the P&L column
                def style_pnl(val):
                    if val == "-":
                        return "color: #8b949e"
                    try:
                        # Strip ₹ and + prefix before parsing
                        return "color: #3fb950" if float(str(val).replace('₹','').replace('+','')) >= 0 else "color: #f85149"
                    except Exception:
                        return ""

                def style_action(val):
                    return "color: #3fb950; font-weight:600" if val == "BUY" else "color: #f85149; font-weight:600"

                styled = df_hist.style.map(style_pnl, subset=["P&L ₹"]) \
                                       .map(style_action, subset=["Action"])
                st.dataframe(styled, width='stretch', height=380, hide_index=True)
                st.caption(f"{len(history)} trades total | Last rebalance: {paper_trades.get('last_rebalance','N/A')}")
            else:
                st.info("No trades recorded yet. Waiting for the first signal.")
        else:
            st.warning("paper_trades.json not found.")

    st.markdown("<br>", unsafe_allow_html=True)




with tab_b:
    # ─────────────────────────────────────────────────────────────────────────────
    # TAB: POOL B: MEAN REVERSION
    # ─────────────────────────────────────────────────────────────────────────────
    st.markdown('<div class="section-title">🐻 Pool B — Mean Reversion</div>', unsafe_allow_html=True)

    pb_is_bear = dip_buyer_data.get("regime") == "BEAR" if dip_buyer_data else False
    if pb_is_bear:
        st.markdown(f'''
        <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:18px 20px;margin-bottom:16px;">
            <span class="regime-badge regime-bear">🔴 BEAR REGIME — Active</span>
            <p style="color:#8b949e;font-size:0.78rem;margin-top:10px;">
            NIFTY 50 is trading <strong>below</strong> its 200-SMA. Dip Buyer Engine is scanning NIFTY 200 for deep-value Mean Reversion entries.
            </p>
        </div>
        ''', unsafe_allow_html=True)
    else:
        st.markdown(f'''
        <div style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:18px 20px;margin-bottom:16px;">
            <span class="regime-badge regime-bull">🟢 BULL REGIME — Idle</span>
            <p style="color:#8b949e;font-size:0.78rem;margin-top:10px;">
            NIFTY 50 is trading <strong>above</strong> its 200-SMA. Dip Buyer Engine is resting. Existing positions exit on condition.
            </p>
        </div>
        ''', unsafe_allow_html=True)

    if not dip_buyer_data:
        st.info("No Pool B data found. Waiting for first scan...")
    else:
        b_cap = dip_buyer_data.get('starting_capital', 150000.0)
        b_cash = dip_buyer_data.get('cash', b_cap)
        b_invested = dip_buyer_data.get('current_equity', b_cap) - b_cash
        b_open = dip_buyer_data.get('open_positions', 0)
        b_max = dip_buyer_data.get('max_positions', 8)
    
        b_vault_bal  = dip_buyer_data.get('vault_balance', 50_000.0)
        b_vault_tot  = dip_buyer_data.get('vault_total',   50_000.0)
        b_vault_used = b_vault_tot - b_vault_bal
        # Vault colour: green = intact, yellow = partial, red = exhausted
        if b_vault_bal >= b_vault_tot:
            vault_color     = "#3fb950"   # full — green
            vault_bar_color = "#3fb950"
        elif b_vault_bal <= 0:
            vault_color     = "#f85149"   # exhausted — red
            vault_bar_color = "#f85149"
        else:
            vault_color     = "#d29922"   # partial — yellow/amber
            vault_bar_color = "#d29922"
        vault_pct_remaining = (b_vault_bal / b_vault_tot * 100) if b_vault_tot > 0 else 0

        # Overview Cards — expanded to 5 to include Emergency Vault
        pb1, pb2, pb3, pb4, pb5 = st.columns(5)
        pb1.markdown(f'''
        <div style="background:#0d1117;border:1px solid #30363d;border-radius:8px;padding:14px;text-align:center;">
            <div style="font-size:0.68rem;color:#8b949e;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px;">Total Capital</div>
            <div style="font-size:1.4rem;font-weight:700;font-family:'JetBrains Mono',monospace;color:#58a6ff;">{fmt_inr(b_cap)}</div>
        </div>''', unsafe_allow_html=True)
        pb2.markdown(f'''
        <div style="background:#0d1117;border:1px solid #30363d;border-radius:8px;padding:14px;text-align:center;">
            <div style="font-size:0.68rem;color:#8b949e;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px;">Invested Capital</div>
            <div style="font-size:1.4rem;font-weight:700;font-family:'JetBrains Mono',monospace;color:#e6edf3;">{fmt_inr(b_invested)}</div>
        </div>''', unsafe_allow_html=True)
        pb3.markdown(f'''
        <div style="background:#0d1117;border:1px solid #30363d;border-radius:8px;padding:14px;text-align:center;">
            <div style="font-size:0.68rem;color:#8b949e;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px;">Cash Available</div>
            <div style="font-size:1.4rem;font-weight:700;font-family:'JetBrains Mono',monospace;color:#3fb950;">{fmt_inr(b_cash)}</div>
        </div>''', unsafe_allow_html=True)
        pb4.markdown(f'''
        <div style="background:#0d1117;border:1px solid #30363d;border-radius:8px;padding:14px;text-align:center;">
            <div style="font-size:0.68rem;color:#8b949e;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px;">Open Positions</div>
            <div style="font-size:1.4rem;font-weight:700;font-family:'JetBrains Mono',monospace;color:#d29922;">{b_open} / {b_max}</div>
        </div>''', unsafe_allow_html=True)
        pb5.markdown(f'''
        <div style="background:#0d1117;border:1px solid {vault_color}33;border-radius:8px;padding:14px;text-align:center;">
            <div style="font-size:0.68rem;color:#8b949e;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:6px;">🔒 Emergency Vault</div>
            <div style="font-size:1.2rem;font-weight:700;font-family:'JetBrains Mono',monospace;color:{vault_color};">{fmt_inr(b_vault_bal)}</div>
            <div style="font-size:0.65rem;color:#8b949e;margin-top:4px;">of {fmt_inr(b_vault_tot)} reserve</div>
            <div style="background:#21262d;border-radius:4px;height:4px;margin-top:8px;overflow:hidden;">
                <div style="background:{vault_bar_color};height:4px;width:{vault_pct_remaining:.0f}%;border-radius:4px;transition:width 0.3s;"></div>
            </div>
            <div style="font-size:0.62rem;color:#8b949e;margin-top:4px;">{vault_pct_remaining:.0f}% intact · T3 rescue only</div>
        </div>''', unsafe_allow_html=True)
    
        # Vault Health Warning Banner
        if b_vault_bal < 10000:
            st.warning(f"⚠️  **Emergency Vault Critically Low ({fmt_inr(b_vault_bal)})**\n\n"
                       f"T3 entries are functionally restricted until the vault recharges via profitable exits.")
    
        st.markdown('<div class="section-title">📋 Active Trades</div>', unsafe_allow_html=True)
    
        slots = dip_buyer_data.get("slots", [])
        if not slots:
            st.info("No active trades.")
        else:
            rows = []
            for s in slots:
                # Map tranches
                tranches = []
                if s.get("T1"): tranches.append("T1")
                if s.get("T2"): tranches.append("T2")
                if s.get("T3"): tranches.append("T3")
                tranche_str = "+".join(tranches) if tranches else "-"
            
                entry = float(s.get("Entry ₹") or 0)
                curr  = float(s.get("Current ₹") or 0)
                if entry > 0:
                    pnl_pct = ((curr - entry) / entry) * 100
                else:
                    pnl_pct = 0.0
                
                dist_sma = float(s.get("Dist to 200-SMA") or 0)
                dist_sl  = float(s.get("Dist to SL (28%)") or 0)
            
                rows.append({
                    "Ticker": s.get("Symbol", "-"),
                    "Entry ₹": f"₹{entry:.2f}",
                    "Current ₹": f"₹{curr:.2f}",
                    "Tranche": tranche_str,
                    "Dist to 200-SMA": f"{dist_sma:+.2f}%",
                    "Dist to 28% SL": f"{dist_sl:+.2f}%",
                    "P&L%": f"{pnl_pct:+.2f}%"
                })
            
            df_b = pd.DataFrame(rows)
        
            def style_pnl_b(val):
                try:
                    v = float(str(val).replace("%", "").replace("+", ""))
                    return "color:#3fb950; font-weight:600" if v >= 0 else "color:#f85149; font-weight:600"
                except:
                    return ""

            def style_dist_sma(val):
                try:
                    v = float(str(val).replace("%", "").replace("+", ""))
                    return "color:#3fb950; font-weight:600" if v < 0 else "color:#f85149; font-weight:600"
                except:
                    return ""

            def style_dist_sl(val):
                try:
                    v = float(str(val).replace("%", "").replace("+", ""))
                    return "color:#f85149; font-weight:600" if v < 10 else "color:#d29922; font-weight:600" if v < 20 else "color:#3fb950"
                except:
                    return ""

            styled_b = df_b.style.map(style_pnl_b, subset=["P&L%"]) \
                                   .map(style_dist_sma, subset=["Dist to 200-SMA"]) \
                                   .map(style_dist_sl, subset=["Dist to 28% SL"])
            st.dataframe(styled_b, use_container_width=True, hide_index=True)

    st.markdown("<br>", unsafe_allow_html=True)


with tab_system:
    # ─────────────────────────────────────────────────────────────────────────────
    # SECTION 4 ── ANOMALY ALERTS
    # ─────────────────────────────────────────────────────────────────────────────
    st.markdown('<div class="section-title">⚠️ Anomaly Alerts</div>', unsafe_allow_html=True)

    if anomalies:
        # Summary row
        critical = sum(1 for a in anomalies if a.get("severity") == "CRITICAL")
        high_n   = sum(1 for a in anomalies if a.get("severity") == "HIGH")
        medium_n = sum(1 for a in anomalies if a.get("severity") == "MEDIUM")

        sc, sh, sm, sinfo = st.columns(4)
        sc.metric("🔴 Critical", critical)
        sh.metric("🟡 High",     high_n)
        sm.metric("🔵 Medium",   medium_n)
        sinfo.metric("📅 Detection Date", anomalies[0].get("date","N/A") if anomalies else "N/A")

        # Build clean dataframe
        df_anom = pd.DataFrame([{
            "Stock":        a.get("stock",""),
            "Date":         a.get("date",""),
            "Severity":     a.get("severity",""),
            "Z-Score":      a.get("z_score",""),
            "Vol Ratio":    round(a.get("vol_ratio",0), 2),
            "Day Return %": a.get("today_return_pct",""),
            "Reason":       a.get("reasons",""),
        } for a in anomalies])

        def sev_color(val):
            if val == "CRITICAL": return "color:#f85149;font-weight:700"
            if val == "HIGH":     return "color:#d29922;font-weight:700"
            return "color:#58a6ff"

        def ret_color(val):
            try:
                return "color:#3fb950" if float(val) >= 0 else "color:#f85149"
            except Exception:
                return ""

        styled_anom = df_anom.style \
            .map(sev_color, subset=["Severity"]) \
            .map(ret_color, subset=["Day Return %"])

        st.dataframe(styled_anom, use_container_width=True, height=300, hide_index=True)
        st.caption(f"Source: anomalies.json | {len(anomalies)} flags detected")
    else:
        st.success("✅ No anomalies detected. anomalies.json not found or empty.")

    st.markdown("<br>", unsafe_allow_html=True)



    # ─────────────────────────────────────────────────────────────────────────────
    # SECTION 5 ── KELLY ANALYSIS SUMMARY
    # ─────────────────────────────────────────────────────────────────────────────
    st.markdown('<div class="section-title">📈 Kelly Analysis — Backtest Trade Log</div>', unsafe_allow_html=True)

    if kelly_data:
        df_kelly = pd.DataFrame(kelly_data)

        # Rename columns for display
        df_kelly = df_kelly.rename(columns={
            "Ticker":     "Symbol",
            "Entry Price":"Entry ₹",
            "Exit Price": "Exit ₹",
            "Return %":   "Return %",
            "Days Held":  "Days",
            "Entry Date": "Entry Date",
            "Exit Date":  "Exit Date",
        })

        # Summary stats
        wins     = (df_kelly["Return %"] > 0).sum()
        losses   = (df_kelly["Return %"] <= 0).sum()
        avg_ret  = df_kelly["Return %"].mean()
        avg_days = df_kelly["Days"].mean()
        best     = df_kelly.loc[df_kelly["Return %"].idxmax(), "Symbol"]
        worst    = df_kelly.loc[df_kelly["Return %"].idxmin(), "Symbol"]

        col_a, col_b, col_c, col_d = st.columns(4)
        col_a.metric("Total Trades", len(df_kelly))
        col_b.metric("Win / Loss", f"{wins} / {losses}")
        col_c.metric("Avg Return %", f"{avg_ret:.2f}%")
        col_d.metric("Avg Hold (days)", f"{avg_days:.0f}")

        # Top performers
        top5  = df_kelly.nlargest(5, "Return %")[["Symbol","Return %","Days","Entry Date","Exit Date"]]
        worst5 = df_kelly.nsmallest(5, "Return %")[["Symbol","Return %","Days","Entry Date","Exit Date"]]

        ta, tb = st.columns(2)
        with ta:
            st.markdown("**Top 5 Winning Trades**")
            st.dataframe(top5.reset_index(drop=True), use_container_width=True, hide_index=True)
        with tb:
            st.markdown("**Bottom 5 Losing Trades**")
            st.dataframe(worst5.reset_index(drop=True), use_container_width=True, hide_index=True)

        # Full log in expander
        with st.expander(f"View Full Trade Log ({len(df_kelly)} trades)"):
            def ret_color2(val):
                try:
                    return "color:#3fb950" if float(val) >= 0 else "color:#f85149"
                except Exception:
                    return ""
            styled_kelly = df_kelly.style.map(ret_color2, subset=["Return %"])
            st.dataframe(styled_kelly, use_container_width=True, height=400, hide_index=True)

        st.caption("Source: kelly_analysis.json | Backtest period: 2020–2024")
    else:
        st.info("kelly_analysis.json not found.")


# ─────────────────────────────────────────────────────────────────────────────
# FOOTER
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("<br>", unsafe_allow_html=True)
st.markdown("""
<div style="text-align:center;color:#30363d;font-size:0.72rem;font-family:'JetBrains Mono',monospace;padding:16px 0 8px;">
    Quant Sniper Dashboard · NSE India · Paper Trading Mode · All data read from local .json files
</div>
""", unsafe_allow_html=True)