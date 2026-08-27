"""
Fetch current constituent rosters for the NSE sector indices — the missing anchor.

WHY THIS EXISTS
---------------
Every sector source in this repo is a CHANGE-EVENT stream. `IndexInclExcl.xlsx`
records inclusions and exclusions; the niftyindices press releases record
replacements. Neither ever states who the members ARE at a point in time.

Deltas without an anchor cannot produce membership. Rolling the Excel forward
from its first event proves it:

    Nifty Bank -> 8 members, MISSING HDFCBANK, ICICIBANK, SBIN
    Nifty Auto -> 4 members of ~15

Those three banks were founding members, so no inclusion event exists for them
and forward-rolling can never recover them. That is why the reconstruction
dossier concluded "0 sources found" — correct verdict, wrong diagnosis. It is a
kind-of-data problem, not a coverage problem.

This script supplies the anchor: today's roster per index, from NSE Indices'
own published constituent files, which carry symbol AND ISIN (the panel has
neither an ISIN column nor any sector field). Membership at any past date is
then the anchor rolled BACKWARD through the deltas.

Output: data/pit_universe_raw/index_constituents/<slug>_<fetch_date>.csv
        plus a fetch manifest recording what succeeded and what did not.
"""
from __future__ import annotations

import io
import os
import random
import sys
import time
from datetime import date

import pandas as pd
import requests

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "data", "pit_universe_raw", "index_constituents")
MANIFEST = os.path.join(OUT_DIR, "_fetch_manifest.csv")
BASE = "https://niftyindices.com/IndexConstituent/ind_{}list.csv"

# The 18 sector/thematic sheets that exist in IndexInclExcl.xlsx, plus the 4
# sector indices that exist today but are absent from that workbook because they
# launched after it was compiled (Healthcare, Consumer Durables, Oil & Gas,
# Private Bank). Several slugs are not a simple lowercasing of the index name,
# so each carries candidates tried in order.
INDICES: dict[str, list[str]] = {
    "Nifty Auto": ["niftyauto"],
    "Nifty Bank": ["niftybank"],
    "Nifty Commodities": ["niftycommodities"],
    "Nifty India Consumption": ["niftyindiaconsumption", "niftyconsumption"],
    "Nifty Energy": ["niftyenergy"],
    "Nifty Financial Services": ["niftyfinance", "niftyfinancialservices"],
    "Nifty FMCG": ["niftyfmcg"],
    "Nifty Infrastructure": ["niftyinfra", "niftyinfrastructure"],
    "Nifty IT": ["niftyit"],
    "Nifty Media": ["niftymedia"],
    "Nifty Metal": ["niftymetal"],
    "Nifty MNC": ["niftymnc"],
    "Nifty PSU Bank": ["niftypsubank"],
    "Nifty Pharma": ["niftypharma"],
    "Nifty PSE": ["niftypse"],
    "Nifty Realty": ["niftyrealty"],
    "Nifty Services Sector": ["niftyservice", "niftyservicessector"],
    "Nifty CPSE": ["niftycpse"],
    # present today, absent from the Excel
    "Nifty Healthcare Index": ["niftyhealthcare"],
    "Nifty Consumer Durables": ["niftyconsumerdurables"],
    "Nifty Oil & Gas": ["niftyoilgas"],
    # NSE abbreviates this one; the obvious slug 404s
    "Nifty Private Bank": ["niftypvtbank", "niftyprivatebank"],
}
REQUIRED = {"Company Name", "Industry", "Symbol", "Series", "ISIN Code"}


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.niftyindices.com/",
    })
    return s


def fetch(s: requests.Session, slug: str):
    """Return a DataFrame, or None. Never raises — a failure is recorded, not thrown."""
    for attempt in range(3):
        try:
            time.sleep(random.uniform(0.4, 0.9))
            r = s.get(BASE.format(slug), timeout=30)
            if r.status_code == 200 and len(r.content) > 200 and b"," in r.content[:200]:
                d = pd.read_csv(io.StringIO(r.text))
                d.columns = [c.strip() for c in d.columns]
                if REQUIRED.issubset(set(d.columns)) and len(d) > 0:
                    return d
                return None
            if r.status_code == 404:
                return None
        except Exception:
            time.sleep(2 + 3 * attempt)
    return None


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    s = session()
    today = date.today().isoformat()
    rows, ok, bad = [], 0, []

    print(f"fetching {len(INDICES)} sector index rosters -> {OUT_DIR}\n")
    for name, slugs in INDICES.items():
        got, used = None, None
        for slug in slugs:
            got = fetch(s, slug)
            if got is not None:
                used = slug
                break
        if got is None:
            bad.append(name)
            rows.append({"index_name": name, "slug_tried": ";".join(slugs),
                         "fetch_date": today, "status": "FAILED",
                         "n_members": 0, "file": ""})
            print(f"  FAIL  {name:<28} tried {', '.join(slugs)}")
            continue
        fn = f"{used}_{today}.csv"
        got.to_csv(os.path.join(OUT_DIR, fn), index=False)
        ok += 1
        rows.append({"index_name": name, "slug_tried": used, "fetch_date": today,
                     "status": "OK", "n_members": len(got), "file": fn})
        print(f"  ok    {name:<28} {len(got):>3} members  isin={got['ISIN Code'].notna().sum()}/{len(got)}")

    pd.DataFrame(rows).to_csv(MANIFEST, index=False)
    print(f"\n{ok}/{len(INDICES)} fetched · manifest -> {MANIFEST}")
    if bad:
        print(f"  not retrieved: {', '.join(bad)}")
        print("  (recorded as FAILED in the manifest — never silently skipped)")

    # The anchor must be right or every backward roll inherits the error.
    bank = [r for r in rows if r["index_name"] == "Nifty Bank" and r["status"] == "OK"]
    if bank:
        d = pd.read_csv(os.path.join(OUT_DIR, bank[0]["file"]))
        syms = set(d["Symbol"].str.strip())
        need = {"HDFCBANK", "ICICIBANK", "SBIN"}
        print(f"\nANCHOR SANITY — Nifty Bank has {len(d)} members")
        print(f"  founding members present: {sorted(need & syms)}")
        print(f"  {'PASS — forward-rolling the Excel loses exactly these' if need <= syms else 'FAIL: ' + str(sorted(need - syms))}")


if __name__ == "__main__":
    main()
