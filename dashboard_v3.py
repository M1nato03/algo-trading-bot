"""
dashboard_v3.py — Quant Sniper redesigned dashboard (Streamlit + Plotly).
NEW file; the old dashboard_v2.py is untouched (fall back to it any time).
Read-only: reads the live state JSON files, never mutates trading state.

Run:  streamlit run dashboard_v3.py --server.port 8502
Sections: (1) Growth & Returns  (2) Open Positions & P&L  (3) Market & Risk  (4) Analysis Results
Dark/Light toggle in the sidebar.
"""
from __future__ import annotations
import os, json, datetime as dt
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

BASE = os.path.dirname(os.path.abspath(__file__))
POOL_A_START = 500096.0
POOL_B_START = 500000.0

# ── Okabe-Ito CVD-safe categorical palette (fixed order, never cycled) ────────
OKABE = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#F0E442", "#000000"]
POS, NEG, NEUTRAL = "#009E73", "#D55E00", "#7F7F7F"   # green / vermillion / gray (paired with +/- labels, not colour-alone)

st.set_page_config(page_title="Quant Sniper — Dashboard v3", page_icon="📈", layout="wide")

# ── Theme toggle ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📈 Quant Sniper")
    theme = st.radio("Theme", ["🌙 Dark", "☀️ Light"], index=0)
    dark = theme.startswith("🌙")
    st.caption("Read-only view · state files are never modified.")
TEMPLATE = "plotly_dark" if dark else "plotly_white"
BG = "#0e1117" if dark else "#ffffff"
FG = "#e6e6e6" if dark else "#1a1a1a"
CARD = "#1b2028" if dark else "#f4f5f7"
st.markdown(f"""<style>
.stApp {{ background:{BG}; color:{FG}; }}
[data-testid="stMetric"], .qs-card {{ background:{CARD}; border-radius:12px; padding:14px 16px; }}
[data-testid="stMetricValue"] {{ font-size:1.5rem; }}
</style>""", unsafe_allow_html=True)

def load(name, default):
    p = os.path.join(BASE, name)
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default

paper = load("paper_trades.json", {"cash":0,"positions":{},"trade_history":[]})
dipb  = load("dip_buyer_trades.json", {"cash":0,"positions":{},"current_equity":0,"vault_balance":0})
anal  = load("pool_b_analytics.json", {})
hist  = load("pool_b_history.json", {"trades":[]})
regime= load("master_regime.json", {})
monthly = load("monthly_report.json", {"months":[]})

@st.cache_data(ttl=3600, show_spinner=False)
def etf_prices():
    try:
        import yfinance as yf
        df = yf.download(["GOLDBEES.NS","EBBETF0430.NS"], period="5d", progress=False, auto_adjust=True)["Close"]
        return {"GOLDBEES": float(df["GOLDBEES.NS"].dropna().iloc[-1]),
                "EBBETF0430": float(df["EBBETF0430.NS"].dropna().iloc[-1])}
    except Exception:
        return None

def style(fig, h=340):
    fig.update_layout(template=TEMPLATE, height=h, margin=dict(l=10,r=10,t=40,b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=FG), legend=dict(orientation="h", y=1.12, x=0))
    fig.update_xaxes(showgrid=False); fig.update_yaxes(gridcolor="rgba(128,128,128,0.2)")
    return fig

# ── compute Pool A / Pool B equity ───────────────────────────────────────────
etf = etf_prices()
pa_pos = paper.get("positions", {})
if etf:
    pa_value = paper.get("cash",0) + sum(pa_pos[s]["shares"]*etf.get(s, pa_pos[s]["entry_price"]) for s in pa_pos)
else:
    pa_value = paper.get("cash",0) + sum(pa_pos[s]["shares"]*pa_pos[s]["entry_price"] for s in pa_pos)
pa_ret = (pa_value/POOL_A_START - 1)*100
pb_value = float(dipb.get("current_equity", POOL_B_START))
pb_ret = (pb_value/POOL_B_START - 1)*100
total_equity = pa_value + pb_value
regime_lbl = regime.get("regime","?")

# ── Header + KPI row ─────────────────────────────────────────────────────────
st.title("Quant Sniper — Portfolio Dashboard")
last = dipb.get("last_price_sync") or regime.get("timestamp","")
st.caption(f"Last state sync: {last}  ·  Regime: **{regime_lbl}**  ·  read-only")
k = st.columns(5)
k[0].metric("Total Equity", f"₹{total_equity:,.0f}", f"{(total_equity/(POOL_A_START+POOL_B_START)-1)*100:+.2f}%")
k[1].metric("Pool B (dip buyer)", f"₹{pb_value:,.0f}", f"{pb_ret:+.2f}%")
k[2].metric("Pool A (defensive)", f"₹{pa_value:,.0f}", f"{pa_ret:+.2f}%")
k[3].metric("Realized P&L (Pool B)", f"₹{anal.get('total_realized_pnl',0):,.0f}",
            f"{anal.get('win_rate_pct',0):.0f}% win")
badge = "🔴 BEAR" if regime.get("is_bear") else ("🟢 BULL" if regime.get("is_bull") else "⚪")
k[4].metric("Market Regime", badge, f"{regime.get('gap_pct',0):+.2f}% vs 200-SMA")

tabs = st.tabs(["📈 Growth & Returns", "💼 Positions & P&L", "🧭 Market & Risk", "🔬 Analysis Results"])

# ── 1) GROWTH & RETURNS ──────────────────────────────────────────────────────
with tabs[0]:
    st.subheader("Cumulative realized P&L over time (Pool B closed trades)")
    tr = pd.DataFrame(hist.get("trades", []))
    closed = tr[tr.get("status","")=="CLOSED"] if not tr.empty and "status" in tr else pd.DataFrame()
    if not closed.empty and "exit_date" in closed:
        closed = closed.dropna(subset=["exit_date"]).sort_values("exit_date")
        closed["cum"] = closed["pnl"].fillna(0).cumsum()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=closed["exit_date"], y=closed["cum"], mode="lines+markers",
                                 line=dict(color=OKABE[2], width=2), name="Cumulative realized P&L",
                                 hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>"))
        st.plotly_chart(style(fig), width='stretch')
        st.caption("Note: realized P&L from closed trades only. Open positions carry additional *unrealized* P&L (see next tab).")
    else:
        st.info("No closed-trade history found.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Pool A vs Pool B — return so far")
        fig = go.Figure(go.Bar(x=["Pool A (defensive)","Pool B (dip buyer)"], y=[pa_ret, pb_ret],
                               marker_color=[NEG if pa_ret<0 else POS, NEG if pb_ret<0 else POS],
                               text=[f"{pa_ret:+.2f}%", f"{pb_ret:+.2f}%"], textposition="outside"))
        st.plotly_chart(style(fig, 320), width='stretch')
    with c2:
        st.subheader("Monthly realized P&L (Pool A book, where recorded)")
        m = pd.DataFrame(monthly.get("months", []))
        if not m.empty:
            fig = go.Figure(go.Bar(x=m["month"], y=m["total_pnl"], marker_color=OKABE[0],
                                   text=[f"₹{v:,.0f}" for v in m["total_pnl"]], textposition="outside"))
            st.plotly_chart(style(fig, 320), width='stretch')
            st.caption("monthly_report.json is stale (only Apr–May recorded) — flagged for backfill.")
        else:
            st.info("No monthly report data.")

# ── 2) POSITIONS & P&L ───────────────────────────────────────────────────────
with tabs[1]:
    st.subheader("Pool B — open positions (unrealized P&L)")
    rows = []
    for sym, p in dipb.get("positions", {}).items():
        rows.append({"Stock": p.get("name", sym), "Shares": p.get("total_shares"),
                     "Avg entry": p.get("avg_entry"), "Price": p.get("current_price"),
                     "Value": p.get("market_value"), "Unreal P&L": p.get("unrealized_pnl"),
                     "P&L %": p.get("unrealized_pnl_pct"), "Below 200-SMA %": p.get("dist_to_sma200_pct"),
                     "RSI": p.get("rsi")})
    dfp = pd.DataFrame(rows)
    if not dfp.empty:
        dfp = dfp.sort_values("Unreal P&L")
        fig = go.Figure(go.Bar(x=dfp["Unreal P&L"], y=dfp["Stock"], orientation="h",
                               marker_color=[POS if v>=0 else NEG for v in dfp["Unreal P&L"]],
                               text=[f"{v:+,.0f}" for v in dfp["Unreal P&L"]], textposition="outside",
                               hovertemplate="%{y}<br>₹%{x:,.0f}<extra></extra>"))
        fig.update_layout(yaxis=dict(autorange="reversed"))
        st.plotly_chart(style(fig, 380), width='stretch')
        under = dfp[dfp["P&L %"] < -10].to_dict("records")
        if under:
            st.warning("⚠️ Deep 'falling-knife' positions (unrealized): " +
                       ", ".join(f"{r['Stock']} {r['Below 200-SMA %']:.0f}% below SMA200" for r in under))
        st.dataframe(dfp.style.format({"Avg entry":"{:.1f}","Price":"{:.1f}","Value":"{:,.0f}",
                     "Unreal P&L":"{:+,.0f}","P&L %":"{:+.1f}","Below 200-SMA %":"{:+.1f}","RSI":"{:.0f}"}),
                     width='stretch')
    st.subheader("Pool A — holdings (frozen defensive since 2026-04-23)")
    pr = [{"ETF":s, "Shares":p["shares"], "Entry":p["entry_price"],
           "Now": (etf.get(s) if etf else None), "Alloc %":p.get("allocation")} for s,p in pa_pos.items()]
    st.dataframe(pd.DataFrame(pr), width='stretch')
    if not etf: st.caption("(live ETF price fetch unavailable — showing entry prices)")

# ── 3) MARKET & RISK ─────────────────────────────────────────────────────────
with tabs[2]:
    c1, c2 = st.columns([1,1])
    with c1:
        st.subheader("Regime — NIFTY vs 200-SMA")
        n, s = regime.get("nifty",0), regime.get("sma200",0)
        fig = go.Figure(go.Indicator(mode="number+delta", value=n,
                        number={"prefix":"NIFTY  ","valueformat":",.0f"},
                        delta={"reference":s,"relative":True,"valueformat":".2%"},
                        title={"text":f"200-SMA = {s:,.0f}  ·  {regime_lbl}"}))
        st.plotly_chart(style(fig, 240), width='stretch')
        st.metric("Regime confirmation (days)", regime.get("confirmation_count","?"))
    with c2:
        st.subheader("Risk controls (kill-switch status)")
        halted = os.getenv("TRADING_HALTED","").strip().lower() in {"1","true","yes","halt","halted","stop","on"}
        dd = os.getenv("MAX_DRAWDOWN_PCT","").strip()
        pa_stop = os.getenv("POOL_A_STOP_PCT","").strip()
        st.markdown(f"- **Manual kill switch (`TRADING_HALTED`):** {'🔴 HALTED' if halted else '🟢 off (normal)'}")
        st.markdown(f"- **Drawdown auto-halt (`MAX_DRAWDOWN_PCT`):** {'on @ '+dd if dd else '⚪ not set (opt-in)'}")
        st.markdown(f"- **Pool A stop-loss (`POOL_A_STOP_PCT`):** {'on @ '+pa_stop if pa_stop else '⚪ not set (opt-in)'}")
        st.caption("These are the safe-by-default controls added on 2026-08-01. Set the env vars to activate.")
    st.subheader("How deep are the Pool B dips? (distance below own 200-SMA)")
    if not dfp.empty:
        d2 = dfp.sort_values("Below 200-SMA %")
        fig = go.Figure(go.Bar(x=d2["Below 200-SMA %"], y=d2["Stock"], orientation="h",
                               marker_color=[NEG if v<-15 else OKABE[1] for v in d2["Below 200-SMA %"]],
                               text=[f"{v:+.0f}%" for v in d2["Below 200-SMA %"]], textposition="outside"))
        fig.update_layout(yaxis=dict(autorange="reversed"))
        st.plotly_chart(style(fig, 360), width='stretch')

# ── 4) ANALYSIS RESULTS (from the 2026-08 backtests) ─────────────────────────
with tabs[3]:
    st.subheader("Pool A: gold/debt freeze vs the alternatives (2026-04-23 → 07-31)")
    scen = pd.DataFrame([
        ("Pool B (dip buyer)", 9.34, None), ("NIFTY buy & hold", 0.87, -5.0), ("Plain cash", 0.0, 0.0),
        ("52w breakout ('900% model')", -1.25, -5.2), ("Momentum as-coded", -1.91, -3.7),
        ("Gold/debt freeze (ACTUAL)", -3.19, -8.5), ("Momentum fully-deployed", -5.93, -12.3)],
        columns=["Scenario","Return","MaxDD"]).sort_values("Return")
    fig = go.Figure(go.Bar(x=scen["Return"], y=scen["Scenario"], orientation="h",
                           marker_color=[POS if v>=0 else NEG for v in scen["Return"]],
                           text=[f"{v:+.2f}%" for v in scen["Return"]], textposition="outside"))
    fig.update_layout(yaxis=dict(autorange="reversed"))
    st.plotly_chart(style(fig, 380), width='stretch')
    st.caption("Finding: the gold/debt freeze LOST money (−3.19%) — cash (0%) and the index (+0.87%) both beat it. Fix = cash floor + partial-equity (50/50), not a full freeze.")

    st.subheader("Pool B: capital-config comparison (₹5L → ₹10L)  ·  return vs drawdown")
    cfg = pd.DataFrame([
        ("BASE 8 slots / ₹5L", 4.71, -16.1), ("16 slots / ₹10L", 1.99, -7.7),
        ("8 BIGGER tranche / ₹10L", 4.82, -13.4), ("12 slots / ₹10L", 3.00, -10.9),
        ("16 slots +15% stop", 0.31, -8.9), ("8 big tranche +15% stop", 4.98, -14.5)],
        columns=["Config","Return","MaxDD"])
    fig = px.scatter(cfg, x="MaxDD", y="Return", text="Config", color="Return",
                     color_continuous_scale=["#D55E00","#F0E442","#009E73"])
    fig.update_traces(textposition="top center", marker=dict(size=14))
    fig.update_layout(coloraxis_showscale=False, xaxis_title="Max Drawdown %  (right = safer)",
                      yaxis_title="Return %  (higher = better)")
    st.plotly_chart(style(fig, 420), width='stretch')
    st.caption("Finding: 16 slots DILUTES return (weaker dips). Keeping 8 slots + BIGGER tranches (your idea) is best risk-adjusted — ~doubles profit, lower drawdown. Tight stops hurt (Pool B's edge is holding to SMA200 recovery).")

st.sidebar.markdown("---")
st.sidebar.caption(f"dashboard_v3 · {dt.date.today()} · old dashboard_v2.py preserved")
