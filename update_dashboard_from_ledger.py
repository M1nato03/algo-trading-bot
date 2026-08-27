"""Rebuild the dashboard's Arena and Research panels from the run ledger.

Until now the arena numbers on the dashboard were transcribed by hand out of
markdown dossiers. That is how +1004% stayed on the front page for months after
the panel underneath it turned out to be corrupt, and why nothing flagged that
the figure needed 13.5x leverage and was ~100% an unrealised mark.

The ledger is now the only source. A strategy shows a number only if a logged
run produced it, and the row carries how many gates it passed and how many
configurations were tried to get there. Legacy claims with no recorded data
file, window or universe are kept visible but labelled UNCERTIFIED rather than
quietly deleted — the audit trail matters more than a tidy leaderboard.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_ledger import load_ledger, verify

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard_ui", "base_data.json")
BENCH_FALLBACK = 229.9  # only if no arena run has logged one
# Read from the newest arena entry rather than hardcoded, for the same reason
# BENCH is: a stale label is how a board starts describing a run it did not do.
WINDOW_FALLBACK = "2014-01→2025-12"


def _win_of(entry: dict) -> str:
    """The window this specific run used, e.g. '2014-01→2025-12'."""
    w = entry.get("window") or {}
    if w.get("start") and w.get("end"):
        return f"{str(w['start'])[:7]}→{str(w['end'])[:7]}"
    return WINDOW_FALLBACK


def main() -> None:
    data = json.load(open(BASE, encoding="utf-8"))
    entries = load_ledger()

    # Keep the most recent run per strategy — later runs supersede earlier ones.
    #
    # Keyed on the strategy FAMILY, not the full name. Arena names carry the
    # winning variant ("MACD E1/X2"), so when a sweep picks a different variant
    # the old entry is a different key and survives as its own row. On
    # 2026-08-15 that put the superseded "MACD E1/X2  247.4%" at rank 1 above
    # the corrected "MACD E2/X2  77.1%" — the dashboard was publishing a number
    # already known to be wrong, which is the one thing it exists to prevent.
    def family(name: str) -> str:
        head = name.split()[0] if name.split() else name
        return head.rstrip(",:").upper()

    latest: dict[str, dict] = {}
    for e in entries:
        key = family(e["strategy"])
        prev = latest.get(key)
        if prev is None or e["ts"] >= prev["ts"]:
            latest[key] = e

    # The benchmark is whatever the newest arena run measured, not a constant.
    # It was hardcoded at 229.9 and the 2026-08-15 universe fix moved it to
    # 226.2 — a stale floor makes every strategy look better than it is, which
    # is the same class of error the fix was correcting.
    BENCH = BENCH_FALLBACK
    WINDOW = WINDOW_FALLBACK
    for e in sorted(entries, key=lambda x: x["ts"]):
        b = (e.get("results") or {}).get("benchmark_ew_pct")
        if b is not None:
            BENCH = float(b)
            w = e.get("window") or {}
            if w.get("start") and w.get("end"):
                WINDOW = f"{str(w['start'])[:7]}→{str(w['end'])[:7]}"

    certified, legacy = [], []
    for e in latest.values():
        # dedup key is the family; what the board SHOWS is the full name, so the
        # winning variant stays visible
        name = e["strategy"]
        cert = e.get("certificate") or {}
        res = e.get("results", {})
        ok, _ = verify(e)
        cc = res.get("cash_constrained_pct")
        if cert and cc is not None and ok:
            certified.append({
                "name": name,
                "ret": round(cc, 1),
                "dd": cert.get("max_dd_pct") or res.get("max_dd_pct"),
                # Each row carries the window IT was run on, not a global label.
                # Sessions run different windows against this one ledger — a
                # 12-year 173% and a 5-year 21% sitting under one header read as
                # comparable when they are not, which is the exact sin the arena
                # was built to end.
                "win": _win_of(e),
                "cc": True,
                "status": f"{cert['passed']}/{cert['of']} GATES · "
                          f"{'CERTIFIED' if cert['passed'] == cert['of'] else 'NOT CERTIFIED'}",
                "note": (f"cash-constrained ₹10L @50bps · {e.get('n_configs_tried',1)} config"
                         f"{'s' if e.get('n_configs_tried',1) > 1 else ''} tried · "
                         f"peak capital {res.get('peak_capital_lakh','?')}L · "
                         f"audited panel, {'beats' if cc > BENCH else 'loses to'} equal-weight"),
            })
        else:
            if cert:
                continue        # superseded by a later audited run; keep it in the
                                # ledger, not on the dashboard — showing the same
                                # strategy twice invites comparing an audited number
                                # against a pre-fix one
            claimed = res.get("headline_pct") or cc
            legacy.append({
                # ret is deliberately None. The comparison chart plots any row that
                # has one, and an unverifiable +1004% rendered as the tallest green
                # bar on the page reads as "best strategy" — which is the exact
                # failure being corrected. The claim stays visible in the note.
                "ret": None,
                "name": name,
                "dd": res.get("max_dd_pct"),
                "win": "unrecorded",
                "cc": False,
                "status": "UNCERTIFIED · NO PROVENANCE",
                "note": (f"claimed {claimed:.1f}% — transcribed from dossier prose; no data "
                         f"file, window, universe or config was recorded, so it cannot be "
                         f"reproduced or verified"
                         if isinstance(claimed, (int, float)) else
                         "no recorded provenance — cannot be reproduced or verified"),
            })

    certified.sort(key=lambda r: -r["ret"])
    legacy.sort(key=lambda r: -(r["ret"] or 0))
    rows = certified + [{
        "name": "Equal-weight PIT universe (benchmark)", "ret": BENCH, "dd": None,
        "win": WINDOW, "cc": True, "status": "BENCHMARK",
        "note": f"do-nothing floor every strategy must clear · "
                f"{((1 + BENCH/100) ** (1/4.91) - 1) * 100:.1f}% CAGR",
    }] + legacy
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    data.setdefault("shadow", {})["arena"] = rows

    data["research"] = data.get("research", {})
    data["research"]["audit"] = {
        "headline": "Every pre-2026-08 arena number is void.",
        "why": [
            "The survivorship-free panel booked 231 stock splits as real 50-90% "
            "single-day losses: NSE's PREV_CLOSE is not split-adjusted, so the "
            "adjustment factor computed to 1.0 and the split passed through.",
            "The +1004% headline used 72 CSVs chosen in 2026 (survivorship), "
            "needed ₹135L against a ₹10L base (13.5x silent leverage), and was "
            "~100% an unrealised mark on positions its own exit rules never closed "
            "(-29.2% realized / +1011% unrealised).",
            "No result log existed. The registry carries governance status but not "
            "one return figure; every dashboard number was hand-copied from prose.",
        ],
        "now": [
            f"Panel rebuilt from 1,551 raw NSE bhavcopy days: 3.24M rows, 3,820 symbols. "
            f"Audit 9/9 PASS — 69/70 symbols reconcile against an independent source, "
            f"79/81 delisted NSE names present (survivorship measured, not asserted), "
            f"universe flag lagged so membership cannot peek at its own day.",
            "Every result now carries the SHA-256 of the panel it came from. If the "
            "panel changes, the entry shows STALE instead of drifting silently.",
            "No strategy is certified. All three fail G1 (capital) and G5 (deflated "
            "Sharpe after paying for the search).",
        ],
    }

    json.dump(data, open(BASE, "w", encoding="utf-8"), indent=1)
    print(f"wrote {BASE}")
    print(f"\n{'RANK':<5}{'STRATEGY':<40}{'RET':>9}  STATUS")
    print("-" * 92)
    for r in rows:
        ret = f"{r['ret']:.1f}%" if isinstance(r["ret"], (int, float)) else "—"
        print(f"{r['rank']:<5}{r['name'][:39]:<40}{ret:>9}  {r['status']}")


if __name__ == "__main__":
    main()
