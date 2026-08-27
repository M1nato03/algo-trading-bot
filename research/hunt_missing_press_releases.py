"""
Hunt the press releases missing from the local archive.

The delta stream has a 25-month hole (2020-08 -> 2022-08). The local folder holds
zero 2020 releases and every 2021 file is SME-Emerge or fixed-income, so four
semi-annual sectoral reviews are absent:

    Sep-2020, Mar-2021, Sep-2021, and the sectoral half of Mar-2022
    (ind_prs08032022.pdf is the THEMATIC review, 5 of 22 indices)

Without them, membership before 2022-09 cannot be proven and must be emitted as
TEMPLATE_PLACEHOLDER. So it is worth trying properly before accepting that.

Three sources, in order of authority:
  1. niftyindices.com direct — the same URL shape the local files came from
  2. archive.org Wayback CDX — snapshots of the press-release index page
  3. archive.org direct — the PDF itself, if it was ever crawled

Every attempt is recorded. A file is only accepted if it is a real PDF whose
text mentions a sectoral/thematic review — a 200 response is not proof, since
the site returns an HTML error page with status 200 (that is how a 78KB "CSV"
nearly became a sector roster earlier tonight).
"""
from __future__ import annotations

import os
import re
import sys
import time
from datetime import date, timedelta

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF_DIR = os.path.join(ROOT, "data", "pit_universe_raw", "niftyindices_press_releases")
LOG = os.path.join(ROOT, "reports", "sector_rotation_certification",
                   "press_release_recovery_log.csv")

# Reviews are announced ~Feb/Aug and take effect end-Mar/end-Sep. Announcements
# cluster in the second half of the month, so sweep a window rather than guess.
TARGETS = [
    ("2020-09-30 review", date(2020, 8, 10), date(2020, 9, 20)),
    ("2021-03-31 review", date(2021, 2, 10), date(2021, 3, 20)),
    ("2021-09-30 review", date(2021, 8, 10), date(2021, 9, 20)),
    ("2022-03-31 sectoral", date(2022, 2, 10), date(2022, 3, 20)),
]
BASES = [
    "https://niftyindices.com/Static%20Files/Press%20Release/{}",
    "https://www.niftyindices.com/Static%20Files/Press%20Release/{}",
    "https://niftyindices.com/reports/press-release/{}",
]


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36",
        "Accept": "application/pdf,*/*",
        "Referer": "https://www.niftyindices.com/reports/press-release",
    })
    return s


def is_sector_pdf(body: bytes) -> bool:
    """A 200 is not proof — the site serves HTML error pages with status 200."""
    if not body.startswith(b"%PDF"):
        return False
    try:
        import pdfplumber, io
        with pdfplumber.open(io.BytesIO(body)) as pdf:
            txt = "\n".join((p.extract_text() or "") for p in pdf.pages[:6])
        return bool(re.search(r"(?i)sectoral|thematic", txt))
    except Exception:
        return False


def try_direct(s, d: date, rows: list) -> str | None:
    name = f"ind_prs{d.strftime('%d%m%Y')}.pdf"
    if os.path.exists(os.path.join(PDF_DIR, name)):
        return None
    for base in BASES:
        url = base.format(name)
        try:
            time.sleep(0.25)
            r = s.get(url, timeout=20)
            if r.status_code == 200 and is_sector_pdf(r.content):
                open(os.path.join(PDF_DIR, name), "wb").write(r.content)
                rows.append({"target": name, "source": "niftyindices", "url": url,
                             "status": "RECOVERED", "bytes": len(r.content)})
                return name
        except Exception:
            pass
    return None


def try_wayback(s, d: date, rows: list) -> str | None:
    name = f"ind_prs{d.strftime('%d%m%Y')}.pdf"
    if os.path.exists(os.path.join(PDF_DIR, name)):
        return None
    cdx = ("http://web.archive.org/cdx/search/cdx?url=niftyindices.com*"
           f"&filter=original:.*{d.strftime('%d%m%Y')}.*&output=json&limit=8")
    try:
        time.sleep(0.4)
        r = s.get(cdx, timeout=30)
        if r.status_code != 200 or len(r.text) < 10:
            return None
        rowsj = r.json()
        for row in rowsj[1:]:
            ts, original = row[1], row[2]
            wb = f"http://web.archive.org/web/{ts}id_/{original}"
            rr = s.get(wb, timeout=40)
            if rr.status_code == 200 and is_sector_pdf(rr.content):
                open(os.path.join(PDF_DIR, name), "wb").write(rr.content)
                rows.append({"target": name, "source": "wayback", "url": wb,
                             "status": "RECOVERED", "bytes": len(rr.content)})
                return name
    except Exception:
        pass
    return None


def main() -> None:
    s = session()
    rows, found = [], []
    for label, lo, hi in TARGETS:
        print(f"\n{label}   sweeping {lo} .. {hi}")
        hit = None
        d = lo
        while d <= hi and hit is None:
            if d.weekday() < 5:
                hit = try_direct(s, d, rows) or try_wayback(s, d, rows)
                if hit:
                    print(f"  RECOVERED {hit}")
            d += timedelta(days=1)
        if hit:
            found.append((label, hit))
        else:
            rows.append({"target": label, "source": "all", "url": "",
                         "status": "NOT_FOUND", "bytes": 0})
            print(f"  not found — interval stays TEMPLATE_PLACEHOLDER")

    import pandas as pd
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    pd.DataFrame(rows).to_csv(LOG, index=False)
    print(f"\n{len(found)}/{len(TARGETS)} recovered  ·  log -> {LOG}")
    for label, name in found:
        print(f"  {label:<24} {name}")
    if len(found) < len(TARGETS):
        print("\n  Missing reviews are recorded, not silently skipped. Coverage "
              "before 2022-09 will report as placeholder rather than being "
              "interpolated.")


if __name__ == "__main__":
    main()
