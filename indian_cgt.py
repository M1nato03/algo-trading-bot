"""Indian capital-gains tax on listed equity (STT-paid), for backtests.

Ported from the validated D7 / D7x realism pack in E:/Python/quant_panel
(p100_d7.py `tax_by_fy`, p100_d7x.py `law_tax`, commit 7416a25), so this bot
repo stays self-contained. Rules:

* Gains are bucketed by Indian financial year (FY = April..March, named by the
  year it ends: 2020-03-31 is in FY2020).
* Short-term (held <= 365 days): 15% on sales before 2024-07-23, 20% from then.
* Long-term (held > 365 days): exempt for sales before 2018-04-01 (and LT losses
  then not allowable); 10% before 2024-07-23, 12.5% from then, only on the FY's
  net LT gain above the exemption (Rs 1,00,000 up to FY2024, Rs 1,25,000 from
  FY2025).
* Within a FY: ST losses set off ST gains and then LT gains; LT losses set off
  only LT gains.
* Net losses carry forward 8 years (oldest first). ST carry can set off ST or LT
  gains; LT carry only LT gains.
* x 1.04 health-and-education cess.

Simplifications kept from D7 (documented, not hidden): no surcharge, no
31-Jan-2018 grandfathering of pre-2018 LT gains, a FY's rate is the gain-weighted
mix of the rates in force on each sale date, and tax is paid at FY end.
"""
from __future__ import annotations

import datetime as _dt
from collections import deque

RATE_CHANGE = _dt.date(2024, 7, 23)
LTCG_START_FY = 2019          # sales on/after 2018-04-01 (FY2019) pay LTCG
CESS = 1.04
CARRY_YEARS = 8


def _d(x) -> _dt.date:
    return x.date() if hasattr(x, "date") and callable(x.date) else x


def fy_of(d) -> int:
    d = _d(d)
    return d.year + 1 if d.month >= 4 else d.year


def is_long_term(buy_date, sell_date) -> bool:
    return (_d(sell_date) - _d(buy_date)).days > 365


class IndianCGT:
    """Stateful FY-by-FY tax engine with loss carry-forward.

    Call `settle(fy, rows)` once per FY in increasing order, where rows are
    (sale_date, gain_inr, is_long_term). Returns the tax payable (with cess).
    """

    def __init__(self, cess: float = CESS):
        self.cess = cess
        self.carry: list[list] = []          # [origin_fy, amount, "ST"|"LT"]
        self.detail: dict[int, dict] = {}

    def settle(self, fy: int, rows) -> float:
        rows = [(_d(d), float(g), bool(lt)) for d, g, lt in rows]
        exempt_lt = fy < LTCG_START_FY
        st_g = sum(g for _, g, lt in rows if not lt and g > 0)
        st_l = -sum(g for _, g, lt in rows if not lt and g < 0)
        lt_g = 0.0 if exempt_lt else sum(g for _, g, lt in rows if lt and g > 0)
        lt_l = 0.0 if exempt_lt else -sum(g for _, g, lt in rows if lt and g < 0)
        st_w = [(g, 0.20 if d >= RATE_CHANGE else 0.15) for d, g, lt in rows if not lt and g > 0]
        lt_w = [(g, 0.125 if d >= RATE_CHANGE else 0.10) for d, g, lt in rows if lt and g > 0 and not exempt_lt]
        st_rate = sum(g * r for g, r in st_w) / sum(g for g, _ in st_w) if st_w else 0.15
        lt_rate = sum(g * r for g, r in lt_w) / sum(g for g, _ in lt_w) if lt_w else 0.10
        st = st_g - st_l
        lt = lt_g - lt_l
        if st < 0 and lt > 0:                # ST loss sets off LT gain
            use = min(lt, -st)
            lt -= use
            st += use
        new_carry = []
        if st < 0:
            new_carry.append([fy, -st, "ST"])
            st = 0.0
        if lt < 0:
            new_carry.append([fy, -lt, "LT"])
            lt = 0.0
        self.carry = [c for c in self.carry if fy - c[0] <= CARRY_YEARS]
        for c in self.carry:                 # oldest first
            if c[2] == "ST" and st > 0:
                u = min(st, c[1]); st -= u; c[1] -= u
            if c[1] > 0 and lt > 0:
                u = min(lt, c[1]); lt -= u; c[1] -= u
        self.carry = [c for c in self.carry if c[1] > 1e-9] + new_carry
        exemption = 125_000.0 if fy >= 2025 else 100_000.0
        lt_taxable = max(0.0, lt - exemption)
        tax = (st * st_rate + lt_taxable * lt_rate) * self.cess
        self.detail[fy] = {"st_taxable": st, "lt_taxable": lt_taxable, "tax": tax}
        return float(tax)


def tax_by_fy(realized, cess: float = CESS) -> dict[int, float]:
    """realized: iterable of (sale_date, gain_inr, is_long_term) -> {FY: tax}."""
    by: dict[int, list] = {}
    for d, g, lt in realized:
        by.setdefault(fy_of(d), []).append((d, g, lt))
    eng = IndianCGT(cess)
    return {fy: eng.settle(fy, by[fy]) for fy in sorted(by)}


def realized_fifo(events):
    """events: (date, symbol, 'buy'|'sell', qty, amount_inr) in time order ->
    [(sale_date, gain_inr, is_long_term)] using FIFO lots."""
    lots: dict = {}
    out = []
    for d, sym, kind, q, amt in events:
        if kind == "buy":
            lots.setdefault(sym, deque()).append([d, q, amt / q])
            continue
        per, need = amt / q, q
        while need > 0 and lots.get(sym):
            lot = lots[sym][0]
            take = min(need, lot[1])
            out.append((d, float(take * (per - lot[2])), is_long_term(lot[0], d)))
            lot[1] -= take
            need -= take
            if lot[1] == 0:
                lots[sym].popleft()
    return out
