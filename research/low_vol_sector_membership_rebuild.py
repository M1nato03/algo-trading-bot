"""
Reconstruct point-in-time NSE sector-index membership by rolling deltas BACKWARD.

THE PROBLEM THIS SOLVES
-----------------------
Every sector source in this repo is a change-event stream; none states who the
members ARE at a date. Rolling `IndexInclExcl.xlsx` forward from its first event
is provably wrong — Nifty Bank comes out with 8 members, missing HDFCBANK,
ICICIBANK and SBIN, because founding members have no inclusion event. That is
why the reconstruction dossier concluded "0 sources found": right verdict, wrong
diagnosis. It is a kind-of-data problem, not a coverage problem.

The fix is an anchor. `fetch_sector_index_constituents.py` pulls today's roster
per index from NSE Indices; membership at any earlier date is that roster with
the deltas UN-applied:

    walking back past an INCLUSION effective D  ->  the symbol was NOT a member before D
    walking back past an EXCLUSION effective D  ->  the symbol WAS a member before D

SELF-CHECK THAT MAKES THIS TRUSTWORTHY
--------------------------------------
NSE sector indices have fixed sizes (Bank 12, IT 10, Auto 15, Pharma 20...). A
correct backward roll keeps the member count constant through every replacement.
Drift means an event was mis-parsed or a one-sided replacement was recorded, so
size drift is reported per index rather than averaged away.

Coverage before the earliest delta is NOT extrapolated. It is emitted as
TEMPLATE_PLACEHOLDER, following `build_pit_universe.py`'s rule: mark missing
inputs instead of inventing membership evidence.

Output: reports/sector_rotation_certification/low_vol_pit_sector_membership.csv
"""
from __future__ import annotations

import glob
import os
import sys
from datetime import date

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

ANCHOR_DIR = os.path.join(ROOT, "data", "pit_universe_raw", "index_constituents")
EVENTS = os.path.join(ROOT, "reports", "sector_rotation_certification",
                      "sector_index_press_release_events.csv")
OUT_DIR = os.path.join(ROOT, "reports", "sector_rotation_certification")
OUT = os.path.join(OUT_DIR, "low_vol_pit_sector_membership.csv")
DRIFT = os.path.join(OUT_DIR, "low_vol_pit_sector_size_drift.csv")

WINDOW_START = pd.Timestamp("2020-01-01")
WINDOW_END = pd.Timestamp("2025-12-31")


def rename_map() -> dict[str, str]:
    """old symbol -> current symbol, chains followed.

    Events name a company by the ticker it carried AT THE TIME; the anchor uses
    today's. ADANITRANS became ADANIENSOL in 2023, SUVENPHAR became COHANCE in
    2025. Without this the rollback's set operations never reconcile — an
    INCLUSION of the old ticker discards nothing and the matching EXCLUSION adds
    a ghost, so the member count drifts even though every review was balanced.
    """
    p = os.path.join(ROOT, "data", "pit_universe_raw", "nse_symbol_changes.csv")
    if not os.path.exists(p):
        return {}
    d = pd.read_csv(p, header=None, names=["company", "old_symbol", "new_symbol", "date"])
    for c in ("old_symbol", "new_symbol"):
        d[c] = d[c].astype(str).str.strip().str.upper()
    direct = dict(zip(d["old_symbol"], d["new_symbol"]))
    out = {}
    for old in direct:
        cur, seen = old, {old}
        while cur in direct and direct[cur] not in seen:
            cur = direct[cur]
            seen.add(cur)
        if cur != old:
            out[old] = cur
    return out


def load_anchor() -> tuple[dict[str, set[str]], dict[str, pd.DataFrame], date]:
    man = pd.read_csv(os.path.join(ANCHOR_DIR, "_fetch_manifest.csv"))
    man = man[man["status"] == "OK"]
    rosters, frames, fetched = {}, {}, None
    for r in man.itertuples():
        d = pd.read_csv(os.path.join(ANCHOR_DIR, r.file))
        d.columns = [c.strip() for c in d.columns]
        d["Symbol"] = d["Symbol"].astype(str).str.strip().str.upper()
        rosters[r.index_name] = set(d["Symbol"])
        frames[r.index_name] = d
        fetched = pd.Timestamp(r.fetch_date)
    return rosters, frames, fetched


def roll_back(index_name: str, anchor: set[str], ev: pd.DataFrame, asof: pd.Timestamp):
    """Yield (valid_from, valid_to, members) walking backward from the anchor.

    Returns newest-first. `valid_to` is exclusive of the next change.
    """
    ev = ev.sort_values("effective_date", ascending=False)
    dates = sorted(ev["effective_date"].unique(), reverse=True)
    cur = set(anchor)
    hi = asof
    out = []
    pending = "CLEAN"                     # tag describing how THIS segment arose
    for d in dates:
        # The segment [d, hi) holds membership as it stands BEFORE un-applying d.
        # Emitting after the un-apply drops the anchor segment entirely and
        # shifts every interval one step early — the anchor roster then never
        # appears in the output at all.
        out.append((pd.Timestamp(d), hi, set(cur), pending))
        day = ev[ev["effective_date"] == d]
        before = len(cur)
        n_in = int((day["event"] == "INCLUSION").sum())
        n_out = int((day["event"] == "EXCLUSION").sum())
        for r in day.itertuples():                  # un-apply going backward
            if r.event == "INCLUSION":              # not a member before d
                cur.discard(r.symbol)
            else:                                   # was a member before d
                cur.add(r.symbol)
        # A balanced review that still changes the member count means a symbol
        # did not reconcile — a merger or amalgamation the rename register does
        # not cover, rather than a resize. Mark the EARLIER segment; never guess
        # which symbol is wrong.
        if len(cur) == before:
            pending = "CLEAN"
        elif n_in == n_out:
            pending = f"SIZE_DRIFT_ON_BALANCED_REVIEW:{before}->{len(cur)}"
        else:
            pending = f"INDEX_RESIZE:{before}->{len(cur)}(+{n_in}/-{n_out})"
        hi = pd.Timestamp(d)
    out.append((pd.NaT, hi, set(cur), "BEFORE_EARLIEST_DELTA"))
    return out


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    rosters, frames, fetched = load_anchor()
    ev = pd.read_csv(EVENTS)
    ev["effective_date"] = pd.to_datetime(ev["effective_date"])
    ev["symbol"] = ev["symbol"].astype(str).str.strip().str.upper()
    ren = rename_map()
    ev["symbol_raw"] = ev["symbol"]
    ev["symbol"] = ev["symbol"].map(lambda s: ren.get(s, s))
    n_ren = int((ev["symbol"] != ev["symbol_raw"]).sum())
    print(f"anchor: {len(rosters)} indices as of {fetched.date()}   "
          f"deltas: {len(ev)} events {ev.effective_date.min().date()}..{ev.effective_date.max().date()}")
    print(f"symbol renames applied: {n_ren} events remapped "
          f"({len(ren)} chains known)\n")

    rows, drift, earliest_proven = [], [], {}
    for index_name, anchor in sorted(rosters.items()):
        e = ev[ev["index_name"] == index_name]
        segs = roll_back(index_name, anchor, e, fetched)
        sizes = {len(m) for _, _, m, _ in segs}
        drift.append({"index_name": index_name, "anchor_size": len(anchor),
                      "sizes_seen": ";".join(str(s) for s in sorted(sizes)),
                      "n_segments": len(segs), "n_events": len(e),
                      "size_stable": len(sizes) == 1})
        proven_from = min((lo for lo, _, _, _ in segs if pd.notna(lo)), default=None)
        earliest_proven[index_name] = proven_from

        for lo, hi, members, tag in segs:
            proven = pd.notna(lo)
            drifted = tag.startswith("SIZE_DRIFT")
            for sym in sorted(members):
                rows.append({
                    "symbol": sym,
                    "company_name_raw": "",
                    "sector": index_name,
                    "sector_taxonomy": "NSE_SECTOR_INDEX",
                    "membership_start": (lo.date() if proven else ""),
                    "membership_end": (hi.date() if pd.notna(hi) else ""),
                    "source_id": "NSE_ANCHOR_PLUS_PRESS_RELEASE_BACKROLL",
                    "source_sheet_or_file": ("sector_index_press_release_events.csv"
                                             if proven else ""),
                    "source_confidence": ("MEDIUM_OFFICIAL_DERIVED" if drifted
                                          else "HIGH_OFFICIAL") if proven else "LOW_UNVERIFIED",
                    "symbol_resolution_status": "SYMBOL_NATIVE",
                    "validation_status": "ACCEPTED_MEMBERSHIP" if proven else "TEMPLATE_PLACEHOLDER",
                    "notes": (tag if tag != "CLEAN" else "") if proven else
                             "before the earliest recovered delta; membership not proven",
                })

    d = pd.DataFrame(rows)
    d.to_csv(OUT, index=False)
    dr = pd.DataFrame(drift)
    dr.to_csv(DRIFT, index=False)

    print(f"{'INDEX':<28}{'ANCHOR':>7}{'EVENTS':>7}{'SEGMENTS':>9}{'SIZES SEEN':>16}  STABLE")
    print("-" * 82)
    for r in dr.sort_values("size_stable").itertuples():
        print(f"{r.index_name:<28}{r.anchor_size:>7}{r.n_events:>7}{r.n_segments:>9}"
              f"{r.sizes_seen[:15]:>16}  {'yes' if r.size_stable else 'NO'}")

    proven = d[d["validation_status"] == "ACCEPTED_MEMBERSHIP"]
    place = d[d["validation_status"] == "TEMPLATE_PLACEHOLDER"]
    starts = [v for v in earliest_proven.values() if v is not None]
    print(f"\n{len(d):,} rows · proven {len(proven):,} · placeholder {len(place):,}")
    if starts:
        print(f"earliest proven membership: {min(starts).date()}   "
              f"(window needs {WINDOW_START.date()})")
    print(f"size-stable indices: {int(dr.size_stable.sum())}/{len(dr)}")
    print(f"\n-> {OUT}\n-> {DRIFT}")


if __name__ == "__main__":
    main()
