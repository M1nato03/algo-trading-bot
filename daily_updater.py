"""
daily_updater.py — Post-Market Daily Portfolio Snapshot
Runs via Windows Task Scheduler every Mon-Fri at 3:45 PM IST (after market close)

What it does:
  1. Loads current paper portfolio from paper_trades.json
  2. Fetches closing prices for all holdings from yfinance
  3. Calculates unrealized P&L for each position
  4. Checks NIFTY regime (bull/bear via SMA-200)
  5. Saves everything to daily_prices.json (overwrite + append to history)
"""

import json
import os
import sys
from datetime import datetime
import yfinance as yf
import pandas as pd
from regime_manager import get_regime

sys.stdout.reconfigure(encoding='utf-8')

# ─── Constants ──────────────────────────────────────────────
TRADES_FILE = "paper_trades.json"
DAILY_FILE = "daily_prices.json"
STARTING_CAPITAL = 500000
NIFTY_EMA_PERIOD = 50

# ─── Helper Functions ───────────────────────────────────────
def get_closing_price(ticker):
    """Fetch today's closing price from yfinance."""
    try:
        df = yf.download(ticker + ".NS", period="5d",
                        auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        if not df.empty:
            return round(float(df["Close"].iloc[-1]), 2)
    except Exception as e:
        print(f"  ❌ Price fetch failed for {ticker}: {e}")
    return None

# check_nifty_regime() removed — centralised in regime_manager.py

# ─── Main Update Logic ─────────────────────────────────────
def run_daily_update():
    now = datetime.now()
    print(f"\n{'='*60}")
    print(f"DAILY PORTFOLIO UPDATE — {now.strftime('%Y-%m-%d %H:%M:%S IST')}")
    print(f"{'='*60}")

    # Step 1: Load portfolio
    if not os.path.exists(TRADES_FILE):
        print("  ❌ No paper_trades.json found — nothing to update")
        return

    with open(TRADES_FILE, "r") as f:
        portfolio = json.load(f)

    cash = portfolio.get("cash", STARTING_CAPITAL)
    positions = portfolio.get("positions", {})
    last_rebalance = portfolio.get("last_rebalance", "N/A")

    print(f"  Cash: ₹{cash:,.2f}")
    print(f"  Positions: {len(positions)}")
    print(f"  Last rebalance: {last_rebalance}")

    # Step 2: NIFTY regime — Single Source of Truth (regime_manager.py)
    print(f"\n📡 Checking NIFTY regime...")
    regime_data = get_regime()
    regime_emoji = "🟢" if regime_data["regime"] == "BULL" else "🔴"
    print(f"  NIFTY: ₹{regime_data['nifty']:,.0f} | 200-SMA: ₹{regime_data['sma200']:,.0f} | {regime_emoji} {regime_data['regime']} ({regime_data['gap_pct']:+.2f}%)")

    # Step 2.5: Inject Anomaly Scan
    print(f"\n🔬 Scanning for Statistical Anomalies...")
    today_anomalies = []
    try:
        from anomaly_detector import scan_anomalies
        today_anomalies = scan_anomalies()
    except Exception as e:
        print(f"  ⚠️ Anomaly detector failed: {e}")

    # Step 3: Fetch current prices and calculate P&L
    print(f"\n💰 Fetching closing prices...")
    holdings_snapshot = []
    total_holdings_value = 0

    for sym, pos in positions.items():
        shares = pos.get("shares", 0)
        entry_price = pos.get("entry_price", 0)
        entry_date = pos.get("entry_date", "N/A")

        if shares <= 0:
            print(f"  ⚠️ {sym}: 0 shares — skipping")
            continue

        current_price = get_closing_price(sym)
        if current_price is None:
            current_price = entry_price  # Fallback

        position_value = current_price * shares
        cost_basis = entry_price * shares
        unrealized_pnl = round(position_value - cost_basis, 2)
        pnl_pct = round(((current_price / entry_price) - 1) * 100, 2) if entry_price > 0 else 0
        total_holdings_value += position_value

        # Calculate days held
        try:
            days_held = (now - datetime.strptime(entry_date, "%Y-%m-%d")).days
        except Exception:
            days_held = 0

        holding = {
            "stock": sym,
            "shares": shares,
            "entry_price": round(entry_price, 2),
            "current_price": current_price,
            "position_value": round(position_value, 2),
            "unrealized_pnl": unrealized_pnl,
            "pnl_pct": pnl_pct,
            "entry_date": entry_date,
            "days_held": days_held
        }
        holdings_snapshot.append(holding)

        # Print each position
        arrow = "📈" if unrealized_pnl >= 0 else "📉"
        print(f"  {arrow} {sym}: {shares} shares | ₹{current_price:,.2f} | P&L: ₹{unrealized_pnl:,.2f} ({pnl_pct:+.2f}%) | {days_held}d held")

    # Step 4: Calculate portfolio totals
    total_value = cash + total_holdings_value
    overall_pnl = round(total_value - STARTING_CAPITAL, 2)
    overall_pnl_pct = round(((total_value / STARTING_CAPITAL) - 1) * 100, 2)

    print(f"\n📊 Portfolio Summary")
    print(f"  Total Value: ₹{total_value:,.2f}")
    print(f"  Overall P&L: ₹{overall_pnl:,.2f} ({overall_pnl_pct:+.2f}%)")

    # Step 5: Build daily snapshot
    daily_snapshot = {
        "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "regime": regime_data,
        "anomalies": today_anomalies,
        "portfolio": {
            "cash": round(cash, 2),
            "holdings_value": round(total_holdings_value, 2),
            "total_value": round(total_value, 2),
            "overall_pnl": overall_pnl,
            "overall_pnl_pct": overall_pnl_pct,
            "num_positions": len(holdings_snapshot),
            "last_rebalance": last_rebalance
        },
        "holdings": holdings_snapshot
    }

    # Step 6: Load existing history and append
    history = []
    if os.path.exists(DAILY_FILE):
        try:
            with open(DAILY_FILE, "r") as f:
                existing = json.load(f)
                history = existing.get("history", [])
        except Exception:
            history = []

    # Avoid duplicate entries for same date
    today_str = now.strftime("%Y-%m-%d")
    history = [h for h in history if h.get("date") != today_str]
    history.append(daily_snapshot)

    # Keep last 90 days max
    history = history[-90:]

    # Step 7: Save
    output = {
        "last_updated": now.strftime("%Y-%m-%d %H:%M:%S"),
        "latest": daily_snapshot,
        "history": history
    }

    with open(DAILY_FILE, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\n  ✅ Saved to {DAILY_FILE} ({len(history)} day(s) of history)")
    print(f"{'='*60}")

if __name__ == "__main__":
    run_daily_update()
