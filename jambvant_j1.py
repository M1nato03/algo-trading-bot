"""
jambvant_j1.py - JAMBVANT rule change J1 (Jenil's yes 2026-11-07)
================================================================================
Tested as arm J1 of quant_panel P100-A102 (prereg 85c11e9, result 846e773):
CAGR 21.12% vs 16.49% today, worst fall -28.23% vs -37.00% (Rs 10L, after tax,
2014-2025), J1 - B0 > 0 in 12/12 leave-one-year-out. Build brief:
quant_panel briefs/build_jambvant_j1.md (349b11b).

Rules implemented here (Pool B's dip-buying rules are NOT touched):

1. Pool A = the main book `dial_s31_gg30`, always on. quant_panel computes the
   target weights (pool_a_targets.py) and the director commits them to
   `pool_a_main_book_targets.json`. On the first run after a NEW targets file
   (signal_date differs from the applied one in paper_trades.json) Pool A is
   rebalanced to those weights at this run's closes, whole shares. If no new
   file arrives Pool A simply holds. No stop-loss. This executor is the ONLY
   code allowed to trade Pool A (paper_trader.py momentum / BEAR gold-debt
   rotation and master_moc_pipeline.py no longer place Pool A orders while the
   targets file exists).
2. Pool B BULL sweep: on every run where master_regime.json's CONFIRMED regime
   is BULL and Pool B free cash >= Rs 1,000: 30% buys GOLDBEES 70 / gilt ETF 30
   held inside Pool B (`sweep_etfs`, trades tagged sweep); 70% is transferred
   to Pool A for good (explicit TRANSFER_OUT / TRANSFER_IN entries) and
   invested into Pool A's current target weights at this run's closes.
3. Confirmed BEAR: Pool B sells its sweep ETFs; the cash funds dip buying under
   the unchanged rules (from the next scan, as in the A102 test where the money
   moves happened at the close AFTER Pool B's own trades). Pool A keeps its money.

Paper costs: the bot's paper-cost convention, COMMISSION 0.1% per side
(pool_b_scanner.COMMISSION). The bot does not model DP charges, so none here.

Run order in CI: after the Pool B scanner stage (scripts/run_daily_paper_bot_ci.py).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
from datetime import datetime
from typing import Callable

from runtime_utils import safe_load_json, safe_write_json

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TARGETS_FILE = "pool_a_main_book_targets.json"
POOL_A_FILE = "paper_trades.json"
POOL_B_FILE = "dip_buyer_trades.json"
REGIME_FILE = "master_regime.json"

COMMISSION = 0.001          # = pool_b_scanner.COMMISSION, the bot's paper cost per side
SWEEP_MIN = 1_000.0         # house S33 sweep floor (A102: free cash below Rs 1,000 waits)
TO_POOL_A = 0.70            # 70% of the swept cash goes to Pool A for good
GOLD_ETF = "GOLDBEES.NS"
# Gilt ETF: LTGILTBEES (the tested gilt leg). yfinance returned LTGILTBEES.NS closes
# on 2026-11-07 (29.57 / 29.79 / 29.72 for 4-6 Nov), so EBBETF0430 is not needed.
GILT_ETF = "LTGILTBEES.NS"
SWEEP_ETF_SPLIT = ((GOLD_ETF, 0.70), (GILT_ETF, 0.30))
MIN_TRADE = 5_000.0         # harness-v2 MIN_TRADE of the tested engine: re-weights of a held
                            # stock below Rs 5k are skipped (entries and full exits always trade)
MAIN_BOOK = "MAIN_BOOK"
SWEEP_TAG = "POOL_B_SWEEP_ETF"
TRANSFER_TAG = "J1_TRANSFER"
PRICE_MAX_AGE_DAYS = 5      # a close older than this is not "this run's close": the name is skipped


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def _key(ticker: str) -> str:
    """Pool A position key = NSE symbol without .NS (paper_trader.py convention)."""
    return ticker[:-3] if ticker.endswith(".NS") else ticker


def _ticker(key_or_ticker: str) -> str:
    return key_or_ticker if key_or_ticker.endswith(".NS") else key_or_ticker + ".NS"


def _r2(x: float) -> float:
    return round(float(x), 2)


def file_sha256(path: str) -> str | None:
    if not os.path.exists(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_targets(path: str) -> dict:
    """Read and check the committed targets file. Returns
    {"signal_date", "order": [tickers, ETF legs first then stocks by rank], "weights": {ticker: w}, "sha256", "raw"}.
    The targets' gilt leg is mapped onto GILT_ETF (the gilt the bot can price)."""
    raw = safe_load_json(path, None, create_if_missing=False)
    if not isinstance(raw, dict) or not raw.get("signal_date") or not raw.get("targets"):
        raise ValueError(f"{path}: not a Pool A main-book targets file")
    weights: dict[str, float] = {}
    etfs, stocks = [], []
    gilt_src = _ticker(str(raw.get("gilt_symbol", "LTGILTBEES")))
    for row in raw["targets"]:
        t = _ticker(str(row["symbol"]))
        if t == gilt_src:
            t = GILT_ETF
        w = float(row["weight"])
        if not (w > 0) or t in weights:
            raise ValueError(f"{path}: bad or duplicate weight for {t}")
        weights[t] = w
        (etfs if row.get("leg") == "gold/gilt" or t in (GOLD_ETF, GILT_ETF) else stocks).append(t)
    total = sum(weights.values())
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"{path}: weights sum to {total}, not 1")
    return {"signal_date": str(raw["signal_date"]), "order": etfs + stocks, "weights": weights,
            "stocks": stocks, "etfs": etfs, "sha256": file_sha256(path), "raw": raw}


def fetch_closes(tickers: list[str], today: str | None = None) -> dict[str, dict]:
    """This run's daily closes from yfinance (one batched call), {ticker: {"price", "date"}}.
    A ticker without a close in the last PRICE_MAX_AGE_DAYS days is left out."""
    import pandas as pd
    import yfinance as yf

    out: dict[str, dict] = {}
    if not tickers:
        return out
    today_ts = pd.Timestamp(today or datetime.now().strftime("%Y-%m-%d"))
    df = yf.download(sorted(set(tickers)), period="5d", interval="1d", auto_adjust=True,
                     progress=False, group_by="ticker", threads=True)
    if df is None or df.empty:
        return out
    for t in sorted(set(tickers)):
        try:
            sub = df[t] if isinstance(df.columns, pd.MultiIndex) else df
            close = pd.to_numeric(sub["Close"], errors="coerce").dropna()
        except Exception:
            continue
        if close.empty:
            continue
        d = pd.Timestamp(close.index[-1]).tz_localize(None) if close.index[-1].tzinfo else pd.Timestamp(close.index[-1])
        p = float(close.iloc[-1])
        if p > 0 and (today_ts - d.normalize()).days <= PRICE_MAX_AGE_DAYS:
            out[t] = {"price": p, "date": str(d.date())}
    return out


def _px(prices: dict, ticker: str) -> float | None:
    v = prices.get(ticker)
    if isinstance(v, dict):
        v = v.get("price")
    return float(v) if v and float(v) > 0 else None


# ─────────────────────────────────────────────────────────────────────────────
# Pool A (paper_trades.json)
# ─────────────────────────────────────────────────────────────────────────────
def pool_a_value(pa: dict, prices: dict) -> float:
    """Cash + every Pool A position at this run's close (stored price, then entry, if unpriced)."""
    v = float(pa.get("cash", 0.0))
    for k, pos in pa.get("positions", {}).items():
        p = _px(prices, _ticker(k)) or float(pos.get("current_price") or pos.get("entry_price") or 0.0)
        v += int(pos.get("shares", 0)) * p
    return v


def _cost_basis(pos: dict) -> float:
    return float(pos.get("total_cost", int(pos.get("shares", 0)) * float(pos.get("entry_price", 0.0))))


def _a_sell(pa, key, q, price, today, reason, log):
    pos = pa["positions"][key]
    held = int(pos["shares"])
    gross = q * price
    fee = gross * COMMISSION
    basis = _cost_basis(pos) * q / held
    pnl = gross - fee - basis
    pa["cash"] = float(pa["cash"]) + gross - fee
    pa["trade_history"].append({
        "action": "SELL", "symbol": key, "ticker": _ticker(key), "shares": q,
        "entry_price": float(pos.get("entry_price", 0.0)), "exit_price": price,
        "pnl": _r2(pnl), "commission": _r2(fee), "reason": reason,
        "strategy": MAIN_BOOK, "date": today,
    })
    if q == held:
        del pa["positions"][key]
    else:
        pos["total_cost"] = _cost_basis(pos) - basis
        pos["shares"] = held - q
    log.append(("SELL", key, q, price, gross - fee))
    return gross - fee


def _a_buy(pa, ticker, q, price, today, reason, w, log):
    key = _key(ticker)
    gross = q * price
    fee = gross * COMMISSION
    pa["cash"] = float(pa["cash"]) - gross - fee
    pos = pa["positions"].get(key)
    if pos:
        basis = _cost_basis(pos) + gross + fee
        sh = int(pos["shares"]) + q
        pos.update({"shares": sh, "total_cost": basis,
                    "entry_price": (float(pos.get("entry_price", price)) * int(pos["shares"]) + gross) / sh})
        pos["strategy"] = MAIN_BOOK
    else:
        pa["positions"][key] = {
            "shares": q, "entry_price": price, "total_cost": gross + fee, "ticker": ticker,
            "sector": "GOLD_DEBT" if ticker in (GOLD_ETF, GILT_ETF) else "MAIN_BOOK",
            "strategy": MAIN_BOOK, "allocation": round(w * 100, 4), "entry_date": today,
        }
    pa["trade_history"].append({
        "action": "BUY", "symbol": key, "ticker": ticker, "shares": q, "entry_price": price,
        "cost_incl_comm": _r2(gross + fee), "commission": _r2(fee), "pnl": 0,
        "reason": reason, "strategy": MAIN_BOOK, "date": today,
    })
    log.append(("BUY", key, q, price, gross + fee))
    return gross + fee


def pool_a_rebalance(pa: dict, tg: dict, prices: dict, today: str, *, buy_only: bool = False,
                     reason: str = "J1_MAIN_BOOK_REBALANCE") -> dict:
    """Move Pool A to the target weights at `prices`, whole shares (the tested engine p100_d8.run8):
    E = cash + holdings at the close; target units = floor(w * E / price); sells first, then the gold/gilt
    legs, then the stocks in rank order, each buy capped by the cash left. Held stocks whose re-weight is
    below MIN_TRADE keep their units. buy_only=True (sweep inflow): no sells, buys toward the targets."""
    pa.setdefault("positions", {})
    pa.setdefault("trade_history", [])
    cash0 = float(pa.get("cash", 0.0))
    E = pool_a_value(pa, prices)
    w = tg["weights"]
    cur = {_ticker(k): int(p.get("shares", 0)) for k, p in pa["positions"].items()}
    tgt, skipped = {}, []
    for t in tg["order"]:
        p = _px(prices, t)
        if p is None:
            tgt[t] = cur.get(t, 0)          # unpriced: hold what is there (run8: raw <= 0 keeps current)
            skipped.append(t)
            continue
        tgt[t] = int(math.floor(w[t] * E / p))
        c0 = cur.get(t, 0)
        if t not in (GOLD_ETF, GILT_ETF) and c0 > 0 and tgt[t] > 0 and abs(tgt[t] - c0) * p < MIN_TRADE:
            tgt[t] = c0
    log: list = []
    sold = bought = 0.0
    unsellable = []
    if not buy_only:
        for t, c0 in sorted(cur.items()):
            q = c0 - tgt.get(t, 0)
            if q <= 0:
                continue
            p = _px(prices, t)
            if p is None:
                unsellable.append(t)
                continue
            sold += _a_sell(pa, _key(t), q, p, today, reason if t in w else "J1_NOT_IN_MAIN_BOOK", log)
    for t in tg["order"]:
        p = _px(prices, t)
        if p is None:
            continue
        have = int(pa["positions"].get(_key(t), {}).get("shares", 0))
        q = tgt[t] - have
        if q <= 0:
            continue
        q = min(q, int(math.floor(float(pa["cash"]) / (p * (1 + COMMISSION)))))
        if q > 0:
            bought += _a_buy(pa, t, q, p, today, reason, w[t], log)
    if float(pa["cash"]) < -1e-6:
        raise RuntimeError(f"Pool A cash negative after rebalance: {pa['cash']}")
    pa["cash"] = float(pa["cash"])
    assert abs(pa["cash"] - (cash0 + sold - bought)) < 1e-6
    return {"equity_before": _r2(E), "cash_before": _r2(cash0), "sold_net": _r2(sold), "bought_gross": _r2(bought),
            "cash_after": _r2(pa["cash"]), "trades": len(log), "unpriced_targets": skipped,
            "unsellable": unsellable, "n_target_names": len(tg["stocks"]),
            "n_names_held": sum(1 for k in pa["positions"] if _ticker(k) in tg["stocks"])}


def mark_pool_a(pa: dict, prices: dict, now: str) -> float:
    mv = 0.0
    for k, pos in pa.get("positions", {}).items():
        p = _px(prices, _ticker(k)) or float(pos.get("current_price") or pos.get("entry_price") or 0.0)
        pos["current_price"] = _r2(p)
        pos["market_value"] = _r2(p * int(pos.get("shares", 0)))
        mv += p * int(pos.get("shares", 0))
    pa["current_equity"] = _r2(float(pa.get("cash", 0.0)) + mv)
    pa["last_price_sync"] = now
    return pa["current_equity"]


# ─────────────────────────────────────────────────────────────────────────────
# Pool B (dip_buyer_trades.json) - sweep side only; dip positions are never touched
# ─────────────────────────────────────────────────────────────────────────────
def pool_b_free_cash(pb: dict) -> float:
    """Free cash = cash outside the T3 emergency vault (the vault belongs to the unchanged dip rules)."""
    return max(float(pb.get("cash", 0.0)) - max(float(pb.get("vault_balance", 0.0) or 0.0), 0.0), 0.0)


def sweep_etf_value(pb: dict, prices: dict | None = None) -> float:
    v = 0.0
    for t, e in pb.get("sweep_etfs", {}).items():
        p = (_px(prices, t) if prices else None) or float(e.get("current_price") or e.get("avg_entry") or 0.0)
        v += int(e.get("shares", 0)) * p
    return v


def pool_b_bull_sweep(pb: dict, pa: dict, prices: dict, today: str) -> dict | None:
    """Confirmed BULL: free cash >= SWEEP_MIN -> 70% to Pool A (explicit transfer), 30% into GOLDBEES 70 /
    gilt 30, whole units at this run's close plus COMMISSION, held in pb['sweep_etfs']. Returns the record."""
    free = pool_b_free_cash(pb)
    if free < SWEEP_MIN:
        return None
    for t, _ in SWEEP_ETF_SPLIT:
        if _px(prices, t) is None:
            raise RuntimeError(f"J1 sweep: no close for {t}; nothing moved")
    pb.setdefault("trade_history", [])
    pb.setdefault("sweep_etfs", {})
    cash0 = float(pb["cash"])
    to_a = _r2(TO_POOL_A * free)
    etf_budget = free - to_a
    # 1. the transfer out (not a trade, not a loss)
    pb["cash"] = cash0 - to_a
    pb["trade_history"].append({
        "action": "TRANSFER_OUT", "amount": to_a, "destination": "to Pool A", "reason": "J1_BULL_SWEEP_70PCT",
        "strategy": TRANSFER_TAG, "free_cash_before": _r2(free), "date": today,
    })
    pb["transferred_out_to_pool_a_total"] = _r2(float(pb.get("transferred_out_to_pool_a_total", 0.0)) + to_a)
    if pb.get("peak_equity") is not None:
        # peak_equity policy (J1): reduced by every transfer out, so a transfer is never read as a drawdown
        pb["peak_equity"] = _r2(max(float(pb["peak_equity"]) - to_a, 0.0))
    pb["peak_equity_policy"] = "J1: peak_equity is reduced by each TRANSFER_OUT to Pool A (transferred_out_to_pool_a_total)"
    # 2. the 30% into the sweep ETFs
    spent = 0.0
    etf_rec = {}
    for t, share in SWEEP_ETF_SPLIT:
        p = _px(prices, t)
        q = int(math.floor(share * etf_budget / (p * (1 + COMMISSION))))
        if q <= 0:
            etf_rec[t] = 0
            continue
        gross = q * p
        fee = gross * COMMISSION
        pb["cash"] = float(pb["cash"]) - gross - fee
        spent += gross + fee
        e = pb["sweep_etfs"].get(t)
        if e:
            sh = int(e["shares"]) + q
            e.update({"shares": sh, "total_cost": float(e["total_cost"]) + gross + fee,
                      "avg_entry": (float(e["avg_entry"]) * int(e["shares"]) + gross) / sh})
        else:
            pb["sweep_etfs"][t] = {"ticker": t, "name": _key(t), "shares": q, "avg_entry": p,
                                   "total_cost": gross + fee, "entry_date": today, "strategy": SWEEP_TAG}
        pb["sweep_etfs"][t]["current_price"] = _r2(p)
        pb["sweep_etfs"][t]["market_value"] = _r2(int(pb["sweep_etfs"][t]["shares"]) * p)
        pb["trade_history"].append({
            "action": "BUY", "symbol": _key(t), "ticker": t, "shares": q, "entry_price": p,
            "cost_incl_comm": _r2(gross + fee), "commission": _r2(fee), "reason": "J1_BULL_SWEEP_30PCT_ETF",
            "strategy": SWEEP_TAG, "sweep": True, "date": today,
        })
        etf_rec[t] = q
    if float(pb["cash"]) < -1e-6:
        raise RuntimeError(f"Pool B cash negative after sweep: {pb['cash']}")
    # 3. the transfer in on Pool A's side
    pa.setdefault("trade_history", [])
    pa["cash"] = float(pa.get("cash", 0.0)) + to_a
    pa["trade_history"].append({
        "action": "TRANSFER_IN", "amount": to_a, "source": "from Pool B", "reason": "J1_BULL_SWEEP_70PCT",
        "strategy": TRANSFER_TAG, "date": today,
    })
    pa["transferred_in_from_pool_b_total"] = _r2(float(pa.get("transferred_in_from_pool_b_total", 0.0)) + to_a)
    assert abs(float(pb["cash"]) - (cash0 - to_a - spent)) < 1e-6
    return {"free_cash": _r2(free), "to_pool_a": to_a, "etf_budget": _r2(etf_budget), "etf_spent": _r2(spent),
            "etf_units": etf_rec, "pool_b_cash_after": _r2(pb["cash"])}


def pool_b_bear_unwind(pb: dict, prices: dict, today: str) -> dict | None:
    """Confirmed BEAR: sell every sweep ETF at this run's close (COMMISSION); the cash stays in Pool B."""
    etfs = pb.get("sweep_etfs") or {}
    if not etfs:
        return None
    pb.setdefault("trade_history", [])
    cash0 = float(pb["cash"])
    got, rec, kept = 0.0, {}, {}
    for t, e in sorted(etfs.items()):
        p = _px(prices, t)
        q = int(e.get("shares", 0))
        if p is None:
            kept[t] = e                        # retried on the next BEAR run
            continue
        gross = q * p
        fee = gross * COMMISSION
        pnl = gross - fee - float(e["total_cost"])
        pb["cash"] = float(pb["cash"]) + gross - fee
        got += gross - fee
        pb["trade_history"].append({
            "action": "SELL", "symbol": _key(t), "ticker": t, "shares": q, "exit_price": p,
            "avg_entry": _r2(e["avg_entry"]), "pnl": _r2(pnl),
            "pnl_pct": _r2(pnl / float(e["total_cost"]) * 100) if float(e["total_cost"]) else 0.0,
            "commission": _r2(fee), "reason": "J1_BEAR_UNWIND", "strategy": SWEEP_TAG, "sweep": True, "date": today,
        })
        rec[t] = {"units": q, "price": p, "proceeds": _r2(gross - fee), "pnl": _r2(pnl)}
    pb["sweep_etfs"] = kept
    assert abs(float(pb["cash"]) - (cash0 + got)) < 1e-6
    return {"sold": rec, "proceeds": _r2(got), "unpriced_kept": sorted(kept), "pool_b_cash_after": _r2(pb["cash"])}


def mark_pool_b(pb: dict, prices: dict, now: str) -> float:
    """Re-mark the sweep ETFs and set current_equity = cash + dip positions (as the scanner marked them
    this run) + sweep ETFs."""
    for t, e in pb.get("sweep_etfs", {}).items():
        p = _px(prices, t) or float(e.get("current_price") or e.get("avg_entry") or 0.0)
        e["current_price"] = _r2(p)
        e["market_value"] = _r2(p * int(e.get("shares", 0)))
    pos_mv = 0.0
    for t, pos in pb.get("positions", {}).items():
        sh = int(pos.get("total_shares", 0) or 0)
        if sh > 0:
            pos_mv += float(pos.get("market_value") or sh * float(pos.get("current_price") or pos.get("avg_entry") or 0.0))
    pb["current_equity"] = _r2(float(pb.get("cash", 0.0)) + pos_mv + sweep_etf_value(pb))
    return pb["current_equity"]


# ─────────────────────────────────────────────────────────────────────────────
# Orchestrator (CI stage)
# ─────────────────────────────────────────────────────────────────────────────
def main_book_active(base_dir: str = SCRIPT_DIR) -> bool:
    """While the targets file exists, this executor is the only code allowed to trade Pool A."""
    return os.path.exists(os.path.join(base_dir, TARGETS_FILE))


def _save(path: str, data: dict) -> None:
    safe_write_json(path, data)
    try:
        shutil.copy2(path, path + ".bak")
    except Exception:
        pass


def run(base_dir: str = SCRIPT_DIR, *, regime: dict | None = None, fetch: Callable = fetch_closes,
        today: str | None = None, dry_run: bool = False) -> dict:
    today = today or datetime.now().strftime("%Y-%m-%d")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tpath = os.path.join(base_dir, TARGETS_FILE)
    if not os.path.exists(tpath):
        return {"status": "SKIPPED", "reason": f"{TARGETS_FILE} not present: J1 inactive, nothing moved"}
    tg = load_targets(tpath)
    if os.environ.get("PYTEST_CURRENT_TEST") and (fetch is fetch_closes or regime is None):
        # a test must never fetch live prices / regime or move the real paper books
        raise RuntimeError("J1: live prices or regime requested under pytest; inject fetch= and regime=")
    if regime is None:
        from regime_manager import get_regime
        regime = get_regime()
    reg = str(regime.get("regime", "")).upper()
    if reg not in ("BULL", "BEAR") or not float(regime.get("nifty", 0) or 0) > 0:
        raise RuntimeError(f"J1: confirmed regime unreadable ({regime.get('regime')!r}); nothing moved")

    pa_path, pb_path = os.path.join(base_dir, POOL_A_FILE), os.path.join(base_dir, POOL_B_FILE)
    pa = safe_load_json(pa_path, None, create_if_missing=False)
    pb = safe_load_json(pb_path, None, create_if_missing=False)
    if not isinstance(pa, dict) or not isinstance(pb, dict):
        raise RuntimeError("J1: Pool A or Pool B state file missing/unreadable; nothing moved")

    tickers = set(tg["order"]) | {_ticker(k) for k in pa.get("positions", {})} | set(pb.get("sweep_etfs", {}))
    tickers |= {t for t, _ in SWEEP_ETF_SPLIT}
    prices = fetch(sorted(tickers), today)

    out = {"status": "PASS", "regime": reg, "date": today, "targets_signal_date": tg["signal_date"],
           "targets_sha256": tg["sha256"], "trade_allowed": True, "executor": "jambvant_j1 (Pool A main book)",
           "priced": len(prices), "requested": len(tickers),
           "pool_a_before": _r2(pool_a_value(pa, prices)),
           "pool_b_cash_before": _r2(pb.get("cash", 0.0)), "sweep": None, "unwind": None, "pool_a": None}
    if reg == "BEAR":
        out["unwind"] = pool_b_bear_unwind(pb, prices, today)
    else:
        out["sweep"] = pool_b_bull_sweep(pb, pa, prices, today)

    mb = pa.setdefault("main_book", {})
    if mb.get("applied_signal_date") != tg["signal_date"]:
        out["pool_a"] = {"mode": "REBALANCE_NEW_TARGETS", **pool_a_rebalance(pa, tg, prices, today)}
        mb.update({"book": tg["raw"].get("book", "dial_s31_gg30"), "applied_signal_date": tg["signal_date"],
                   "applied_on": today, "targets_sha256": tg["sha256"], "gilt_etf": GILT_ETF,
                   "n_names": len(tg["stocks"]), "rule": "JAMBVANT J1 (Jenil 2026-11-07); quant_panel pool_a_targets.py"})
    elif out["sweep"]:
        out["pool_a"] = {"mode": "INVEST_SWEEP_INFLOW",
                         **pool_a_rebalance(pa, tg, prices, today, buy_only=True, reason="J1_SWEEP_INFLOW")}
    mark_pool_a(pa, prices, now)
    mark_pool_b(pb, prices, now)
    out["pool_a_after"] = pa["current_equity"]
    out["pool_b_equity_after"] = pb["current_equity"]
    if not dry_run:
        _save(pb_path, pb)
        _save(pa_path, pa)
    return out


if __name__ == "__main__":
    print(json.dumps(run(dry_run=os.getenv("J1_DRY_RUN", "").lower() in {"1", "true", "yes"}), indent=2, default=str))
