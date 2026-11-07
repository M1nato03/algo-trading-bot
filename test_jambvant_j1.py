"""Tests for JAMBVANT J1 (jambvant_j1.py): Pool B BULL sweep split, BEAR unwind, Pool A main-book
rebalance (whole shares, cash conserved to the rupee), explicit transfer records, append-only history,
honest peak_equity, and the state validator accepting the result. No network: prices are injected."""
from __future__ import annotations

import copy
import json
import math
import os

import pytest

import jambvant_j1 as J
from state_validator import StateValidator

ROOT = os.path.dirname(os.path.abspath(__file__))
TODAY = "2026-11-09"


def _targets_file(tmp_path, stocks, gold=0.1875, gilt=0.1125, signal="2026-11-06"):
    w = (1 - gold - gilt) / len(stocks)
    rows = [{"rank": i + 1, "nse_symbol": s, "symbol": f"{s}.NS", "weight": w, "ref_close": 100.0} for i, s in enumerate(stocks)]
    rows += [{"rank": None, "symbol": "GOLDBEES.NS", "weight": gold, "leg": "gold/gilt", "ref_close": 116.2},
             {"rank": None, "symbol": "LTGILTBEES.NS", "weight": gilt, "leg": "gold/gilt", "ref_close": 29.72}]
    body = {"book": "dial_s31_gg30", "signal_date": signal, "gilt_symbol": "LTGILTBEES", "targets": rows}
    p = tmp_path / J.TARGETS_FILE
    p.write_text(json.dumps(body), encoding="utf-8")
    return str(p)


def _pool_b():
    return {
        "current_equity": 534979.66, "cash": 111140.88695678713, "vault_balance": 3761.6585281677258,
        "peak_equity": 559918.69, "last_scan": TODAY, "scan_count": 212,
        "positions": {"AMBUJACEM.NS": {"name": "AMBUJACEM", "ticker": "AMBUJACEM.NS", "total_shares": 190,
                                       "avg_entry": 419.15, "total_cost": 79637.85, "current_price": 390.6,
                                       "market_value": 74214.0, "t1": True, "t2": True, "t3": True}},
        "trade_history": [{"action": "SELL", "symbol": "BPCL", "ticker": "BPCL.NS", "shares": 187, "exit_price": 319.9,
                           "avg_entry": 294.45, "pnl": 4699.33, "reason": "SMA200_MEAN_REVERSION", "date": "2026-11-06",
                           "strategy": "POOL_B_DIP"}],
    }


def _pool_a():
    return {
        "cash": 543.0717926025391, "last_rebalance": "2026-05-30",
        "positions": {"GOLDBEES": {"shares": 2795, "entry_price": 125.22, "sector": "GOLD_DEBT", "strategy": "BEAR_ETF"},
                      "EBBETF0430": {"shares": 95, "entry_price": 1574.36, "sector": "GOLD_DEBT", "strategy": "BEAR_ETF"}},
        "trade_history": [{"action": "BUY", "symbol": "GOLDBEES", "shares": 2795, "entry_price": 125.22, "pnl": 0,
                           "strategy": "BEAR_ETF", "date": "2026-04-23"}],
    }


PRICES = {"GOLDBEES.NS": 116.2, "LTGILTBEES.NS": 29.72, "EBBETF0430.NS": 1608.63,
          "AAA.NS": 614.25, "BBB.NS": 95.5, "CCC.NS": 2310.0, "DDD.NS": 47.3, "EEE.NS": 50700.0}


def _value(pa, prices):
    return J.pool_a_value(pa, prices)


# ─── sweep ───────────────────────────────────────────────────────────────────
def test_bull_sweep_split_transfer_and_peak():
    pb, pa = _pool_b(), _pool_a()
    hist_b, hist_a = copy.deepcopy(pb["trade_history"]), copy.deepcopy(pa["trade_history"])
    free = pb["cash"] - pb["vault_balance"]
    rec = J.pool_b_bull_sweep(pb, pa, PRICES, TODAY)

    to_a = round(0.70 * free, 2)
    assert rec["free_cash"] == round(free, 2)
    assert rec["to_pool_a"] == to_a
    etf_budget = free - to_a
    g = math.floor(0.70 * etf_budget / (116.2 * 1.001))
    l = math.floor(0.30 * etf_budget / (29.72 * 1.001))
    assert rec["etf_units"] == {"GOLDBEES.NS": g, "LTGILTBEES.NS": l}
    spent = (g * 116.2 + l * 29.72) * 1.001
    assert pb["cash"] == pytest.approx(111140.88695678713 - to_a - spent, abs=1e-6)
    assert pb["cash"] >= pb["vault_balance"]                    # the T3 vault is not swept
    assert pa["cash"] == pytest.approx(543.0717926025391 + to_a, abs=1e-9)
    # explicit transfer entries (not trades, not losses), history append-only
    assert pb["trade_history"][:len(hist_b)] == hist_b
    assert pa["trade_history"][:len(hist_a)] == hist_a
    tr = [t for t in pb["trade_history"] if t["action"] == "TRANSFER_OUT"]
    assert len(tr) == 1 and tr[0]["amount"] == to_a and tr[0]["destination"] == "to Pool A" and tr[0]["date"] == TODAY
    assert "pnl" not in tr[0] and "exit_price" not in tr[0]
    assert [t for t in pa["trade_history"] if t["action"] == "TRANSFER_IN"][0]["amount"] == to_a
    buys = [t for t in pb["trade_history"] if t["action"] == "BUY"]
    assert {t["ticker"] for t in buys} == {"GOLDBEES.NS", "LTGILTBEES.NS"} and all(t["sweep"] for t in buys)
    assert pb["transferred_out_to_pool_a_total"] == to_a
    assert pb["peak_equity"] == round(559918.69 - to_a, 2)       # a transfer is never a drawdown
    # dip positions untouched
    assert pb["positions"] == _pool_b()["positions"]


def test_sweep_floor_and_vault():
    pb, pa = _pool_b(), _pool_a()
    pb["cash"] = pb["vault_balance"] + 999.0
    before_b, before_a = copy.deepcopy(pb), copy.deepcopy(pa)
    assert J.pool_b_bull_sweep(pb, pa, PRICES, TODAY) is None
    assert pb == before_b and pa == before_a


def test_pool_b_equity_after_sweep_is_cash_positions_etfs_and_validates():
    pb, pa = _pool_b(), _pool_a()
    eq0 = pb["cash"] + 74214.0
    rec = J.pool_b_bull_sweep(pb, pa, PRICES, TODAY)
    eq = J.mark_pool_b(pb, PRICES, "now")
    # equity falls by exactly the transfer plus the ETF commission
    fee = sum(t["commission"] for t in pb["trade_history"] if t.get("sweep"))
    assert eq == pytest.approx(eq0 - rec["to_pool_a"] - fee, abs=0.02)
    v = StateValidator(ROOT).validate_capital_accounting(pb, "Pool B")
    assert v["is_valid"] and v["variance"] < 1.0


# ─── BEAR unwind ─────────────────────────────────────────────────────────────
def test_bear_unwind_sells_sweep_etfs_only():
    pb, pa = _pool_b(), _pool_a()
    J.pool_b_bull_sweep(pb, pa, PRICES, "2026-11-09")
    pa_before = copy.deepcopy(pa)
    hist = copy.deepcopy(pb["trade_history"])
    etfs = copy.deepcopy(pb["sweep_etfs"])
    cash0 = pb["cash"]
    later = {"GOLDBEES.NS": 120.0, "LTGILTBEES.NS": 30.1}
    rec = J.pool_b_bear_unwind(pb, later, "2027-02-01")
    exp = sum(e["shares"] * later[t] * (1 - 0.001) for t, e in etfs.items())
    assert rec["proceeds"] == round(exp, 2)
    assert pb["cash"] == pytest.approx(cash0 + exp, abs=1e-6)
    assert pb["sweep_etfs"] == {}
    assert pb["trade_history"][:len(hist)] == hist
    sells = pb["trade_history"][len(hist):]
    assert {s["ticker"] for s in sells} == set(etfs) and all(s["sweep"] and s["reason"] == "J1_BEAR_UNWIND" for s in sells)
    g = etfs["GOLDBEES.NS"]
    assert sells[0]["pnl"] == round(g["shares"] * 120.0 * 0.999 - g["total_cost"], 2)
    assert pa == pa_before                                      # Pool A keeps its money
    assert pb["positions"] == _pool_b()["positions"]
    assert J.pool_b_bear_unwind(pb, later, "2027-02-02") is None


# ─── Pool A rebalance ────────────────────────────────────────────────────────
def test_pool_a_rebalance_whole_shares_and_cash_conserved(tmp_path):
    tg = J.load_targets(_targets_file(tmp_path, ["AAA", "BBB", "CCC", "DDD", "EEE"]))
    pa = _pool_a()
    pa["cash"] += 75165.46
    v0 = _value(pa, PRICES)
    cash0 = pa["cash"]
    n0 = len(pa["trade_history"])
    rec = J.pool_a_rebalance(pa, tg, PRICES, TODAY)
    new = pa["trade_history"][n0:]
    sells = sum(t["shares"] * t["exit_price"] - t["commission"] for t in new if t["action"] == "SELL")
    buys = sum(t["shares"] * t["entry_price"] + t["commission"] for t in new if t["action"] == "BUY")
    fees = sum(t["commission"] for t in new)
    assert pa["cash"] == pytest.approx(cash0 + sells - buys, abs=0.01)          # to the rupee (rounded fees)
    assert _value(pa, PRICES) == pytest.approx(v0 - fees, abs=0.05)
    assert pa["cash"] >= 0
    assert all(isinstance(p["shares"], int) and p["shares"] > 0 for p in pa["positions"].values())
    assert "EBBETF0430" not in pa["positions"]                                  # old debt ETF sold
    # targets = floor(w * E / price), each buy capped by cash (here cash is enough)
    E = rec["equity_before"]
    for t, w in tg["weights"].items():
        want = math.floor(w * v0 / PRICES[t])
        assert pa["positions"].get(t[:-3], {}).get("shares", 0) == want, t
    assert pa["trade_history"][:n0] == _pool_a()["trade_history"]
    assert E == round(v0, 2)


def test_pool_a_min_trade_keeps_small_reweights(tmp_path):
    tg = J.load_targets(_targets_file(tmp_path, ["AAA", "BBB"]))
    pa = {"cash": 0.0, "positions": {}, "trade_history": []}
    pa["cash"] = 200000.0
    J.pool_a_rebalance(pa, tg, PRICES, TODAY)
    held = {k: v["shares"] for k, v in pa["positions"].items()}
    moved = dict(PRICES)
    moved["AAA.NS"] = 614.25 * 1.02                                             # small drift: re-weight < Rs 5k
    n = len(pa["trade_history"])
    J.pool_a_rebalance(pa, tg, moved, "2027-01-02")
    stock_trades = [t for t in pa["trade_history"][n:] if t["ticker"] in ("AAA.NS", "BBB.NS")]
    assert all(abs(t["shares"] * t.get("entry_price", t.get("exit_price"))) >= 5000 for t in stock_trades)
    assert pa["positions"]["BBB"]["shares"] == held["BBB"]


def test_inflow_buy_only_never_sells(tmp_path):
    tg = J.load_targets(_targets_file(tmp_path, ["AAA", "BBB", "DDD"]))
    pa = {"cash": 300000.0, "positions": {}, "trade_history": []}
    J.pool_a_rebalance(pa, tg, PRICES, TODAY)
    pa["cash"] += 20000.0
    n = len(pa["trade_history"])
    J.pool_a_rebalance(pa, tg, PRICES, TODAY, buy_only=True, reason="J1_SWEEP_INFLOW")
    assert all(t["action"] == "BUY" for t in pa["trade_history"][n:])
    assert pa["cash"] >= 0


def test_load_targets_maps_gilt_and_checks_sum(tmp_path):
    tg = J.load_targets(_targets_file(tmp_path, ["AAA", "BBB"]))
    assert tg["order"][:2] == ["GOLDBEES.NS", J.GILT_ETF]
    assert sum(tg["weights"].values()) == pytest.approx(1.0)
    bad = json.loads((tmp_path / J.TARGETS_FILE).read_text(encoding="utf-8"))
    bad["targets"][0]["weight"] = 0.5
    (tmp_path / J.TARGETS_FILE).write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError):
        J.load_targets(str(tmp_path / J.TARGETS_FILE))


# ─── orchestrator ────────────────────────────────────────────────────────────
def _fake_fetch(prices):
    return lambda tickers, today=None: {t: {"price": prices[t], "date": today} for t in tickers if prices.get(t)}


def test_run_end_to_end_bull_then_hold_then_bear(tmp_path):
    _targets_file(tmp_path, ["AAA", "BBB", "CCC", "DDD"])
    (tmp_path / J.POOL_A_FILE).write_text(json.dumps(_pool_a()), encoding="utf-8")
    (tmp_path / J.POOL_B_FILE).write_text(json.dumps(_pool_b()), encoding="utf-8")
    bull = {"regime": "BULL", "nifty": 25030.35}
    total0 = _value(_pool_a(), PRICES) + _pool_b()["cash"] + 74214.0

    out = J.run(str(tmp_path), regime=bull, fetch=_fake_fetch(PRICES), today=TODAY)
    assert out["sweep"]["to_pool_a"] > 0 and out["pool_a"]["mode"] == "REBALANCE_NEW_TARGETS"
    pa = json.loads((tmp_path / J.POOL_A_FILE).read_text(encoding="utf-8"))
    pb = json.loads((tmp_path / J.POOL_B_FILE).read_text(encoding="utf-8"))
    assert pa["main_book"]["applied_signal_date"] == "2026-11-06"
    fees = sum(t.get("commission", 0) for t in pa["trade_history"] + pb["trade_history"])
    # the account (both pools) only loses the commissions: the transfer moves money, it does not destroy it
    assert pa["current_equity"] + pb["current_equity"] == pytest.approx(total0 - fees, abs=0.1)
    for st, name in ((pa, "Pool A"), (pb, "Pool B")):
        assert StateValidator(str(tmp_path)).validate_capital_accounting(st, name)["is_valid"]

    # same targets, no free cash: Pool A holds, nothing traded
    n_a, n_b = len(pa["trade_history"]), len(pb["trade_history"])
    out2 = J.run(str(tmp_path), regime=bull, fetch=_fake_fetch(PRICES), today="2026-11-10")
    assert out2["sweep"] is None and out2["pool_a"] is None
    pa2 = json.loads((tmp_path / J.POOL_A_FILE).read_text(encoding="utf-8"))
    pb2 = json.loads((tmp_path / J.POOL_B_FILE).read_text(encoding="utf-8"))
    assert len(pa2["trade_history"]) == n_a and len(pb2["trade_history"]) == n_b

    # confirmed BEAR: sweep ETFs sold, Pool A untouched
    out3 = J.run(str(tmp_path), regime={"regime": "BEAR", "nifty": 22000.0}, fetch=_fake_fetch(PRICES), today="2027-02-01")
    pa3 = json.loads((tmp_path / J.POOL_A_FILE).read_text(encoding="utf-8"))
    pb3 = json.loads((tmp_path / J.POOL_B_FILE).read_text(encoding="utf-8"))
    assert out3["unwind"]["proceeds"] > 0 and pb3["sweep_etfs"] == {}
    assert pa3["positions"] == pa2["positions"] and pa3["cash"] == pa2["cash"]
    assert pb3["trade_history"][:n_b] == pb2["trade_history"]


def test_run_refuses_unreadable_regime(tmp_path):
    _targets_file(tmp_path, ["AAA"])
    (tmp_path / J.POOL_A_FILE).write_text(json.dumps(_pool_a()), encoding="utf-8")
    (tmp_path / J.POOL_B_FILE).write_text(json.dumps(_pool_b()), encoding="utf-8")
    with pytest.raises(RuntimeError):
        J.run(str(tmp_path), regime={"regime": "BULL", "nifty": 0}, fetch=_fake_fetch(PRICES), today=TODAY)


def test_committed_targets_file_is_valid_and_first_rebalance_is_feasible():
    """The committed file (signal 2026-11-06) at its own reference closes, from the origin/main Pool A + the first sweep."""
    path = os.path.join(ROOT, J.TARGETS_FILE)
    tg = J.load_targets(path)
    assert tg["signal_date"] == "2026-11-06" and len(tg["stocks"]) == tg["raw"]["n_names"]
    ref = {J._ticker(r["symbol"]) if r["symbol"] != "LTGILTBEES.NS" else J.GILT_ETF: r["ref_close"] for r in tg["raw"]["targets"]}
    ref["EBBETF0430.NS"] = 1608.63
    pb, pa = _pool_b(), _pool_a()
    J.pool_b_bull_sweep(pb, pa, ref, TODAY)
    cash0, v0 = pa["cash"], _value(pa, ref)
    rec = J.pool_a_rebalance(pa, tg, ref, TODAY)
    assert pa["cash"] >= 0 and rec["unpriced_targets"] == []
    assert pa["cash"] == pytest.approx(cash0 + rec["sold_net"] - rec["bought_gross"], abs=0.02)
    assert _value(pa, ref) <= v0


def test_legacy_pool_a_paths_do_not_trade_while_main_book_active(monkeypatch):
    import paper_trader
    monkeypatch.setattr(J, "main_book_active", lambda *a, **k: True)
    called = []
    monkeypatch.setattr(paper_trader, "validate_state_before_trading", lambda *a, **k: called.append(1) or True)
    assert paper_trader.run_rebalance() is False
    assert called == []
