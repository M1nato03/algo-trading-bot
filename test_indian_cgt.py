"""Checks for indian_cgt.py (cases from quant_panel p100_d7 / p100_d7x rule-10)."""
import datetime as dt

from indian_cgt import CESS, fy_of, realized_fifo, tax_by_fy


def D(s):
    return dt.date.fromisoformat(s)


def test_fy_boundaries():
    assert fy_of(D("2020-03-31")) == 2020
    assert fy_of(D("2020-04-01")) == 2021


def test_fifo_lots_and_holding_period():
    ev = [(D("2020-01-01"), "X", "buy", 10, 1000.0),
          (D("2020-06-01"), "X", "sell", 4, 480.0),
          (D("2021-03-01"), "X", "sell", 6, 900.0)]
    r = realized_fifo(ev)
    assert abs(r[0][1] - 80.0) < 1e-9 and r[0][2] is False
    assert abs(r[1][1] - 300.0) < 1e-9 and r[1][2] is True


def test_setoff_carry_exemption_and_cess():
    # FY2020: ST 300k @15% = 45,000 (x cess); LT loss 50k carried.
    # FY2021: ST loss 100k offsets LT 250k -> 150k; LT carry 50k -> 100k; 1L exemption -> 0.
    syn = [(D("2019-06-01"), 300_000.0, False), (D("2019-08-01"), -50_000.0, True),
           (D("2020-05-01"), -100_000.0, False), (D("2020-09-01"), 250_000.0, True)]
    t = tax_by_fy(syn)
    assert abs(t[2020] - 45_000.0 * CESS) < 1e-6
    assert abs(t[2021]) < 1e-6


def test_rate_history():
    # STCG 15% before 2024-07-23, 20% from then; LTCG 12.5% above 1.25L in FY2025.
    assert abs(tax_by_fy([(D("2024-07-22"), 100.0, False)])[2025] - 15.0 * CESS) < 1e-9
    assert abs(tax_by_fy([(D("2024-07-23"), 100.0, False)])[2025] - 20.0 * CESS) < 1e-9
    assert abs(tax_by_fy([(D("2024-08-01"), 225_000.0, True)])[2025] - 12_500.0 * CESS) < 1e-6
    # LTCG exempt for sales before 2018-04-01
    assert tax_by_fy([(D("2018-03-30"), 500_000.0, True)])[2018] == 0.0


def test_carry_expires_after_8_years():
    rows = [(D("2010-06-01"), -1_000_000.0, False), (D("2019-06-01"), 100.0, False)]
    t = tax_by_fy(rows)
    assert abs(t[2020] - 15.0 * CESS) < 1e-9          # FY2011 loss is 9 FYs old, expired
    rows = [(D("2011-06-01"), -1_000_000.0, False), (D("2019-06-01"), 100.0, False)]
    assert tax_by_fy(rows)[2020] == 0.0                # FY2012 loss, 8 FYs old, still usable
