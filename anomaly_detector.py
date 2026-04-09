import os
import json
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
from sklearn.ensemble import IsolationForest

ANOMALY_FILE = "anomalies.json"

def load_universe():
    """Loads combined unique universe from paper_trader.py"""
    try:
        from paper_trader import NIFTY_200_STOCKS, MR_UNIVERSE
        return list(set(NIFTY_200_STOCKS + MR_UNIVERSE))
    except Exception:
        # Fallback tiny universe for testing
        return ["RELIANCE", "TCS", "HDFCBANK", "INFY"]

def scan_anomalies(universe=None):
    """
    Scans the market universe for structural anomalies.
    HIGH Severity: Return Z-Score > 2.5 (60-day rolling baseline)
    MEDIUM Severity: Volume Spike > 3.0x (20-day rolling baseline)
    """
    if universe is None:
        universe = load_universe()
        
    print(f"  🔍 Anomaly Detector scanning {len(universe)} stocks...")
    
    anomalies = []
    
    for i, sym in enumerate(universe):
        ticker = sym + ".NS"
        try:
            # Need at least 150 days of data to compute 50-EMA + 20d return + 60 days clean training
            df = yf.download(ticker, period="150d", progress=False)
            if hasattr(df.columns, "droplevel"):
                try: df.columns = df.columns.droplevel("Ticker")
                except Exception: df.columns = df.columns.droplevel(-1)
            
            df.dropna(inplace=True)
            
            # Mathematically compute basic metrics
            df['Return'] = df['Close'].pct_change()
            
            # Level 2 Features
            df['Ret_20'] = df['Close'].pct_change(20)
            df['Vol_20_Avg'] = df['Volume'].rolling(20).mean()
            df['Vol_Ratio_20'] = df['Volume'] / df['Vol_20_Avg']
            df['Mom_5'] = df['Close'].pct_change(5)
            df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()
            df['Dist_EMA_50'] = (df['Close'] - df['EMA_50']) / df['EMA_50']
            
            df.dropna(inplace=True)
            if len(df) < 65:
                continue
                
            # Baseline uses exactly past N days BEFORE today
            returns_60d = df['Return'].iloc[-61:-1]
            mean_ret = returns_60d.mean()
            std_ret = returns_60d.std()
            
            today_ret = float(df['Return'].iloc[-1])
            z_score = abs(today_ret - mean_ret) / std_ret if std_ret and std_ret > 0 else 0
            
            # Volume analysis
            vol_20d = float(df['Vol_20_Avg'].iloc[-1])
            today_vol = float(df['Volume'].iloc[-1])
            vol_ratio = today_vol / vol_20d if vol_20d and vol_20d > 0 else 0
            
            reasons = []
            severity = "NONE"
            
            if z_score > 2.5:
                reasons.append(f"Z-Score Breakout ({z_score:.1f}x)")
                severity = "HIGH"
                
            if vol_ratio > 3.0:
                reasons.append(f"Vol Spike ({vol_ratio:.1f}x)")
                if severity == "NONE":
                    severity = "MEDIUM"
                    
            # --- LEVEL 2: Isolation Forest ---
            X_data = df[['Ret_20', 'Vol_Ratio_20', 'Mom_5', 'Dist_EMA_50']].iloc[-61:]
            if len(X_data) >= 61:
                # BUG FIX (HR-6): Old code trained AND predicted on the same 60
                # rows — pure data leakage making anomaly flags meaningless.
                # Fix: train strictly on the 60-day window BEFORE today, then
                # infer out-of-sample on today's single row only.
                X_train_iso = X_data.iloc[:-1]   # 60 historical days (no today)
                X_today     = X_data.iloc[[-1]]   # today — out-of-sample only
                iso_model = IsolationForest(contamination=0.05, random_state=42)
                iso_model.fit(X_train_iso)
                pred = iso_model.predict(X_today)[0]
                if pred == -1:
                    reasons.append("Isolation Forest Flag")
                    if severity == "HIGH":
                        severity = "CRITICAL"
                    elif severity == "NONE":
                        severity = "MEDIUM"

            if severity != "NONE":
                anomalies.append({
                    "stock": sym,
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "severity": severity,
                    "reasons": " | ".join(reasons),
                    "z_score": round(z_score, 2),
                    "vol_ratio": round(vol_ratio, 2),
                    "today_return_pct": round(today_ret * 100, 2)
                })
        except Exception:
            pass

    # Manage local state persistence
    history = []
    if os.path.exists(ANOMALY_FILE):
        try:
            with open(ANOMALY_FILE, "r") as f:
                history = json.load(f)
        except Exception:
            pass
            
    # Window GC: Keep only 30 days of records
    recent_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    history = [h for h in history if h.get("date", "") >= recent_date]
    
    # Overwrite today's run if doing multi-scans
    today_str = datetime.now().strftime("%Y-%m-%d")
    history = [h for h in history if h.get("date", "") != today_str]
    
    # Commit
    history.extend(anomalies)
    
    with open(ANOMALY_FILE, "w") as f:
        json.dump(history, f, indent=2)
        
    print(f"  ✅ Anomaly Detect: Flagged {len(anomalies)} structural anomalies today.")
    return anomalies

if __name__ == "__main__":
    scan_anomalies()
