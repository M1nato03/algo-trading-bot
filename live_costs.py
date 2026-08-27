"""One place the live pools get their execution cost from.

Before this, three live paths charged three different rates and none of them
read `reports/turnover_cost/broker_fee_config_assumptions.csv` — the file that
exists specifically to state what a trade costs, sourced from Zerodha's
published charges and verified:

    pool_b_scanner.py        COMMISSION = 0.001   ->  10 bps per side
    paper_trader.py          (nothing)            ->   0 bps
    pool_a_daily_scanner_api friction = 0.004     ->  40 bps, on ENTRY notional

Pool A therefore reported an equity curve that had never paid to trade, while
Pool B's paid 10bps and the daily sheet's paid 40 — so the two pools' numbers
were not comparable with each other or with any backtest. This is the same
defect the arena had (costs charged at 2x in one path and half in another),
reproduced in production.

The config's own components for NSE equity delivery: STT 10bps both sides,
exchange transaction 0.307bps, SEBI 0.1bps, GST 18% on those, stamp duty 1.5bps
buy-side, DP Rs15.34 per scrip per sell day, plus the project's slippage (10bps)
and ADV impact (0.84bps) research assumptions. Fees alone are ~11.9bps buy /
~10.3bps sell; with slippage and impact the round trip is ~44bps.

`per_side_bps()` returns the full modelled per-side cost so a paper fill is
charged what a real one would be. It reads the config once and falls back to the
literal below only if the file is unreadable — a missing config must not silently
mean free trading, which is exactly how this started.
"""
from __future__ import annotations

import csv
import os
from functools import lru_cache

CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "reports", "turnover_cost", "broker_fee_config_assumptions.csv")

# Used only if the config cannot be read. Deliberately the full modelled cost,
# not zero and not a token amount.
FALLBACK_PER_SIDE_BPS = 22.0


@lru_cache(maxsize=1)
def _components() -> dict[str, float]:
    out: dict[str, float] = {}
    try:
        with open(CONFIG, encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                try:
                    out[str(row["fee_component"]).strip()] = float(row["value"])
                except (KeyError, TypeError, ValueError):
                    continue
    except Exception:
        return {}
    return out


@lru_cache(maxsize=2)
def per_side_bps(side: str = "buy") -> float:
    """Full modelled execution cost in basis points for one side of a trade."""
    c = _components()
    if not c:
        return FALLBACK_PER_SIDE_BPS
    stt = c.get("STT", 10.0)
    txn = c.get("transaction_charges_NSE", 0.307)
    sebi = c.get("SEBI_charges", 10.0) / 100.0          # Rs/crore -> bps
    gst = (txn + sebi) * c.get("GST", 18.0) / 100.0
    stamp = c.get("stamp_duty", 1.5) if str(side).lower() == "buy" else 0.0
    slippage = c.get("slippage", 10.0)
    impact = c.get("impact_cost", 0.84)
    return round(stt + txn + sebi + gst + stamp + slippage + impact, 4)


def cost_of(notional: float, side: str = "buy") -> float:
    """Rupee cost of transacting `notional` on one side."""
    try:
        return abs(float(notional)) * per_side_bps(side) / 10_000.0
    except (TypeError, ValueError):
        return 0.0


def round_trip_bps() -> float:
    return per_side_bps("buy") + per_side_bps("sell")


if __name__ == "__main__":
    print(f"buy  {per_side_bps('buy'):.2f} bps")
    print(f"sell {per_side_bps('sell'):.2f} bps")
    print(f"round trip {round_trip_bps():.2f} bps")
    print(f"cost of a Rs50,000 buy: Rs{cost_of(50_000, 'buy'):,.2f}")
