import streamlit as st
import pandas as pd
import numpy as np
import datetime

# ==========================================
# PAGE CONFIGURATION (Institutional Dark Mode)
# ==========================================
st.set_page_config(
    page_title="Fincept Terminal | Quant Sniper v8",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# DUMMY DATA GENERATION (The Matrix Placeholder)
# ==========================================
@st.cache_data
def load_dummy_matrix():
    tickers = ["RELIANCE", "HDFCBANK", "INFY", "ICICIBANK", "TCS", "ITC", "L&T", "AXISBANK", "SBIN", "BHARTIARTL"]

    data = []
    for ticker in tickers:
        data.append({
            "Ticker": ticker,
            "Close": round(np.random.uniform(1000, 3500), 2),
            "RSI_14": round(np.random.uniform(25, 85), 2),
            "MACD_Hist": round(np.random.uniform(-5, 5), 2),
            "HV_20": round(np.random.uniform(12, 45), 2),
            "Dist_SMA_200": round(np.random.uniform(-0.15, 0.25), 4),
            "Delivery_Pct_Zscore": round(np.random.uniform(-2.5, 3.5), 2),
            "Sector_RS": round(np.random.uniform(0.8, 1.2), 2),
            "Model_Confidence": round(np.random.uniform(0.3, 0.85), 2)
        })

    df = pd.DataFrame(data)
    # Sort by highest model confidence to bubble up the best alpha
    return df.sort_values(by="Model_Confidence", ascending=False).reset_index(drop=True)


@st.cache_data
def load_horizon_scan():
    horizons = ["1D", "3D", "5D", "10D", "20D"]
    auc_scores = [0.498, 0.500, 0.510, 0.545, 0.582]  # Simulating edge discovery at 10D/20D
    return pd.DataFrame({"Horizon": horizons, "Mean ROC-AUC": auc_scores})


matrix_df = load_dummy_matrix()
horizon_df = load_horizon_scan()

# ==========================================
# UI LAYOUT: SIDEBAR
# ==========================================
with st.sidebar:
    st.title("🎯 Fincept Terminal")
    st.caption("Quant Sniper v8 Architecture")
    st.divider()

    st.subheader("System Status")
    st.success("🟢 UI Engine Online")
    st.error("🔴 Angel One API Offline")
    st.warning("🟡 XGBoost Weights Pending")

    st.divider()
    st.metric(label="India VIX (Proxy)", value="14.2", delta="-0.8")
    st.metric(label="Brent Crude", value="$82.40", delta="+1.2%")

# ==========================================
# UI LAYOUT: MAIN DASHBOARD
# ==========================================
st.header("Global Macro Overview")
st.markdown("Real-time telemetry for the Nifty 50 orthogonal feature matrix and predictive alpha horizons.")

# Top Row: Horizon Scanner Chart
st.subheader("📈 Alpha Horizon Scanner (ROC-AUC)")
st.line_chart(data=horizon_df.set_index("Horizon"), height=250, use_container_width=True)

st.divider()

# Bottom Row: The Fusion Matrix
st.subheader("🧱 Live Fusion Matrix (T-0)")
st.markdown("Current market microstructure ordered by XGBoost execution confidence.")


# Highlight rows where Model Confidence is high and Delivery Z-Score shows institutional buying
def highlight_alpha(row):
    if row["Model_Confidence"] > 0.75 and row["Delivery_Pct_Zscore"] > 1.5:
        return ["background-color: rgba(0, 255, 0, 0.1)"] * len(row)
    return [""] * len(row)


st.dataframe(
    matrix_df.style.apply(highlight_alpha, axis=1).format({
        "Close": "₹{:.2f}",
        "Dist_SMA_200": "{:.2%}",
        "Model_Confidence": "{:.1%}"
    }),
    use_container_width=True,
    height=400
)

st.caption(f"Last updated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
