"""
pool_b_history.py — Pool B Complete Trade History & Analytics Engine
═══════════════════════════════════════════════════════════════════════
Standalone module that provides:

  1. TRADE LOGGING      — every entry/exit recorded to pool_b_history.json
                          with unique trade IDs and full metadata
  2. PERFORMANCE ANALYTICS — win rate, avg holding, best/worst trade, etc.
  3. MONTHLY REPORT    — monthly_report.json with per-month breakdown
  4. DASHBOARD EXPORT  — pool_b_analytics.json consumed by dashboard_v2.py

Integration with pool_b_scanner.py:
  - Call log_entry() right after _buy_tranche() executes
  - Call log_exit() right after _sell_position() executes
  - Call run_analytics() at the end of every scanning run

Usage (standalone):
  python pool_b_history.py --rebuild   Rebuild history from dip_buyer_trades.json
  python pool_b_history.py --report    Print analytics to console only
  python pool_b_history.py --export    Generate all JSON outputs

Built by: Jenil (IITRAM) — Quant Sniper Dynamic v8 | Pool B Analytics
"""

import json
import os
import sys
import argparse
from datetime import datetime, date, timedelta
from collections import defaultdict

from runtime_utils import configure_utf8, safe_load_json, safe_write_json

configure_utf8()

# ─── Paths ────────────────────────────────────────────────────────────────────
SCRIPT_DIR      = os.path.dirname(os.path.abspath(__file__))
TRADES_FILE     = os.path.join(SCRIPT_DIR, "dip_buyer_trades.json")   # source of truth
HISTORY_FILE    = os.path.join(SCRIPT_DIR, "pool_b_history.json")     # rich per-trade records
ANALYTICS_FILE  = os.path.join(SCRIPT_DIR, "pool_b_analytics.json")   # dashboard export
MONTHLY_FILE    = os.path.join(SCRIPT_DIR, "monthly_report.json")     # monthly breakdown

# ─── Constants ────────────────────────────────────────────────────────────────
POOL_B_CAPITAL  = 5_00_000.0   # ₹5,00,000 starting capital
COMMISSION      = 0.001        # 0.1% per side


# ═══════════════════════════════════════════════════════════════════════════════
# 1. ATOMIC JSON I/O
# ═══════════════════════════════════════════════════════════════════════════════

def _load_json(path, default=None):
    """Safe JSON loader — returns `default` on any failure."""
    if default is None:
        default = {}
    return safe_load_json(path, default, create_if_missing=False)


def _save_json(path, data):
    """Atomic write: tmp → replace."""
    safe_write_json(path, data)


def _fmt_inr(val):
    """Indian ₹ formatting for console output."""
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


# ═══════════════════════════════════════════════════════════════════════════════
# 2. TRADE ID GENERATOR
# ═══════════════════════════════════════════════════════════════════════════════

def _next_trade_id(history: dict) -> str:
    """
    Generate next trade ID: PB001, PB002 …
    Reads the highest existing ID and increments it.
    """
    trades = history.get("trades", [])
    if not trades:
        return "PB001"
    existing_nums = []
    for t in trades:
        tid = t.get("trade_id", "")
        if tid.startswith("PB") and tid[2:].isdigit():
            existing_nums.append(int(tid[2:]))
    if not existing_nums:
        return "PB001"
    return f"PB{max(existing_nums) + 1:03d}"


# ═══════════════════════════════════════════════════════════════════════════════
# 3. CORE LOGGING API  (called by pool_b_scanner.py)
# ═══════════════════════════════════════════════════════════════════════════════

def log_entry(ticker: str, name: str, tranche: int, shares: int,
              entry_price: float, capital_deployed: float,
              entry_date: str = None) -> str:
    """
    Record a new Pool B entry (buy trade) into pool_b_history.json.

    Returns the generated trade_id so pool_b_scanner can store it in the
    position record for easy exit matching.

    Args:
        ticker:           e.g. "HDFC.NS"
        name:             Clean symbol name e.g. "HDFC"
        tranche:          1, 2, or 3
        shares:           Number of shares bought
        entry_price:      Price at which bought (close price)
        capital_deployed: Total cash deployed including commission
        entry_date:       YYYY-MM-DD string (defaults to today)

    Returns:
        trade_id string e.g. "PB007"
    """
    history = _load_json(HISTORY_FILE, {"trades": [], "last_updated": None})
    trade_id = _next_trade_id(history)
    today = entry_date or date.today().strftime("%Y-%m-%d")

    record = {
        "trade_id":         trade_id,
        "symbol":           name,
        "ticker":           ticker,
        "entry_date":       today,
        "entry_price":      round(entry_price, 2),
        "tranche":          f"T{tranche}",
        "shares":           shares,
        "capital_deployed": round(capital_deployed, 2),
        "exit_date":        None,
        "exit_price":       None,
        "exit_reason":      None,
        "pnl":              None,
        "pnl_pct":          None,
        "holding_days":     None,
        "status":           "OPEN",
    }

    history["trades"].append(record)
    history["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _save_json(HISTORY_FILE, history)

    print(f"  📝 [HISTORY] Logged entry {trade_id}: {name} T{tranche} "
          f"× {shares} sh @ ₹{entry_price:.2f} ({_fmt_inr(capital_deployed)})")
    return trade_id


def log_exit(ticker: str, exit_price: float, exit_reason: str,
             exit_date: str = None):
    """
    Update all OPEN records for `ticker` with exit info and calculate P&L.
    Marks status = "CLOSED".

    Args:
        ticker:       e.g. "HDFC.NS"
        exit_price:   Price at which position was sold
        exit_reason:  e.g. "SMA200_MEAN_REVERSION" or "STOP_LOSS -28.0%"
        exit_date:    YYYY-MM-DD (defaults to today)
    """
    history = _load_json(HISTORY_FILE, {"trades": [], "last_updated": None})
    today = exit_date or date.today().strftime("%Y-%m-%d")

    closed_count = 0
    for record in history["trades"]:
        if record.get("ticker") == ticker and record.get("status") == "OPEN":
            entry_price = record["entry_price"]
            shares      = record["shares"]
            cap         = record["capital_deployed"]

            # P&L calculation (after commission on both sides)
            proceeds    = shares * exit_price * (1 - COMMISSION)
            pnl         = proceeds - cap
            pnl_pct     = (pnl / cap) * 100 if cap > 0 else 0.0

            # Holding period
            try:
                entry_dt = datetime.strptime(record["entry_date"], "%Y-%m-%d").date()
                exit_dt  = datetime.strptime(today, "%Y-%m-%d").date()
                holding  = (exit_dt - entry_dt).days
            except Exception:
                holding = None

            record["exit_date"]      = today
            record["exit_price"]     = round(exit_price, 2)
            record["exit_reason"]    = exit_reason
            record["pnl"]            = round(pnl, 2)
            record["pnl_pct"]        = round(pnl_pct, 2)
            record["holding_days"]   = holding
            record["status"]         = "CLOSED"
            closed_count += 1

    if closed_count:
        history["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        _save_json(HISTORY_FILE, history)
        print(f"  📝 [HISTORY] Closed {closed_count} record(s) for {ticker} "
              f"@ ₹{exit_price:.2f} | reason: {exit_reason}")
    else:
        print(f"  ⚠️  [HISTORY] No open records found for {ticker} to close")


# ═══════════════════════════════════════════════════════════════════════════════
# 4. REBUILD FROM dip_buyer_trades.json  (back-fill existing data)
# ═══════════════════════════════════════════════════════════════════════════════

def _rebuild_from_scanner_data_legacy():
    """
    Read dip_buyer_trades.json (the scanner's flat trade_history list) and
    reconstruct pool_b_history.json with proper trade IDs and status.

    This is idempotent — safe to run multiple times.
    It only adds records that don't already exist (matched by date+symbol+tranche).
    """
    print("\n🔄 Rebuilding pool_b_history.json from dip_buyer_trades.json...")

    raw = _load_json(TRADES_FILE)
    flat_history = raw.get("trade_history", [])
    open_positions = raw.get("positions", {})
    open_position_tickers = {
        ticker for ticker, pos in open_positions.items()
        if isinstance(pos, dict) and pos.get("total_shares", 0) > 0
    }

    history = _load_json(HISTORY_FILE, {"trades": [], "last_updated": None})

    # Source of truth for slots is dip_buyer_trades.json positions.
    # If a historical OPEN record no longer has a live position, it is stale.
    reconciled = 0
    for rec in history.get("trades", []):
        if rec.get("status") == "OPEN" and rec.get("ticker") not in open_position_tickers:
            rec["status"] = "CLOSED_UNKNOWN"
            rec["exit_reason"] = rec.get("exit_reason") or "NOT_IN_CURRENT_POSITIONS"
            reconciled += 1

    # Build lookup of existing records to avoid duplicates
    # Key: (symbol, date, tranche or "SELL")
    existing_keys = set()
    for rec in history["trades"]:
        if rec["status"] == "OPEN":
            key = (rec["symbol"], rec["entry_date"], rec["tranche"])
        else:
            key = (rec["symbol"], rec["exit_date"], "SELL")
        existing_keys.add(key)

    # Pair BUYs with SELLs from the flat history
    buy_records  = [t for t in flat_history if t.get("action") == "BUY"]
    sell_records = {
        t.get("symbol"): t
        for t in flat_history
        if t.get("action") == "SELL"
    }

    added = 0
    for buy in buy_records:
        sym    = buy.get("symbol", "")
        trn    = f"T{buy.get('tranche', 1)}"
        b_date = buy.get("date", "")
        key    = (sym, b_date, trn)
        if key in existing_keys:
            continue

        ticker  = buy.get("ticker", sym + ".NS")
        shares  = buy.get("shares", 0)
        ep      = buy.get("entry_price", 0.0)
        cap     = buy.get("cost_incl_comm", shares * ep)

        # Check if this position was subsequently sold
        sell = sell_records.get(sym)
        if sell:
            status      = "CLOSED"
            exit_date   = sell.get("date")
            exit_price  = sell.get("exit_price", 0.0)
            exit_reason = sell.get("reason", "UNKNOWN")
            pnl         = sell.get("pnl", None)
            pnl_pct     = sell.get("pnl_pct", None)
            try:
                entry_dt  = datetime.strptime(b_date, "%Y-%m-%d").date()
                exit_dt   = datetime.strptime(exit_date, "%Y-%m-%d").date()
                holding   = (exit_dt - entry_dt).days
            except Exception:
                holding = None
        else:
            # Still open — check against current positions
            is_open  = ticker in open_position_tickers
            status   = "OPEN" if is_open else "CLOSED_UNKNOWN"
            exit_date = exit_price = exit_reason = pnl = pnl_pct = holding = None

        trade_id = _next_trade_id(history)
        record = {
            "trade_id":         trade_id,
            "symbol":           sym,
            "ticker":           ticker,
            "entry_date":       b_date,
            "entry_price":      round(ep, 2),
            "tranche":          trn,
            "shares":           shares,
            "capital_deployed": round(cap, 2),
            "exit_date":        exit_date,
            "exit_price":       exit_price,
            "exit_reason":      exit_reason,
            "pnl":              round(pnl, 2) if pnl is not None else None,
            "pnl_pct":          round(pnl_pct, 2) if pnl_pct is not None else None,
            "holding_days":     holding,
            "status":           status,
        }
        history["trades"].append(record)
        existing_keys.add(key)
        added += 1

    history["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _save_json(HISTORY_FILE, history)
    if reconciled:
        print(f"  ✅ Reconciled {reconciled} stale OPEN record(s) to CLOSED_UNKNOWN.")
    print(f"  ✅ Added {added} new records. Total: {len(history['trades'])} trades.")
    return history


# ═══════════════════════════════════════════════════════════════════════════════
# 5. PERFORMANCE ANALYTICS ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

def rebuild_from_scanner_data():
    """
    Rebuild pool_b_history.json from dip_buyer_trades.json.

    dip_buyer_trades.json is the scanner source of truth. This function
    rebuilds the derived history from scratch so stale OPEN records and
    duplicate rows cannot survive from an older sync.
    """
    print("\nRebuilding pool_b_history.json from dip_buyer_trades.json...")

    raw = _load_json(TRADES_FILE)
    # JAMBVANT J1: the BULL-sweep ETF trades and the transfers to Pool A are not dip trades;
    # the dip history and its analytics stay dip-only.
    flat_history = [t for t in raw.get("trade_history", [])
                    if not t.get("sweep") and t.get("action") in ("BUY", "SELL")]
    open_positions = raw.get("positions", {})
    open_position_tickers = {
        ticker
        for ticker, pos in open_positions.items()
        if isinstance(pos, dict) and pos.get("total_shares", 0) > 0
    }

    history = {"trades": [], "last_updated": None}

    def _parse_date(value):
        try:
            return datetime.strptime(str(value), "%Y-%m-%d").date()
        except Exception:
            return None

    def _symbol_keys(record):
        return {
            str(record.get("symbol", "")).upper(),
            str(record.get("ticker", "")).replace(".NS", "").replace(".BO", "").upper(),
        }

    sell_records_by_key = defaultdict(list)
    for sell in flat_history:
        if sell.get("action") != "SELL":
            continue
        for key in _symbol_keys(sell):
            if key:
                sell_records_by_key[key].append(sell)

    for sells in sell_records_by_key.values():
        sells.sort(key=lambda t: _parse_date(t.get("date")) or date.min)

    def _matching_sell(buy):
        buy_date = _parse_date(buy.get("date"))
        candidates = []
        seen = set()
        for key in _symbol_keys(buy):
            for sell in sell_records_by_key.get(key, []):
                marker = (
                    sell.get("symbol"),
                    sell.get("ticker"),
                    sell.get("date"),
                    sell.get("exit_price"),
                )
                if marker not in seen:
                    seen.add(marker)
                    candidates.append(sell)

        for sell in candidates:
            sell_date = _parse_date(sell.get("date"))
            if not buy_date or not sell_date or sell_date >= buy_date:
                return sell
        return None

    buy_records = [t for t in flat_history if t.get("action") == "BUY"]

    for idx, buy in enumerate(buy_records, start=1):
        sym = buy.get("symbol", "")
        ticker = buy.get("ticker", sym + ".NS")
        tranche = f"T{buy.get('tranche', 1)}"
        entry_date = buy.get("date", "")
        shares = buy.get("shares", 0)
        entry_price = buy.get("entry_price", 0.0)
        capital_deployed = buy.get("cost_incl_comm", shares * entry_price)

        sell = _matching_sell(buy)
        if sell:
            status = "CLOSED"
            exit_date = sell.get("date")
            exit_price = sell.get("exit_price", 0.0)
            exit_reason = sell.get("reason", "UNKNOWN")
            pnl = sell.get("pnl", None)
            pnl_pct = sell.get("pnl_pct", None)
            try:
                entry_dt = datetime.strptime(entry_date, "%Y-%m-%d").date()
                exit_dt = datetime.strptime(exit_date, "%Y-%m-%d").date()
                holding_days = (exit_dt - entry_dt).days
            except Exception:
                holding_days = None
        else:
            is_open = ticker in open_position_tickers
            status = "OPEN" if is_open else "CLOSED_UNKNOWN"
            exit_date = None
            exit_price = None
            exit_reason = None if is_open else "NOT_IN_CURRENT_POSITIONS"
            pnl = None
            pnl_pct = None
            holding_days = None

        history["trades"].append({
            "trade_id": f"PB{idx:03d}",
            "symbol": sym,
            "ticker": ticker,
            "entry_date": entry_date,
            "entry_price": round(entry_price, 2),
            "tranche": tranche,
            "shares": shares,
            "capital_deployed": round(capital_deployed, 2),
            "exit_date": exit_date,
            "exit_price": exit_price,
            "exit_reason": exit_reason,
            "pnl": round(pnl, 2) if pnl is not None else None,
            "pnl_pct": round(pnl_pct, 2) if pnl_pct is not None else None,
            "holding_days": holding_days,
            "status": status,
        })

    history["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _save_json(HISTORY_FILE, history)
    print(f"  Rebuilt {len(history['trades'])} records from scanner source.")
    return history


def compute_analytics(history: dict = None) -> dict:
    """
    Calculate all performance metrics from pool_b_history.json.
    Returns a dict ready to be saved as pool_b_analytics.json.
    """
    if history is None:
        history = _load_json(HISTORY_FILE, {"trades": []})

    trades = history.get("trades", [])
    closed = [t for t in trades if t.get("status") == "CLOSED" and t.get("pnl") is not None]
    open_t = [t for t in trades if t.get("status") == "OPEN"]
    open_unique_tickers = {
        t.get("ticker") for t in open_t
        if t.get("ticker")
    }

    # ── Basic counts ──────────────────────────────────────────────────────────
    total_trades  = len(trades)
    total_closed  = len(closed)
    total_open    = len(open_unique_tickers)
    total_open_tranches = len(open_t)

    # ── Win / Loss ────────────────────────────────────────────────────────────
    winners = [t for t in closed if t["pnl"] >= 0]
    losers  = [t for t in closed if t["pnl"] < 0]
    win_rate = (len(winners) / total_closed * 100) if total_closed > 0 else 0.0

    # ── P&L metrics ───────────────────────────────────────────────────────────
    total_realized_pnl = sum(t["pnl"] for t in closed)
    avg_pnl_per_trade  = (total_realized_pnl / total_closed) if total_closed > 0 else 0.0

    pnl_pcts = [t["pnl_pct"] for t in closed if t.get("pnl_pct") is not None]
    avg_pnl_pct = (sum(pnl_pcts) / len(pnl_pcts)) if pnl_pcts else 0.0

    # ── Best / Worst ──────────────────────────────────────────────────────────
    best_trade  = max(closed, key=lambda t: t["pnl"], default=None)
    worst_trade = min(closed, key=lambda t: t["pnl"], default=None)

    def _trade_summary(t):
        if t is None:
            return None
        return {
            "trade_id":    t["trade_id"],
            "symbol":      t["symbol"],
            "tranche":     t["tranche"],
            "pnl":         t["pnl"],
            "pnl_pct":     t.get("pnl_pct"),
            "entry_date":  t["entry_date"],
            "exit_date":   t.get("exit_date"),
            "holding_days": t.get("holding_days"),
        }

    # ── Holding period ────────────────────────────────────────────────────────
    holding_days_list = [t["holding_days"] for t in closed
                         if t.get("holding_days") is not None]
    avg_holding_days = (sum(holding_days_list) / len(holding_days_list)
                        if holding_days_list else 0.0)

    # ── Capital deployed ──────────────────────────────────────────────────────
    # Total capital ever deployed (sum of all entry buys)
    total_deployed = sum(t.get("capital_deployed", 0) for t in trades)
    # Currently deployed (open positions)
    current_deployed = sum(t.get("capital_deployed", 0) for t in open_t)

    # ── Tranche frequency ─────────────────────────────────────────────────────
    tranche_counts = {"T1": 0, "T2": 0, "T3": 0}
    for t in trades:
        trn = t.get("tranche", "T1")
        tranche_counts[trn] = tranche_counts.get(trn, 0) + 1

    # ── Exit reason breakdown ─────────────────────────────────────────────────
    exit_reasons = defaultdict(int)
    for t in closed:
        reason = t.get("exit_reason", "UNKNOWN") or "UNKNOWN"
        # Normalize: "STOP_LOSS -28.0%" → "STOP_LOSS"
        reason_key = reason.split(" ")[0] if reason else "UNKNOWN"
        exit_reasons[reason_key] += 1

    # ── Portfolio return ──────────────────────────────────────────────────────
    total_return_pct = (total_realized_pnl / POOL_B_CAPITAL * 100
                        if POOL_B_CAPITAL > 0 else 0.0)

    # ── Profit factor ─────────────────────────────────────────────────────────
    gross_profit = sum(t["pnl"] for t in winners) if winners else 0.0
    gross_loss   = abs(sum(t["pnl"] for t in losers)) if losers else 0.0
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else float("inf")

    analytics = {
        "generated_at":         datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_trades":          total_trades,
        "open_trades":           total_open,
        "open_tranche_records":   total_open_tranches,
        "closed_trades":         total_closed,
        "win_rate_pct":          round(win_rate, 1),
        "winners":               len(winners),
        "losers":                len(losers),
        "total_realized_pnl":    round(total_realized_pnl, 2),
        "total_return_pct":      round(total_return_pct, 2),
        "avg_pnl_per_trade":     round(avg_pnl_per_trade, 2),
        "avg_pnl_pct":           round(avg_pnl_pct, 2),
        "avg_holding_days":      round(avg_holding_days, 1),
        "gross_profit":          round(gross_profit, 2),
        "gross_loss":            round(gross_loss, 2),
        "profit_factor":         round(profit_factor, 2) if profit_factor != float("inf") else 9999.0,
        "total_capital_deployed": round(total_deployed, 2),
        "current_deployed":      round(current_deployed, 2),
        "tranche_frequency":     tranche_counts,
        "exit_reason_breakdown": dict(exit_reasons),
        "best_trade":            _trade_summary(best_trade),
        "worst_trade":           _trade_summary(worst_trade),
        "open_positions_detail": [
            {
                "trade_id":        t["trade_id"],
                "symbol":          t["symbol"],
                "tranche":         t["tranche"],
                "entry_date":      t["entry_date"],
                "entry_price":     t["entry_price"],
                "shares":          t["shares"],
                "capital_deployed": t["capital_deployed"],
            }
            for t in open_t
        ],
    }

    return analytics


# ═══════════════════════════════════════════════════════════════════════════════
# 6. MONTHLY REPORT GENERATOR
# ═══════════════════════════════════════════════════════════════════════════════

def compute_monthly_report(history: dict = None) -> list:
    """
    Build a month-by-month breakdown of Pool B performance.
    Returns a list of monthly dicts, ordered oldest → newest.
    """
    if history is None:
        history = _load_json(HISTORY_FILE, {"trades": []})

    closed = [t for t in history.get("trades", [])
              if t.get("status") == "CLOSED" and t.get("pnl") is not None]

    # Group closed trades by their exit month
    monthly: dict = defaultdict(list)
    for t in closed:
        exit_date = t.get("exit_date")
        if not exit_date:
            continue
        try:
            month_key = exit_date[:7]  # "YYYY-MM"
            monthly[month_key].append(t)
        except Exception:
            pass

    report = []
    for month_key in sorted(monthly.keys()):
        month_trades = monthly[month_key]
        winners = [t for t in month_trades if t["pnl"] >= 0]
        losers  = [t for t in month_trades if t["pnl"] < 0]
        total_pnl = sum(t["pnl"] for t in month_trades)
        win_rate  = (len(winners) / len(month_trades) * 100) if month_trades else 0.0

        # Best/worst by absolute pnl_pct
        best  = max(month_trades, key=lambda t: t["pnl"])
        worst = min(month_trades, key=lambda t: t["pnl"])

        # Capital utilization = capital deployed that month / Pool B capital
        cap_deployed = sum(t.get("capital_deployed", 0) for t in month_trades)
        cap_util_pct = (cap_deployed / POOL_B_CAPITAL * 100) if POOL_B_CAPITAL > 0 else 0.0

        report.append({
            "month":             month_key,
            "trades":            len(month_trades),
            "winners":           len(winners),
            "losers":            len(losers),
            "win_rate_pct":      round(win_rate, 1),
            "total_pnl":         round(total_pnl, 2),
            "best_performer":    best["symbol"],
            "best_pnl":          round(best["pnl"], 2),
            "best_pnl_pct":      round(best.get("pnl_pct", 0), 2),
            "worst_performer":   worst["symbol"],
            "worst_pnl":         round(worst["pnl"], 2),
            "worst_pnl_pct":     round(worst.get("pnl_pct", 0), 2),
            "capital_deployed":  round(cap_deployed, 2),
            "capital_util_pct":  round(cap_util_pct, 1),
        })

    return report


# ═══════════════════════════════════════════════════════════════════════════════
# 7. FULL PIPELINE — run_analytics()  (called by pool_b_scanner.py)
# ═══════════════════════════════════════════════════════════════════════════════

def run_analytics():
    """
    Full analytics pipeline:
      1. Load history
      2. Compute analytics → save pool_b_analytics.json
      3. Compute monthly report → save monthly_report.json
      4. Print console summary

    Called at the end of every pool_b_scanner.py run.
    """
    history  = _load_json(HISTORY_FILE, {"trades": []})
    analytics = compute_analytics(history)
    _save_json(ANALYTICS_FILE, analytics)

    monthly = compute_monthly_report(history)
    _save_json(MONTHLY_FILE, {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                               "months": monthly})

    # Console summary
    print("\n" + "=" * 60)
    print("  📊 POOL B ANALYTICS SUMMARY")
    print("=" * 60)
    print(f"  Total Trades      : {analytics['total_trades']} "
          f"({analytics['open_trades']} open positions, {analytics['closed_trades']} closed)")
    if analytics.get("open_tranche_records") != analytics.get("open_trades"):
        print(f"  Open Tranches     : {analytics['open_tranche_records']} records "
              f"(slot count is unique tickers)")
    print(f"  Win Rate          : {analytics['win_rate_pct']:.1f}%  "
          f"({analytics['winners']}W / {analytics['losers']}L)")
    print(f"  Total Realized P&L: {_fmt_inr(analytics['total_realized_pnl'])}  "
          f"({analytics['total_return_pct']:+.2f}%)")
    print(f"  Avg P&L / Trade   : {_fmt_inr(analytics['avg_pnl_per_trade'])}  "
          f"({analytics['avg_pnl_pct']:+.2f}%)")
    print(f"  Avg Holding Days  : {analytics['avg_holding_days']:.1f} days")
    print(f"  Profit Factor     : {analytics['profit_factor']:.2f}x")
    print(f"  Capital Deployed  : {_fmt_inr(analytics['total_capital_deployed'])}")
    print(f"  Tranche Split     : T1={analytics['tranche_frequency'].get('T1',0)} "
          f"| T2={analytics['tranche_frequency'].get('T2',0)} "
          f"| T3={analytics['tranche_frequency'].get('T3',0)}")
    if analytics.get("best_trade"):
        b = analytics["best_trade"]
        print(f"  Best Trade        : {b['symbol']} T{b.get('tranche','')} "
              f"{_fmt_inr(b['pnl'])} ({b.get('pnl_pct',0):+.1f}%)")
    if analytics.get("worst_trade"):
        w = analytics["worst_trade"]
        print(f"  Worst Trade       : {w['symbol']} T{w.get('tranche','')} "
              f"{_fmt_inr(w['pnl'])} ({w.get('pnl_pct',0):+.1f}%)")
    print(f"\n  💾 Saved → pool_b_analytics.json, monthly_report.json")
    print("=" * 60 + "\n")

    return analytics


# ═══════════════════════════════════════════════════════════════════════════════
# 8. INTEGRATION HELPERS for pool_b_scanner.py
# ═══════════════════════════════════════════════════════════════════════════════

def on_buy(ticker: str, name: str, tranche: int, shares: int,
           entry_price: float, capital_deployed: float,
           entry_date: str = None) -> str:
    """
    Drop-in hook for pool_b_scanner._buy_tranche().
    Logs the entry and returns the trade_id.
    Safe to call — will not crash even if history file is missing.
    """
    try:
        return log_entry(ticker, name, tranche, shares,
                         entry_price, capital_deployed, entry_date)
    except Exception as e:
        print(f"  ⚠️  [HISTORY] on_buy failed (non-fatal): {e}")
        return "ERROR"


def on_sell(ticker: str, exit_price: float, exit_reason: str,
            exit_date: str = None):
    """
    Drop-in hook for pool_b_scanner._sell_position().
    Closes open history records for the ticker.
    Safe to call — will not crash.
    """
    try:
        log_exit(ticker, exit_price, exit_reason, exit_date)
    except Exception as e:
        print(f"  ⚠️  [HISTORY] on_sell failed (non-fatal): {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# 9. CLI ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Pool B History & Analytics Engine"
    )
    parser.add_argument("--rebuild", action="store_true",
                        help="Rebuild history from dip_buyer_trades.json")
    parser.add_argument("--report",  action="store_true",
                        help="Print analytics summary to console (no file writes)")
    parser.add_argument("--export",  action="store_true",
                        help="Run full analytics and save all JSON files")
    args = parser.parse_args()

    if not (args.rebuild or args.report or args.export):
        parser.print_help()
        return

    if args.rebuild:
        history = rebuild_from_scanner_data()
        print(f"\n✅ History rebuilt: {len(history.get('trades', []))} records")

    if args.report:
        history  = _load_json(HISTORY_FILE, {"trades": []})
        analytics = compute_analytics(history)
        # Print detailed report to console without saving
        print("\n" + "=" * 60)
        print("  📊 POOL B PERFORMANCE REPORT")
        print("=" * 60)
        for k, v in analytics.items():
            if k not in ("open_positions_detail", "best_trade", "worst_trade"):
                print(f"  {k:<30}: {v}")
        if analytics.get("best_trade"):
            print(f"\n  🏆 Best Trade   : {analytics['best_trade']}")
        if analytics.get("worst_trade"):
            print(f"  💀 Worst Trade  : {analytics['worst_trade']}")

        monthly = compute_monthly_report(history)
        if monthly:
            print(f"\n  📅 MONTHLY BREAKDOWN ({len(monthly)} months)")
            print(f"  {'Month':<10} {'Trades':>6} {'Win%':>6} {'P&L':>12}")
            print("  " + "-" * 38)
            for m in monthly:
                print(f"  {m['month']:<10} {m['trades']:>6} {m['win_rate_pct']:>5.1f}% "
                      f"{_fmt_inr(m['total_pnl']):>12}")
        print("=" * 60)

    if args.export:
        run_analytics()


if __name__ == "__main__":
    main()
