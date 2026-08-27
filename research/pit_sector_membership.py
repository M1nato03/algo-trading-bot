"""
Point-in-time sector membership lookup.

Replaces a static `ticker -> sector` snapshot with a dated interval table, so a
backtest at 2022-06-30 sees the sectors as they were then rather than as they
are today.

TWO PROPERTIES THAT ARE EASY TO GET WRONG
-----------------------------------------
**Intervals are half-open, `[membership_start, membership_end)`.** Adjacent
segments share the boundary date — `roll_back()` in
`low_vol_sector_membership_rebuild.py` emits `valid_to` exclusive of the next
change. Joining on `start <= d <= end` instead duplicates 56% of rows on every
review date (374 -> 583 at 2024-09-30), and the duplicates are invisible
downstream because they look like ordinary extra members.

**Membership is 1:many, and that is correct.** 150 of 292 symbols (51%) sit in
two or more NSE indices at once; ONGC and NTPC are in six (Commodities, Energy,
Infrastructure, Oil & Gas, PSE, MNC). The thematic indices deliberately overlap
the pure sector ones. A stock genuinely contributes to every index it belongs
to, so `attach_sectors` fans rows out rather than picking a winner. Anything
consuming the result and then equal-weighting must de-duplicate first.

`TEMPLATE_PLACEHOLDER` rows are never returned — they mark where evidence is
missing, and treating them as membership is exactly the invention
`build_pit_universe.py` forbids. A symbol-date with no proven membership gets
`UNPROVEN`, deliberately NOT the pre-existing `UNKNOWN` (which means "absent
from the scorecard"); conflating them would hide the coverage hole behind a skip
rule that already exists.
"""
from __future__ import annotations

import os
from functools import lru_cache

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(ROOT, "reports", "sector_rotation_certification",
                     "low_vol_pit_sector_membership.csv")
UNPROVEN = "UNPROVEN"


@lru_cache(maxsize=1)
def load_membership(path: str = TABLE) -> pd.DataFrame:
    """Proven intervals only, normalised. Cached — callers hit this per rebalance."""
    d = pd.read_csv(path)
    d = d[d["validation_status"] == "ACCEPTED_MEMBERSHIP"].copy()
    d["symbol"] = d["symbol"].astype(str).str.strip().str.upper()
    d["membership_start"] = pd.to_datetime(d["membership_start"], errors="coerce")
    d["membership_end"] = pd.to_datetime(d["membership_end"], errors="coerce")
    d = d.dropna(subset=["membership_start"])
    # an open-ended final segment should still match dates after it
    d["membership_end"] = d["membership_end"].fillna(pd.Timestamp.max)
    return d[["symbol", "sector", "membership_start", "membership_end",
              "source_confidence"]].reset_index(drop=True)


def proven_from(path: str = TABLE) -> pd.Timestamp:
    """Earliest date any membership is proven — before this, nothing is knowable."""
    return load_membership(path)["membership_start"].min()


def members_at(date, path: str = TABLE) -> pd.DataFrame:
    """All (symbol, sector) pairs valid on `date`, half-open."""
    d = load_membership(path)
    ts = pd.Timestamp(date)
    return d[(d["membership_start"] <= ts) & (ts < d["membership_end"])]


def sectors_at(symbol: str, date, path: str = TABLE) -> set[str]:
    m = members_at(date, path)
    return set(m.loc[m["symbol"] == str(symbol).strip().upper(), "sector"])


def attach_sectors(features: pd.DataFrame, date_col: str = "Date",
                   symbol_col: str = "Ticker", path: str = TABLE) -> pd.DataFrame:
    """Fan `features` out to one row per (row, sector) valid on that row's date.

    Rows with no proven membership are kept with sector=UNPROVEN — dropping them
    would silently shrink the universe and make a coverage gap look like a
    universe choice.
    """
    if features.empty:
        return features.assign(sector=pd.Series(dtype=object))
    d = load_membership(path)
    f = features.copy()
    f["_sym"] = f[symbol_col].astype(str).str.strip().str.upper()
    f["_dt"] = pd.to_datetime(f[date_col])

    joined = f.merge(d, left_on="_sym", right_on="symbol", how="left")
    ok = (joined["membership_start"] <= joined["_dt"]) & \
         (joined["_dt"] < joined["membership_end"])
    hit = joined[ok].drop(columns=["symbol", "membership_start", "membership_end"])

    matched = set(zip(hit["_sym"], hit["_dt"]))
    miss = f[~pd.Series(list(zip(f["_sym"], f["_dt"])), index=f.index).isin(matched)].copy()
    miss["sector"] = UNPROVEN
    miss["source_confidence"] = ""

    out = pd.concat([hit, miss], ignore_index=True)
    return out.drop(columns=["_sym", "_dt"])


def attach_sectors_frozen(features: pd.DataFrame, freeze_date, date_col: str = "Date",
                          symbol_col: str = "Ticker", path: str = TABLE) -> pd.DataFrame:
    """Fan out using membership as it stands on ONE date, applied to every row.

    This is deliberately the look-ahead defect, reproduced in the NSE taxonomy.
    It exists so the PIT-vs-static delta can be decomposed: comparing dated NSE
    membership against an undated *scorecard* map changes two things at once
    (the dating AND the taxonomy), and the two effects are not separable from
    that comparison alone. Holding the taxonomy fixed and varying only the
    dating isolates the look-ahead.
    """
    if features.empty:
        return features.assign(sector=pd.Series(dtype=object))
    snap = members_at(freeze_date, path)[["symbol", "sector", "source_confidence"]]
    f = features.copy()
    f["_sym"] = f[symbol_col].astype(str).str.strip().str.upper()
    out = f.merge(snap, left_on="_sym", right_on="symbol", how="left")
    out["sector"] = out["sector"].fillna(UNPROVEN)
    out["source_confidence"] = out["source_confidence"].fillna("")
    return out.drop(columns=["_sym", "symbol"])


def coverage(dates, path: str = TABLE) -> pd.DataFrame:
    """Per-date proven symbol/sector counts — for reporting, never for gating."""
    rows = []
    for dt in dates:
        m = members_at(dt, path)
        rows.append({"date": pd.Timestamp(dt).date(),
                     "proven_symbols": m["symbol"].nunique(),
                     "proven_sectors": m["sector"].nunique(),
                     "rows": len(m)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    d = load_membership()
    print(f"proven intervals: {len(d):,} · {d['symbol'].nunique()} symbols · "
          f"{d['sector'].nunique()} sectors")
    print(f"earliest proven: {proven_from().date()}")

    probe = pd.Timestamp("2024-09-30")
    half_open = len(members_at(probe))
    closed = len(d[(d["membership_start"] <= probe) & (probe <= d["membership_end"])])
    print(f"\nboundary behaviour at {probe.date()} (a review date):")
    print(f"  half-open [start, end): {half_open}")
    print(f"  closed    [start, end]: {closed}   <- {closed/half_open-1:+.0%} phantom rows")

    per = d.groupby("symbol")["sector"].nunique()
    print(f"\n1:many: {(per >= 2).sum()}/{len(per)} symbols in >=2 sectors "
          f"(mean {per.mean():.2f}, max {per.max()})")
    print(f"  worst: {', '.join(per.sort_values(ascending=False).head(4).index)}")
