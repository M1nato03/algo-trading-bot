import re

with open('dashboard.py', 'r', encoding='utf-8') as f:
    code = f.read()

# We identify sections to wrap
# Section 2 onwards starts at "# SECTION 2 ── POOL A: MARKET REGIME & CORE ENGINE"

pattern_s2 = re.compile(r"(# ─────────────────────────────────────────────────────────────────────────────\n# SECTION 2 ── POOL A: MARKET REGIME & CORE ENGINE\n# ─────────────────────────────────────────────────────────────────────────────\n.*?)(?=# ─────────────────────────────────────────────────────────────────────────────\n# SECTION 3 ── POOL B: DIP BUYER STATUS)", re.DOTALL)

pattern_s3 = re.compile(r"(# ─────────────────────────────────────────────────────────────────────────────\n# SECTION 3 ── POOL B: DIP BUYER STATUS\n# ─────────────────────────────────────────────────────────────────────────────\n.*?)(?=# ─────────────────────────────────────────────────────────────────────────────\n# SECTION 3 ── UNIVERSE \+ TRADE HISTORY)", re.DOTALL)

pattern_s3_uni = re.compile(r"(# ─────────────────────────────────────────────────────────────────────────────\n# SECTION 3 ── UNIVERSE \+ TRADE HISTORY\n# ─────────────────────────────────────────────────────────────────────────────\n.*?)(?=# ─────────────────────────────────────────────────────────────────────────────\n# SECTION 4 ── ANOMALY ALERTS)", re.DOTALL)

pattern_s4 = re.compile(r"(# ─────────────────────────────────────────────────────────────────────────────\n# SECTION 4 ── ANOMALY ALERTS\n# ─────────────────────────────────────────────────────────────────────────────\n.*?)(?=# ─────────────────────────────────────────────────────────────────────────────\n# SECTION 5 ── KELLY ANALYSIS SUMMARY)", re.DOTALL)

pattern_s5 = re.compile(r"(# ─────────────────────────────────────────────────────────────────────────────\n# SECTION 5 ── KELLY ANALYSIS SUMMARY\n# ─────────────────────────────────────────────────────────────────────────────\n.*?)(\n# ─────────────────────────────────────────────────────────────────────────────\n# FOOTER)", re.DOTALL)


def indent(text, spaces=4):
    return '\n'.join((' ' * spaces) + line if line.strip() else line for line in text.split('\n'))

s2_match = pattern_s2.search(code)
s3_match = pattern_s3.search(code)
s3_uni_match = pattern_s3_uni.search(code)
s4_match = pattern_s4.search(code)
s5_match = pattern_s5.search(code)

if not (s2_match and s3_match and s3_uni_match and s4_match and s5_match):
    print("Could not match all sections!")
    import sys
    sys.exit(1)

s2_code = s2_match.group(1)
s3_code_old = s3_match.group(1) # We will replace this completely
s3_uni_code = s3_uni_match.group(1)
s4_code = s4_match.group(1)
s5_code_and_after = s5_match.group(1)

# NEW POOL B CODE
pool_b_code = """# ─────────────────────────────────────────────────────────────────────────────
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
    
    # Overview Cards
    pb1, pb2, pb3, pb4 = st.columns(4)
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
            
            entry = s.get("Entry ₹", 0)
            curr = s.get("Current ₹", 0)
            if entry and entry > 0:
                pnl_pct = ((curr - entry) / entry) * 100
            else:
                pnl_pct = 0.0
                
            dist_sma = s.get("Dist to 200-SMA", 0)
            dist_sl = s.get("Dist to SL (28%)", 0)
            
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
        
        def style_pnl(val):
            try:
                v = float(str(val).replace("%", "").replace("+", ""))
                return "color:#3fb950; font-weight:600" if v >= 0 else "color:#f85149; font-weight:600"
            except:
                return ""
                
        styled_b = df_b.style.map(style_pnl, subset=["P&L%"])
        st.dataframe(styled_b, use_container_width=True, hide_index=True)

st.markdown("<br>", unsafe_allow_html=True)
"""

# Now assemble everything with tabs
new_content = code[:s2_match.start()] + """
tab_a, tab_b, tab_system = st.tabs(["🛡️ Pool A (Momentum)", "🐻 Pool B (Mean Reversion)", "⚙️ System Data"])

with tab_a:
""" + indent(s2_code) + "\n" + indent(s3_uni_code) + """

with tab_b:
""" + indent(pool_b_code) + """

with tab_system:
""" + indent(s4_code) + "\n" + indent(s5_code_and_after) + code[s5_match.end(1):]


with open('dashboard_updated.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("Successfully written to dashboard_updated.py")
