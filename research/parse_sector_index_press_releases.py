"""
Parse NSE Indices press releases into dated sector-index inclusion/exclusion events.

These PDFs are the delta stream for 2022-09 onward. They are strictly better than
`IndexInclExcl.xlsx` because they carry the NSE SYMBOL alongside the company name,
so no name->symbol resolution is needed; the Excel is name-keyed and a rename
(Infibeam Incorporation -> Infibeam Avenues) silently breaks the match.

Parsed from TEXT, not tables: pdfplumber fragments these layouts into ~137 table
pieces, while the text form is regular:

    2) Replacements on account of semi-annual review of sectoral indices:
    a) Nifty Auto
    The following company is being excluded:
    Sr. No. Company Name Symbol
    1 Apollo Tyres Ltd. APOLLOTYRE
    The following company is being included:
    ...

Heading style changed over time — 2022-2024 files use `1) NIFTY Commodities`,
newer ones `a) Nifty Auto` — so the section regex accepts both. A throwaway regex
that assumed one style returned 0 events for three files while the data was
fully present; per-file counts are printed here so that failure mode is visible
rather than silent.

Output: reports/sector_rotation_certification/sector_index_press_release_events.csv
"""
from __future__ import annotations

import glob
import os
import re
import sys
from datetime import datetime

import pandas as pd
import pdfplumber

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF_DIR = os.path.join(ROOT, "data", "pit_universe_raw", "niftyindices_press_releases")
OUT_DIR = os.path.join(ROOT, "reports", "sector_rotation_certification")
OUT = os.path.join(OUT_DIR, "sector_index_press_release_events.csv")

# Canonical index names come from the fetched rosters, not a hand-written regex.
# A substring pattern let "Nifty Financial Services Ex-Bank" and "…25/50" match as
# "Financial Services" and pollute that index's history; matching is exact after
# normalisation so those variants are ignored rather than silently merged.
MANIFEST = os.path.join(ROOT, "data", "pit_universe_raw", "index_constituents",
                        "_fetch_manifest.csv")


def canonical_indices() -> dict[str, str]:
    """normalised name -> canonical index name, from the anchor manifest."""
    d = pd.read_csv(MANIFEST)
    d = d[d["status"] == "OK"]
    return {norm_index(n): n for n in d["index_name"]}


def norm_index(s: str) -> str:
    s = re.sub(r"(?i)\bindex\b", "", str(s))
    s = re.sub(r"[^a-z0-9]+", "", s.lower())
    return s


# Headings appear at either outline level and the style changed over time:
#   2022-2024 flat      ->  "15) Nifty Auto"      (each index is a top-level item)
#   2025+ grouped       ->  "2) sectoral indices:" then "a) Nifty Auto"
# So match a heading at ANY level and bound it by the next heading of any level.
ANY_HEAD = re.compile(r"(?im)^\s*([a-z]{1,2}|\d{1,2})[\)\.]\s*(Nifty[^\n]{0,60}?)\s*$")
EXCL = re.compile(r"(?i)following\s+(?:company|companies)\s+(?:is|are)\s+being\s+excluded")
INCL = re.compile(r"(?i)following\s+(?:company|companies)\s+(?:is|are)\s+being\s+included")
# "1 Apollo Tyres Ltd. APOLLOTYRE"  -> rank, name, trailing all-caps symbol
ROW = re.compile(r"^\s*(\d{1,2})\s+(.+?)\s+([A-Z][A-Z0-9&\-]{1,19})\s*$")
EFF = re.compile(r"(?i)effective\s+from\s+([A-Z][a-z]+\s+\d{1,2},\s*\d{4})")


def effective_date(txt: str):
    m = EFF.search(txt)
    if not m:
        return None
    try:
        return datetime.strptime(re.sub(r"\s+", " ", m.group(1)), "%B %d, %Y").date()
    except ValueError:
        return None


def parse_pdf(path: str, canon: dict[str, str]) -> list[dict]:
    try:
        with pdfplumber.open(path) as pdf:
            txt = "\n".join((p.extract_text() or "") for p in pdf.pages)
    except Exception as e:
        print(f"    UNREADABLE {os.path.basename(path)}: {str(e)[:60]}")
        return []
    eff = effective_date(txt)
    if eff is None:
        return []

    # Every heading, at any outline level. Bounding each to the NEXT heading (of
    # any level) is what stops the last section running to end-of-document and
    # swallowing the broad-market lists — that bug produced 722 events for one
    # index. Only headings whose name matches an anchored index exactly are kept.
    heads = list(ANY_HEAD.finditer(txt))
    out = []
    for i, h in enumerate(heads):
        canonical = canon.get(norm_index(h.group(2)))
        if canonical is None:
            continue                     # broad-market, Ex-Bank, 25/50 variants
        body = txt[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(txt)]
        # `Note:` paragraphs sit between headings and name companies in prose —
        # drop them or they parse as membership rows
        body = re.split(r"(?im)^\s*Note\s*:", body)[0]
        marks = sorted([(m.start(), "EXCLUSION") for m in EXCL.finditer(body)]
                       + [(m.start(), "INCLUSION") for m in INCL.finditer(body)])
        for j, (pos, kind) in enumerate(marks):
            chunk = body[pos: marks[j + 1][0] if j + 1 < len(marks) else len(body)]
            for line in chunk.splitlines():
                if "Sr. No." in line or "Company Name" in line:
                    continue
                m = ROW.match(line.strip())
                if not m:
                    continue
                name, sym = m.group(2).strip(), m.group(3).strip()
                if sym in ("NSE", "NIFTY", "INDEX"):
                    continue
                out.append({"index_name": canonical, "effective_date": eff,
                            "symbol": sym, "company_name_raw": name,
                            "event": kind, "source_file": os.path.basename(path)})
    return out


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    pdfs = sorted(glob.glob(os.path.join(PDF_DIR, "*.pdf")))
    print(f"scanning {len(pdfs)} press releases for sector-index changes\n")

    canon = canonical_indices()
    print(f"  anchored indices: {len(canon)}\n")
    rows, hits = [], []
    for p in pdfs:
        ev = parse_pdf(p, canon)
        if ev:
            rows += ev
            eff = ev[0]["effective_date"]
            hits.append((os.path.basename(p), eff, len(ev), len({e["index_name"] for e in ev})))
    if not rows:
        raise SystemExit("FATAL: 0 events parsed from any release — refusing to write "
                         "an empty delta stream. Check the heading regex against a "
                         "sample file before trusting this.")

    d = pd.DataFrame(rows)
    d = d.dropna(subset=["effective_date"]).drop_duplicates()
    d = d.sort_values(["effective_date", "index_name", "event", "symbol"])
    d.to_csv(OUT, index=False)

    print(f"  {'FILE':<26}{'EFFECTIVE':<13}{'EVENTS':>7}{'INDICES':>9}")
    print("  " + "-" * 56)
    for f, eff, n, k in sorted(hits, key=lambda x: str(x[1])):
        print(f"  {f:<26}{str(eff):<13}{n:>7}{k:>9}")
    print(f"\n{len(d)} events · {d['index_name'].nunique()} indices · "
          f"{d['effective_date'].min()} .. {d['effective_date'].max()}")
    print(f"  inclusions {(d.event=='INCLUSION').sum()} · exclusions {(d.event=='EXCLUSION').sum()}")
    print(f"-> {OUT}")

    miss = [os.path.basename(p) for p in pdfs if os.path.basename(p) not in {h[0] for h in hits}]
    print(f"\n  releases with no sector content: {len(miss)} of {len(pdfs)} "
          f"(SME Emerge / fixed-income / broad-market only)")


if __name__ == "__main__":
    main()
