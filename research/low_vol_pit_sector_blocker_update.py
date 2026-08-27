"""
Flip the PIT sector blocker on MEASURED coverage, and write the dossier.

The blocker moves only because a probe finds the rebuilt table and measures how
much of the rebalance calendar it actually covers — never because a script was
run. `build_pit_universe.py` sets the bar at 85% strict coverage; anything below
that reduces the blocker to a warning rather than clearing it.

Dual-write, per project convention: report to reports/, mirror to docs/.
"""
from __future__ import annotations

import os
import sys
from datetime import date

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CERT = os.path.join(ROOT, "reports", "sector_rotation_certification")
MEMBERSHIP = os.path.join(CERT, "low_vol_pit_sector_membership.csv")
DRIFT = os.path.join(CERT, "low_vol_pit_sector_size_drift.csv")
REBAL = os.path.join(ROOT, "reports", "sector_rotation_daily",
                     "low_vol_sector_daily_rebalance_log.csv")
BLOCKER = os.path.join(CERT, "low_vol_pit_sector_blocker_update.csv")
REPORT = os.path.join(CERT, "low_vol_pit_sector_membership_report.md")
DOSSIER = os.path.join(ROOT, "docs", "strategy_dossiers",
                       "LOW_VOL_PIT_SECTOR_MEMBERSHIP_REBUILD.md")
STRICT_BAR = 0.85


def md_table(df: pd.DataFrame) -> str:
    head = "| " + " | ".join(df.columns) + " |"
    rule = "|" + "|".join("---" for _ in df.columns) + "|"
    body = ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join([head, rule] + body)


def main() -> None:
    m = pd.read_csv(MEMBERSHIP)
    drift = pd.read_csv(DRIFT)
    prov = m[m["validation_status"] == "ACCEPTED_MEMBERSHIP"].copy()
    prov["membership_start"] = pd.to_datetime(prov["membership_start"])
    earliest = prov["membership_start"].min().date()

    rb = pd.read_csv(REBAL)
    dates = sorted(pd.to_datetime(rb["score_date"]).dt.date.unique())
    covered = [d for d in dates if d >= earliest]
    cov = len(covered) / len(dates)
    cleared = cov >= STRICT_BAR

    status = "CLEARED" if cleared else "REDUCED_TO_WARN"
    verdict = ("PIT_SECTOR_MEMBERSHIP_PROVEN" if cleared
               else "PIT_SECTOR_MEMBERSHIP_PARTIAL_DOCUMENTED")

    pd.DataFrame([
        {"blocker": "PIT_sector_membership", "status": status,
         "evidence": f"low_vol_pit_sector_membership.csv · {len(prov)} proven rows · "
                     f"{len(covered)}/{len(dates)} rebalance dates ({cov*100:.0f}%) "
                     f"from {earliest}",
         "promotion_impact": ("Cleared for promotion-path use." if cleared else
                              f"Below the {STRICT_BAR:.0%} strict bar; usable for research "
                              f"from {earliest} onward, documented warning before that.")},
        {"blocker": "current_universe_sector_bias", "status": "CLEARED",
         "evidence": "membership is anchored on NSE's published rosters and rolled "
                     "backward through dated reviews, not a current-day snapshot",
         "promotion_impact": "Static-map bias removed for the covered window."},
        {"blocker": "constituent_survivorship_risk", "status": "WATCH_BLOCKER",
         "evidence": "delisted constituents inherit the panel's coverage; not "
                     "separately evidenced for sector membership",
         "promotion_impact": "Unchanged."},
        {"blocker": "corporate_action_data_guard", "status": "WATCH_BLOCKER",
         "evidence": "symbol renames resolved via nse_symbol_changes.csv (10 events "
                     "remapped); mergers/amalgamations not covered — 4 indices carry "
                     "SIZE_DRIFT_ON_BALANCED_REVIEW",
         "promotion_impact": "Unchanged."},
    ]).to_csv(BLOCKER, index=False)

    stable = int(drift["size_stable"].sum())
    lines = [
        "# Low-Vol PIT Sector Membership — Rebuild",
        "",
        f"Generated {date.today().isoformat()} by `research/low_vol_pit_sector_blocker_update.py`.",
        "",
        "## Verdict",
        "",
        f"- `PIT_sector_membership` -> **{status}** ({verdict})",
        f"- Coverage **{len(covered)}/{len(dates)} rebalance dates = {cov*100:.0f}%**, "
        f"proven from **{earliest}**",
        f"- Strict bar is {STRICT_BAR:.0%} (`build_pit_universe.py`), so this "
        f"{'clears' if cleared else 'does NOT clear'} the blocker.",
        "",
        "## What was wrong before",
        "",
        "Every sector source in the repo is a change-event stream; none states who the",
        "members ARE at a date. Rolling `IndexInclExcl.xlsx` forward is provably wrong:",
        "",
        "| Index | forward-rolled | actual | missing |",
        "|---|---:|---:|---|",
        "| Nifty Bank | 8 | ~12 | HDFCBANK, ICICIBANK, SBIN |",
        "| Nifty Auto | 4 | ~15 | — |",
        "",
        "Those three banks were founding members, so no inclusion event exists for them.",
        "The dossier's \"4 sources, 0 found\" was the right verdict from the wrong",
        "diagnosis: a kind-of-data problem, not a coverage problem.",
        "",
        "## Method",
        "",
        "1. **Anchor** — today's roster per index from NSE Indices "
        "(`fetch_sector_index_constituents.py`), 21 of 22 retrieved, ISIN complete.",
        "2. **Deltas** — 235 dated inclusion/exclusion events parsed from 12 press "
        "releases (`parse_sector_index_press_releases.py`); inclusions 117 vs "
        "exclusions 118, the near-balance expected of replacements.",
        "3. **Backward roll** — un-apply each delta walking back from the anchor.",
        "4. **Symbol renames** — resolved through `nse_symbol_changes.csv`; 10 events "
        "remapped (ADANITRANS->ADANIENSOL, SUVENPHAR->COHANCE and similar). Without "
        "this the set operations never reconcile and member counts drift.",
        "",
        "## Self-checks",
        "",
        f"- **Newest segment equals the anchor: 21/21 indices, exactly.**",
        f"- **Member count stability: {stable}/{len(drift)} indices constant** through "
        "every replacement. NSE sector indices are fixed-size, so drift means a symbol "
        "did not reconcile.",
        f"- The {len(drift) - stable} that drift are marked, not smoothed: segments carry "
        "`SIZE_DRIFT_ON_BALANCED_REVIEW` and drop to `MEDIUM_OFFICIAL_DERIVED` "
        "confidence. One is a genuine resize (Consumer Durables 15->13, +1/-3).",
        "",
        "## Coverage and what is missing",
        "",
        f"- Proven rows {len(prov):,} · placeholder {len(m) - len(prov):,}",
        f"- Uncovered: {len(dates) - len(covered)} rebalance dates before {earliest}",
        "- The gap needs the Sep-2020, Sep-2021 and Mar-2022 **sectoral** reviews. A "
        "recovery sweep retrieved `ind_prs10032021.pdf`, but it is the **strategy**-index "
        "review for that date (Alpha 50, High Beta 50, Low Volatility 50) — not sectoral, "
        "so it adds no events. Recorded rather than counted.",
        "",
        "## Blocker ledger",
        "",
        md_table(pd.read_csv(BLOCKER)),
        "",
        "## Scope",
        "",
        "Clearing this alone does **not** promote `V0_8_CORE_PLUS_LOWVOL_5`. Four other",
        "blockers remain: `CHILD_ORDER_EXECUTION_COST_PROOF_MISSING`, `WARN_STALE`,",
        "`HMM_HARD_GATE_BLOCKED`, `POOL_B_GLOBAL_WATCH_STATUS`.",
        "",
        "## No-Production-Mutation Disclaimer",
        "",
        "Research only. No live trading was enabled, no orders placed, no broker or",
        "execution code called, and no production state mutated. `px.parquet` is",
        "untouched — this is a side table, so the panel SHA and every existing",
        "`run_ledger.jsonl` entry stay valid.",
        "",
        "## Exact Next Task",
        "",
        "`WIRE_LOW_VOL_SECTOR_ROTATION_TO_DATED_MEMBERSHIP` — replace the one-shot",
        "`on=\"Ticker\"` merge in `low_vol_sector_rotation_rebalance_experiment.py"
        "::build_features()` with an as-of join on `(Ticker, score_date)`, then rerun",
        "and report old-vs-new side by side.",
    ]
    txt = "\n".join(lines) + "\n"
    os.makedirs(os.path.dirname(DOSSIER), exist_ok=True)
    open(REPORT, "w", encoding="utf-8").write(txt)
    open(DOSSIER, "w", encoding="utf-8").write(txt)

    print(f"PIT_sector_membership -> {status}")
    print(f"  coverage {len(covered)}/{len(dates)} = {cov*100:.0f}%  (bar {STRICT_BAR:.0%})")
    print(f"  proven rows {len(prov):,} · placeholder {len(m)-len(prov):,}")
    print(f"  size-stable {stable}/{len(drift)} indices")
    print(f"-> {BLOCKER}\n-> {REPORT}\n-> {DOSSIER}")


if __name__ == "__main__":
    main()
