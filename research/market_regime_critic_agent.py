import os
import json
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta

# Configurations
UNIVERSE_FILE = "approved_universe.json"
REGIME_FILE = "master_regime.json"
SCORECARD_V2_FILE = os.path.join("reports", "fundamental_scorecard", "fundamental_scorecard_v2.csv")
OUT_DIR = os.path.join("reports", "market_regime")

os.makedirs(OUT_DIR, exist_ok=True)

REPORT_MD = os.path.join(OUT_DIR, "market_regime_critic_report.md")
SUMMARY_CSV = os.path.join(OUT_DIR, "market_regime_critic_summary.csv")
BREADTH_CSV = os.path.join(OUT_DIR, "market_breadth_snapshot.csv")
SKIPPED_CSV = os.path.join(OUT_DIR, "skipped_symbols.csv")
VOLATILITY_CSV = os.path.join(OUT_DIR, "volatility_diagnostics.csv")

def safe_divide(a, b):
    return a / b if b != 0 else 0


# ---------------------------------------------------------------------------
# Path-Dependent Volatility Diagnostics  (P1 Research – Zumbach 2022)
# Returns a dict of metrics + volatility_state label.
# Does NOT read/write any production state file.
# ---------------------------------------------------------------------------
def compute_volatility_diagnostics(df):
    """Compute practical path-dependent volatility metrics for a price series.

    Parameters
    ----------
    df : pd.DataFrame with at least columns [Close, High, Low] and a datetime index.
         Needs >= 80 rows for meaningful results.

    Returns
    -------
    dict of computed metrics, or a dict with volatility_state='INSUFFICIENT_DATA'.
    """
    INSUFFICIENT = {"volatility_state": "INSUFFICIENT_DATA"}
    MIN_ROWS = 80  # need 60D window + a bit of history for ATR percentile

    if df is None or len(df) < MIN_ROWS:
        return INSUFFICIENT

    try:
        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        # ── 1. Daily log returns ─────────────────────────────────────────────
        log_ret = np.log(close / close.shift(1)).dropna()

        # ── 2. Realized volatility (annualised, %) ───────────────────────────
        vol20 = log_ret.iloc[-20:].std() * np.sqrt(252) * 100  if len(log_ret) >= 20 else None
        vol60 = log_ret.iloc[-60:].std() * np.sqrt(252) * 100  if len(log_ret) >= 60 else None
        # Previous 20D window (days -40 to -20)
        prev_vol20 = log_ret.iloc[-40:-20].std() * np.sqrt(252) * 100 if len(log_ret) >= 40 else None

        vol20_vol60_ratio  = safe_divide(vol20, vol60)        if (vol20 and vol60) else None
        vol_acceleration   = safe_divide(vol20, prev_vol20)   if (vol20 and prev_vol20) else None

        # ── 3. Downside volatility (last 20D negative returns only) ──────────
        neg_ret20 = log_ret.iloc[-20:][log_ret.iloc[-20:] < 0]
        down_vol20 = neg_ret20.std() * np.sqrt(252) * 100 if len(neg_ret20) >= 3 else 0.0
        downside_vol_ratio = safe_divide(down_vol20, vol20) if (vol20 and vol20 > 0) else None

        # ── 4. ATR regime ────────────────────────────────────────────────────
        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low  - close.shift(1)).abs()
        ], axis=1).max(axis=1)
        atr14 = tr.rolling(14).mean()
        atr_latest    = atr14.iloc[-1]
        close_latest  = close.iloc[-1]
        atr_pct       = safe_divide(atr_latest, close_latest) * 100

        # ATR percentile over last 252 trading days
        atr_window = atr14.iloc[-252:].dropna()
        atr_percentile = (
            (atr_window < atr_latest).sum() / len(atr_window) * 100
            if len(atr_window) >= 20 else None
        )

        # ── 5. Gap / shock behaviour (last 20 trading days) ─────────────────
        abs_ret20  = log_ret.iloc[-20:].abs() * 100          # convert to %
        gap_15_count  = int((abs_ret20 > 1.5).sum())          # |move| > 1.5%
        down2_count   = int((log_ret.iloc[-20:] * 100 < -2.0).sum())  # day < -2%
        max_day_loss  = float(log_ret.iloc[-20:].min() * 100)         # worst day %

        # ── 6. Volatility clustering ─────────────────────────────────────────
        # Days where |ret| > 1.5 × rolling-60D mean of |ret|
        avg_abs60 = log_ret.iloc[-60:].abs().mean()
        cluster_threshold = 1.5 * avg_abs60
        cluster_days = int((log_ret.iloc[-20:].abs() > cluster_threshold).sum())
        if cluster_days <= 2:
            clustering_score = "LOW"
        elif cluster_days <= 5:
            clustering_score = "MEDIUM"
        else:
            clustering_score = "HIGH"

        # ── 7. Volatility state classification ───────────────────────────────
        # Thresholds are intentionally conservative for NSE daily data.
        vol_elevated  = vol20 is not None and vol20 > 18      # >18% ann. vol is elevated
        ratio_high    = vol20_vol60_ratio is not None and vol20_vol60_ratio > 1.20
        down_elevated = downside_vol_ratio is not None and downside_vol_ratio > 0.75
        atr_pct_high  = atr_percentile is not None and atr_percentile > 70
        cooling       = vol_acceleration is not None and vol_acceleration < 0.90
        few_shocks    = gap_15_count <= 2 and down2_count <= 1
        severe_loss   = max_day_loss < -4.0

        if not vol_elevated and not atr_pct_high and few_shocks:
            vol_state = "CALM_PULLBACK"
        elif cooling and not atr_pct_high:
            vol_state = "VOLATILITY_COOLDOWN"
        elif ratio_high and down_elevated and atr_pct_high and clustering_score == "HIGH" and severe_loss:
            vol_state = "UNSTABLE_CRASH"
        elif ratio_high and down_elevated and gap_15_count >= 3:
            vol_state = "VOLATILE_SELL_OFF"
        else:
            vol_state = "NORMAL_WEAKNESS"

        return {
            "volatility_state":      vol_state,
            "realized_vol20":        round(vol20,  2) if vol20  else None,
            "realized_vol60":        round(vol60,  2) if vol60  else None,
            "vol20_vol60_ratio":     round(vol20_vol60_ratio, 3) if vol20_vol60_ratio else None,
            "downside_vol20":        round(down_vol20, 2),
            "downside_vol_ratio":    round(downside_vol_ratio, 3) if downside_vol_ratio else None,
            "vol_acceleration":      round(vol_acceleration, 3) if vol_acceleration else None,
            "atr_pct_of_close":      round(atr_pct, 3),
            "atr_percentile_252d":   round(atr_percentile, 1) if atr_percentile else None,
            "gap15_count_20d":       gap_15_count,
            "down2pct_count_20d":    down2_count,
            "max_day_loss_20d_pct":  round(max_day_loss, 2),
            "clustering_days_20d":   cluster_days,
            "clustering_score":      clustering_score,
        }

    except Exception as ex:
        return {"volatility_state": "INSUFFICIENT_DATA", "error": str(ex)}

def fetch_data(symbol, period="100d"):
    try:
        df = yf.download(symbol, period=period, progress=False)
        if df.empty:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            if 'Ticker' in df.columns.names:
                df.columns = df.columns.droplevel('Ticker')
            else:
                df.columns = df.columns.get_level_values(0)
        df = df.dropna()
        if len(df) < 60:
            return None
        return df
    except Exception:
        return None

def main():
    print("Starting Market Regime Critic Agent...")
    
    # 1. Load Stored Regime
    stored_regime = "UNKNOWN"
    if os.path.exists(REGIME_FILE):
        try:
            with open(REGIME_FILE, "r") as f:
                data = json.load(f)
                stored_regime = data.get("regime", "UNKNOWN")
        except:
            pass
            
    # 2. Load Universe
    universe = []
    if os.path.exists(UNIVERSE_FILE):
        try:
            with open(UNIVERSE_FILE, "r") as f:
                universe = json.load(f)
        except:
            pass
            
    if not universe:
        print("Error: No universe found.")
        return

    # 3. Load Sector Map
    sector_map = {}
    if os.path.exists(SCORECARD_V2_FILE):
        try:
            df_v2 = pd.read_csv(SCORECARD_V2_FILE)
            if 'ticker' in df_v2.columns and 'sector' in df_v2.columns:
                sector_map = dict(zip(df_v2['ticker'], df_v2['sector']))
        except:
            pass

    # 4. Fetch NIFTY Data
    print("Fetching NIFTY 50 data...")
    nifty_df = fetch_data("^NSEI", period="250d")
    if nifty_df is None or len(nifty_df) < 60:
        print("Error: Could not fetch NIFTY data.")
        return
        
    nifty_close = nifty_df['Close'].iloc[-1]
    nifty_sma50 = nifty_df['Close'].rolling(50).mean().iloc[-1]
    nifty_sma200 = nifty_df['Close'].rolling(200).mean().iloc[-1] if len(nifty_df) >= 200 else nifty_df['Close'].mean()
    nifty_dist_sma200 = ((nifty_close - nifty_sma200) / nifty_sma200) * 100
    nifty_20d_ret = ((nifty_close - nifty_df['Close'].iloc[-20]) / nifty_df['Close'].iloc[-20]) * 100 if len(nifty_df) >= 20 else 0
    nifty_60d_ret = ((nifty_close - nifty_df['Close'].iloc[-60]) / nifty_df['Close'].iloc[-60]) * 100 if len(nifty_df) >= 60 else 0
    
    # 4b. Path-Dependent Volatility Diagnostics (P1 Research)
    print("Computing path-dependent volatility diagnostics for NIFTY...")
    # Fetch extended history (280d) for ATR 252-day percentile
    nifty_extended = fetch_data("^NSEI", period="280d")
    vol_diag = compute_volatility_diagnostics(nifty_extended)
    vol_state = vol_diag.get("volatility_state", "INSUFFICIENT_DATA")
    print(f"  Volatility State: {vol_state}")

    # Save volatility diagnostics CSV (research artifact – no production state)
    pd.DataFrame([{"symbol": "^NSEI", "date": datetime.now().strftime("%Y-%m-%d"), **vol_diag}]).to_csv(
        VOLATILITY_CSV, index=False
    )

    # 5. Fetch VIX Data
    print("Fetching India VIX data...")
    vix_df = fetch_data("^INDIAVIX", period="60d")
    vix_close = None
    vix_20d_chg = None
    if vix_df is not None and not vix_df.empty and len(vix_df) >= 20:
        vix_close = vix_df['Close'].iloc[-1]
        vix_20d_chg = ((vix_close - vix_df['Close'].iloc[-20]) / vix_df['Close'].iloc[-20]) * 100
        
    # 6. Fetch Universe Breadth
    print(f"Fetching breadth data for {len(universe)} symbols...")
    breadth_data = []
    skipped = []
    
    for sym in universe:
        df = fetch_data(sym, period="250d") # need 200d SMA
        if df is None or len(df) < 200:
            skipped.append(sym)
            continue
            
        close = df['Close'].iloc[-1]
        sma50 = df['Close'].rolling(50).mean().iloc[-1]
        sma200 = df['Close'].rolling(200).mean().iloc[-1]
        high_20d = df['High'].iloc[-20:].max()
        low_20d = df['Low'].iloc[-20:].min()
        ret_20d = ((close - df['Close'].iloc[-20]) / df['Close'].iloc[-20]) * 100
        
        breadth_data.append({
            'ticker': sym,
            'sector': sector_map.get(sym, 'Unknown'),
            'close': close,
            'sma50': sma50,
            'sma200': sma200,
            'above_sma50': close > sma50,
            'above_sma200': close > sma200,
            'sma50_above_sma200': sma50 > sma200,
            'making_20d_high': close >= high_20d * 0.99, # within 1%
            'making_20d_low': close <= low_20d * 1.01,
            'ret_20d': ret_20d
        })
        
    df_breadth = pd.DataFrame(breadth_data)
    df_skipped = pd.DataFrame({"ticker": skipped})
    
    df_breadth.to_csv(BREADTH_CSV, index=False)
    df_skipped.to_csv(SKIPPED_CSV, index=False)
    
    total_stocks = len(df_breadth)
    if total_stocks == 0:
        print("Error: No valid stocks for breadth analysis.")
        return
        
    pct_above_sma50 = (df_breadth['above_sma50'].sum() / total_stocks) * 100
    pct_above_sma200 = (df_breadth['above_sma200'].sum() / total_stocks) * 100
    pct_sma50_above_200 = (df_breadth['sma50_above_sma200'].sum() / total_stocks) * 100
    pct_20d_high = (df_breadth['making_20d_high'].sum() / total_stocks) * 100
    pct_20d_low = (df_breadth['making_20d_low'].sum() / total_stocks) * 100
    avg_20d_ret = df_breadth['ret_20d'].mean()
    med_20d_ret = df_breadth['ret_20d'].median()
    
    # 7. Sector Breadth
    sector_summary = []
    has_sectors = False
    if 'sector' in df_breadth.columns and df_breadth['sector'].nunique() > 1:
        has_sectors = True
        grouped = df_breadth.groupby('sector')
        for sec, group in grouped:
            if sec == 'Unknown': continue
            sec_total = len(group)
            sector_summary.append({
                'Sector': sec,
                'Count': sec_total,
                '% > SMA50': (group['above_sma50'].sum() / sec_total) * 100,
                '% > SMA200': (group['above_sma200'].sum() / sec_total) * 100,
                'Median 20D Ret %': group['ret_20d'].median()
            })
            
    df_sector = pd.DataFrame(sector_summary) if has_sectors else pd.DataFrame()
    
    # 8. Critic Logic
    critic_regime = "NEUTRAL"
    
    is_nifty_above_200 = nifty_close > nifty_sma200
    
    if is_nifty_above_200 and pct_above_sma200 > 60 and pct_above_sma50 > 60:
        critic_regime = "STRONG_BULL"
    elif is_nifty_above_200 and pct_above_sma200 > 50 and pct_above_sma50 > 50:
        critic_regime = "BULL"
    elif nifty_dist_sma200 < -5 and pct_above_sma200 < 35:
        critic_regime = "STRONG_BEAR"
    elif not is_nifty_above_200 or pct_above_sma50 < 50 or pct_above_sma200 < 50:
        critic_regime = "BEAR"
        
    # Overrides for mixed
    if critic_regime == "BEAR" and is_nifty_above_200 and (pct_above_sma50 >= 40 and pct_above_sma200 >= 40):
        critic_regime = "NEUTRAL"
    if critic_regime == "BULL" and not is_nifty_above_200:
        critic_regime = "NEUTRAL"

    # Agreement
    agreement = "DISAGREEMENT"
    if critic_regime == stored_regime:
        agreement = "FULL AGREEMENT"
    elif ("BULL" in critic_regime and "BULL" in stored_regime) or ("BEAR" in critic_regime and "BEAR" in stored_regime):
        agreement = "PARTIAL AGREEMENT"
        
    confidence = "HIGH"
    if critic_regime == "NEUTRAL":
        confidence = "LOW"
    elif "STRONG" not in critic_regime:
        confidence = "MEDIUM"
        
    reason = f"NIFTY {'above' if is_nifty_above_200 else 'below'} SMA200. Breadth > SMA50: {pct_above_sma50:.1f}%, > SMA200: {pct_above_sma200:.1f}%."

    # 9. Output Summary CSV (includes volatility_state and key vol metrics)
    summary_data = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "stored_regime": stored_regime,
        "critic_regime": critic_regime,
        "agreement": agreement,
        "confidence": confidence,
        "nifty_close": nifty_close,
        "nifty_dist_sma200": nifty_dist_sma200,
        "breadth_above_sma50": pct_above_sma50,
        "breadth_above_sma200": pct_above_sma200,
        "vix_close": vix_close,
        # --- P1 Volatility fields ---
        "volatility_state":     vol_diag.get("volatility_state"),
        "realized_vol20":       vol_diag.get("realized_vol20"),
        "realized_vol60":       vol_diag.get("realized_vol60"),
        "vol20_vol60_ratio":    vol_diag.get("vol20_vol60_ratio"),
        "vol_acceleration":     vol_diag.get("vol_acceleration"),
        "atr_percentile_252d":  vol_diag.get("atr_percentile_252d"),
        "clustering_score":     vol_diag.get("clustering_score"),
    }
    pd.DataFrame([summary_data]).to_csv(SUMMARY_CSV, index=False)
    
    # 10. Generate Markdown Report
    with open(REPORT_MD, "w", encoding='utf-8') as f:
        f.write(f"# Market Regime Critic Report\n")
        f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write(f"## 1. Current Stored Regime\n")
        f.write(f"- **Label:** `{stored_regime}`\n\n")
        
        f.write(f"## 2. Independent Critic Regime\n")
        f.write(f"- **Label:** `{critic_regime}`\n")
        f.write(f"- **Confidence:** {confidence}\n\n")
        
        f.write(f"## 3. Agreement Status\n")
        f.write(f"- **Status:** **{agreement}**\n")
        f.write(f"- **Reason:** {reason}\n\n")
        
        f.write(f"## 4. NIFTY Trend Summary\n")
        f.write(f"- **Close:** {nifty_close:.2f}\n")
        f.write(f"- **SMA50:** {nifty_sma50:.2f}\n")
        f.write(f"- **SMA200:** {nifty_sma200:.2f}\n")
        f.write(f"- **Distance from SMA200:** {nifty_dist_sma200:.2f}%\n")
        f.write(f"- **20-Day Return:** {nifty_20d_ret:.2f}%\n")
        f.write(f"- **60-Day Return:** {nifty_60d_ret:.2f}%\n\n")
        
        f.write(f"## 5. Market Breadth Summary (Universe: {total_stocks})\n")
        f.write(f"- **> SMA50:** {pct_above_sma50:.1f}%\n")
        f.write(f"- **> SMA200:** {pct_above_sma200:.1f}%\n")
        f.write(f"- **SMA50 > SMA200:** {pct_sma50_above_200:.1f}%\n")
        f.write(f"- **20-Day Highs:** {pct_20d_high:.1f}%\n")
        f.write(f"- **20-Day Lows:** {pct_20d_low:.1f}%\n")
        f.write(f"- **Average 20D Return:** {avg_20d_ret:.2f}%\n")
        f.write(f"- **Median 20D Return:** {med_20d_ret:.2f}%\n\n")
        
        f.write(f"## 6. Sector Breadth Summary\n")
        if has_sectors and not df_sector.empty:
            f.write(df_sector.to_markdown(index=False) + "\n\n")
        else:
            f.write("Sector data unavailable or missing from v2 scorecard.\n\n")
            
        f.write(f"## 7. Volatility / Risk\n")
        if vix_close is not None:
            f.write(f"- **India VIX Close:** {vix_close:.2f}\n")
            f.write(f"- **VIX 20D Change:** {vix_20d_chg:.2f}%\n\n")
        else:
            f.write("- **India VIX:** Data unavailable.\n\n")

        # ── P1: Path-Dependent Volatility Diagnostics section ──────────────
        f.write("## 8. Path-Dependent Volatility Diagnostics (P1 Research)\n")
        f.write("> Source: Zumbach (2022) — *Volatility is (Mostly) Path-Dependent*\n\n")
        if vol_state == "INSUFFICIENT_DATA":
            f.write("- **Status:** INSUFFICIENT_DATA — not enough history to compute.\n\n")
        else:
            def _fmt(v, suffix=""):
                return f"{v}{suffix}" if v is not None else "N/A"

            f.write(f"| Metric | Value |\n|---|---|\n")
            f.write(f"| **Volatility State** | `{vol_state}` |\n")
            f.write(f"| Realized Vol 20D (ann. %) | {_fmt(vol_diag.get('realized_vol20'), '%')} |\n")
            f.write(f"| Realized Vol 60D (ann. %) | {_fmt(vol_diag.get('realized_vol60'), '%')} |\n")
            f.write(f"| Vol20 / Vol60 Ratio | {_fmt(vol_diag.get('vol20_vol60_ratio'))} |\n")
            f.write(f"| Downside Vol 20D (ann. %) | {_fmt(vol_diag.get('downside_vol20'), '%')} |\n")
            f.write(f"| Downside Vol Ratio | {_fmt(vol_diag.get('downside_vol_ratio'))} |\n")
            f.write(f"| Vol Acceleration (vol20/prev_vol20) | {_fmt(vol_diag.get('vol_acceleration'))} |\n")
            f.write(f"| ATR14 % of Close | {_fmt(vol_diag.get('atr_pct_of_close'), '%')} |\n")
            f.write(f"| ATR Percentile (252D) | {_fmt(vol_diag.get('atr_percentile_252d'), '%')} |\n")
            f.write(f"| Days |move| > 1.5% (last 20D) | {_fmt(vol_diag.get('gap15_count_20d'))} |\n")
            f.write(f"| Days < -2% (last 20D) | {_fmt(vol_diag.get('down2pct_count_20d'))} |\n")
            f.write(f"| Max Single-Day Loss 20D | {_fmt(vol_diag.get('max_day_loss_20d_pct'), '%')} |\n")
            f.write(f"| Clustering Days (last 20D) | {_fmt(vol_diag.get('clustering_days_20d'))} |\n")
            f.write(f"| Clustering Score | {_fmt(vol_diag.get('clustering_score'))} |\n\n")

            # Interpretation text
            VOL_INTERP = {
                "CALM_PULLBACK": (
                    "Market is weak/below SMA200 but volatility remains low and shocks are absent. "
                    "Pool B: Normal dip-buying conditions. Breakout: Low noise, moderate risk."
                ),
                "NORMAL_WEAKNESS": (
                    "Mild volatility elevation with no clustering. Orderly decline in progress. "
                    "Pool B: Proceed with standard T1/T2 tranche discipline. Breakout: Caution — trend clarity is reduced."
                ),
                "VOLATILE_SELL_OFF": (
                    "Vol20 exceeds Vol60, downside vol is elevated, multiple shock days detected. "
                    "Pool B: Slow new entries; wait for clustering to fall. Breakout: High failure risk — avoid new breakout entries."
                ),
                "UNSTABLE_CRASH": (
                    "All danger flags active: high vol ratio, extreme ATR percentile, heavy clustering, severe single-day loss. "
                    "Pool B: Emergency Vault only — no new T1 entries. Breakout: Suspend entirely."
                ),
                "VOLATILITY_COOLDOWN": (
                    "Market still weak but Vol20 is falling vs previous 20D. Volatility is de-escalating. "
                    "Pool B: Early recovery signal — monitor for T1 re-entry readiness. Breakout: Watch for improved setups."
                ),
            }
            interp = VOL_INTERP.get(vol_state, "No interpretation available.")
            f.write(f"**Interpretation:** {interp}\n\n")

        f.write(f"## 9. Implications\n")
        f.write(f"- **Pool B (Mean Reversion):** {'Active - Ideal for finding dips' if 'BEAR' in critic_regime else 'Idle - Market is too strong'}.\n")
        f.write(f"- **Breakout Strategy:** {'Favorable - Good trend environment' if 'BULL' in critic_regime else 'High Risk - Breakouts may fail'}.\n")
        f.write(f"- **Volatility Layer:** `{vol_state}` — see Section 8 for per-strategy guidance.\n")
        f.write(f"- **Paper Trading:** Observe position sizing according to current regime.\n\n")
        
        f.write(f"## 10. Limitations & Warnings\n")
        f.write(f"> [!WARNING]\n")
        f.write(f"> This is a point-in-time diagnostic using daily closing prices. Breadth metrics can lag rapid reversals.\n\n")

        f.write(f"## 11. Disclaimer\n")
        f.write(f"**RESEARCH ONLY.** This agent does not modify `master_regime.json` or place trades.\n")
        f.write(f"Path-Dependent Volatility section is diagnostic only (P1 Research). "
                f"It does NOT feed into production Pool A/B logic.\n")

    print(f"Critic Agent complete. Output saved to {OUT_DIR}")

if __name__ == "__main__":
    main()
