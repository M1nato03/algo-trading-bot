import json
import os
import re
from datetime import datetime, timedelta
from collections import Counter
from notifier import send_telegram_alert

PAPER_TRADES_PATH = "paper_trades.json"
DIP_BUYER_PATH = "dip_buyer_status.json"

def calculate_weekly_metrics():
    # 1. Data Loading
    paper_trades = {}
    if os.path.exists(PAPER_TRADES_PATH):
        with open(PAPER_TRADES_PATH, "r") as f:
            paper_trades = json.load(f)
            
    dip_buyer_status = {}
    if os.path.exists(DIP_BUYER_PATH):
        with open(DIP_BUYER_PATH, "r") as f:
            dip_buyer_status = json.load(f)

    # 2. Time Filtering
    today = datetime.today().date()
    seven_days_ago = today - timedelta(days=7)
    
    trade_history = paper_trades.get("trade_history", [])
    
    weekly_trades = []
    for trade in trade_history:
        trade_date_str = trade.get("date", "")
        try:
            trade_date = datetime.strptime(trade_date_str, "%Y-%m-%d").date()
            if seven_days_ago <= trade_date <= today:
                weekly_trades.append(trade)
        except ValueError:
            pass
            
    # 3. Metric Calculation
    realized_pnl = 0.0
    wins = 0
    losses = 0
    closed_trades = 0
    features_list = []
    
    for trade in weekly_trades:
        action = trade.get("action", "").upper()
        if action == "SELL":
            pnl = trade.get("pnl", 0.0)
            realized_pnl += pnl
            closed_trades += 1
            if pnl > 0:
                wins += 1
            else:
                losses += 1
                
        # Parse ML rationale/drivers on BUY trades
        if action == "BUY":
            rationale = trade.get("rationale", "") or trade.get("drivers", "")
            if rationale:
                # Example string: "Driven by: RSI_14, MACD, HV_20"
                # Strip prefix if it exists
                clean_rationale = rationale.replace("Driven by:", "").strip()
                # Split by comma
                features = [f.strip() for f in clean_rationale.split(",") if f.strip()]
                features_list.extend(features)
                
    win_rate = (wins / closed_trades * 100) if closed_trades > 0 else 0.0
    
    # Active Exposure
    # Pool A positions
    pool_a_positions = len(paper_trades.get("positions", {}))
    
    # Pool B positions
    # It can be from the "positions" array or by checking non-empty slots
    pool_b_data = dip_buyer_status.get("positions", [])
    if not pool_b_data:
        # Check slots if positions list is empty but might have active slots
        slots = dip_buyer_status.get("slots", [])
        pool_b_positions = sum(1 for s in slots if s.get("Symbol", "") not in ["— empty —", ""])
    else:
        pool_b_positions = len(pool_b_data)
        
    # Top ML Drivers
    top_drivers_str = "None"
    if features_list:
        counter = Counter(features_list)
        top_2_features = counter.most_common(2)
        top_drivers_str = ", ".join([f[0] for f in top_2_features])

    return {
        "closed_trades": closed_trades,
        "realized_pnl": realized_pnl,
        "win_rate": win_rate,
        "wins": wins,
        "losses": losses,
        "pool_a_positions": pool_a_positions,
        "pool_b_positions": pool_b_positions,
        "top_drivers": top_drivers_str
    }

def generate_tear_sheet():
    metrics = calculate_weekly_metrics()
    
    if metrics["closed_trades"] == 0 and metrics["pool_a_positions"] == 0 and metrics["pool_b_positions"] == 0:
        # If absolutely no activity and no positions
        message = "💤 No closed trades this week. System monitoring active."
    elif metrics["closed_trades"] == 0:
        # If there are open positions but no closed trades
        message = (
            "📊 <b>QUANT SNIPER WEEKLY TEAR SHEET</b> 📊\n"
            "💤 No closed trades this week.\n"
            f"📈 Active Positions: {metrics['pool_a_positions']} (Pool A), {metrics['pool_b_positions']} (Pool B)\n"
            "System monitoring active."
        )
    else:
        pnl_sign = "+" if metrics["realized_pnl"] >= 0 else ""
        message = (
            "📊 <b>QUANT SNIPER WEEKLY TEAR SHEET</b> 📊\n"
            f"💰 Realized PnL: {pnl_sign}₹{metrics['realized_pnl']:,.2f}\n"
            f"🎯 Win Rate: {metrics['win_rate']:.1f}% ({metrics['wins']} Wins / {metrics['losses']} Losses)\n"
            f"📈 Active Positions: {metrics['pool_a_positions']} (Pool A), {metrics['pool_b_positions']} (Pool B)\n"
            f"🧠 Top ML Drivers this week: {metrics['top_drivers']}"
        )
        
    return message

def main():
    print("Generating Weekly Tear Sheet...")
    message = generate_tear_sheet()
    print("Formatted Message:")
    print("-" * 40)
    print(message.replace("<b>", "").replace("</b>", ""))
    print("-" * 40)
    
    print("Sending to Telegram...")
    send_telegram_alert(message)
    print("Execution complete.")

if __name__ == "__main__":
    main()
