"""Correlation between certified arena strategies — what the book is missing.

The arena ranks strategies one at a time, so nothing measured whether a new
entrant would ADD anything to the book or just buy more of what it already
owns. Two of the three certified strategies turn out to be largely long beta
(0.75 and 0.72 against the equal-weight benchmark); MACD is the only genuine
diversifier already present (0.02 / 0.07 / 0.16).

That reframes intake: another trend/breakout entrant is more beta, not more
edge. The measured gap is the 8 months in 58 where all three lose together.
"""
from __future__ import annotations

import glob
import os
import sys

import pandas as pd

QP = r"E:/Python/quant_panel"
sys.path.insert(0, QP)
from qs_validate import cash_constrained_curve  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "reports", "strategy_arena", "arena_correlation_matrix.csv")
LO, HI = pd.Timestamp("2021-02-01"), pd.Timestamp("2025-12-31")


def build() -> tuple[pd.DataFrame, pd.DataFrame]:
    px = pd.read_parquet(os.path.join(QP, "px.parquet"),
                         columns=["date", "symbol", "close", "in_univ", "verified"])
    px["date"] = pd.to_datetime(px["date"])
    univ = set(px.loc[px["in_univ"] & px["verified"], "symbol"].unique())
    w = px[px["symbol"].isin(univ) & px["date"].between(LO, HI)] \
        .pivot_table(index="date", columns="symbol", values="close")
    w = w.dropna(axis=1, thresh=int(len(w) * 0.9)).ffill()

    curves = {}
    for f in sorted(glob.glob(os.path.join(QP, "arena_trades", "*.csv"))):
        t = pd.read_csv(f)
        for c in ("entry_date", "exit_date"):
            t[c] = pd.to_datetime(t[c])
        curves[os.path.basename(f)[:-4]] = cash_constrained_curve(
            t.to_dict("records"), 1_000_000.0, 50.0, w).astype(float)
    if not curves:
        raise SystemExit("no arena_trades/*.csv — run run_arena.py first")

    monthly = pd.DataFrame(curves).dropna().resample("ME").last().pct_change().dropna()
    ew = (1 + w.pct_change().fillna(0).mean(axis=1)).cumprod()
    monthly["equal_weight_bench"] = ew.resample("ME").last().pct_change().reindex(monthly.index)
    return monthly.corr(), monthly


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    corr, monthly = build()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    corr.round(3).to_csv(OUT)
    print(f"monthly returns, {len(monthly)} months\n")
    print(corr.round(2).to_string())

    strat = monthly.drop(columns=["equal_weight_bench"])
    pos = strat > 0
    print("\nmonths where each is the ONLY certified strategy positive:")
    for c in pos.columns:
        only = int((pos[c] & ~pos.drop(columns=[c]).any(axis=1)).sum())
        print(f"  {c:<28} {only:>3}/{len(pos)}  ({only/len(pos)*100:.0f}%)")
    both_down = int((~pos).all(axis=1).sum())
    print(f"\nall negative together: {both_down}/{len(pos)} months "
          f"({both_down/len(pos)*100:.0f}%) — the gap intake should target")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
