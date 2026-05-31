"""Research-only v0.8 baseline versus promotion-candidate audit.

This script reads existing research reports and separates the best research
baseline from the cleaner paper-shadow promotion path. It writes reports only
under reports/full_system_replay/ and does not import or call broker,
execution_router, live Pool A/B execution, or production state modules.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd

from data_freshness_guard import NOT_PROMOTABLE_DUE_TO_STALE_DATA, PROMOTION_BLOCKED_STALE_DATA, REPORT_ONLY_NOT_PROMOTABLE


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "full_system_replay"
DATA_INTEGRITY_DIR = ROOT / "reports" / "data_integrity"
DATA_FRESHNESS_DIR = ROOT / "reports" / "data_freshness"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "V0_8_PROMOTION_PATH_AUDIT.md"

SUMMARY_PATH = REPORT_DIR / "full_system_v0_8_summary.csv"
COST_PATH = REPORT_DIR / "full_system_v0_8_cost_adjusted_summary.csv"
GUARD_ENGINE_PATH = DATA_INTEGRITY_DIR / "corporate_action_data_guard_by_engine.csv"
GUARD_PROMOTION_PATH = DATA_INTEGRITY_DIR / "corporate_action_data_guard_promotion_summary.csv"
GUARD_CHECKLIST_PATH = DATA_INTEGRITY_DIR / "corporate_action_data_guard_checklist.csv"
FRESHNESS_PATH = DATA_FRESHNESS_DIR / "research_data_freshness_gate_summary.csv"

OUT_SUMMARY = REPORT_DIR / "full_system_v0_8_promotion_path_summary.csv"
OUT_BLOCKERS = REPORT_DIR / "full_system_v0_8_promotion_blockers.csv"
OUT_CLEAN = REPORT_DIR / "full_system_v0_8_clean_candidate_comparison.csv"
OUT_REPORT = REPORT_DIR / "full_system_v0_8_promotion_path_report.md"


TARGET_VARIANTS = [
    "V0_8_CORE_PLUS_LOWVOL_5",
    "V0_8_SIMPLE_CORE",
    "POOL_A_HMM_TRAIN_EXPANDING_SOFT",
    "POOL_A_HMM_TRAIN_EXPANDING_STRICT",
    "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10",
    "OLD_POOL_A_FREE_RUN",
    "DEFENSIVE_SLEEVE_ONLY",
    "NIFTY_BUY_HOLD",
    "GOLD_BUY_HOLD",
]


@dataclass(frozen=True)
class VariantProfile:
    variant: str
    components: tuple[str, ...]
    role_hint: str


PROFILES = {
    "V0_8_CORE_PLUS_LOWVOL_5": VariantProfile(
        "V0_8_CORE_PLUS_LOWVOL_5",
        ("OLD_POOL_A_CHAMPION", "HMM_REGIME_DETECTOR", "DEFENSIVE_SLEEVE", "LOW_VOL_SECTOR_ROTATION"),
        "growth_research_baseline",
    ),
    "V0_8_SIMPLE_CORE": VariantProfile(
        "V0_8_SIMPLE_CORE",
        ("OLD_POOL_A_CHAMPION", "HMM_REGIME_DETECTOR", "DEFENSIVE_SLEEVE"),
        "cleaner_simple_core",
    ),
    "POOL_A_HMM_TRAIN_EXPANDING_SOFT": VariantProfile(
        "POOL_A_HMM_TRAIN_EXPANDING_SOFT",
        ("OLD_POOL_A_CHAMPION", "HMM_REGIME_DETECTOR", "DEFENSIVE_SLEEVE"),
        "cleaner_low_drawdown_challenger",
    ),
    "POOL_A_HMM_TRAIN_EXPANDING_STRICT": VariantProfile(
        "POOL_A_HMM_TRAIN_EXPANDING_STRICT",
        ("OLD_POOL_A_CHAMPION", "HMM_REGIME_DETECTOR", "DEFENSIVE_SLEEVE"),
        "simple_core_equivalent",
    ),
    "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10": VariantProfile(
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10",
        ("OLD_POOL_A_CHAMPION", "HMM_REGIME_DETECTOR", "DEFENSIVE_SLEEVE", "POOL_B_RECOVERY", "LOW_VOL_SECTOR_ROTATION"),
        "prior_full_router",
    ),
    "OLD_POOL_A_FREE_RUN": VariantProfile(
        "OLD_POOL_A_FREE_RUN",
        ("OLD_POOL_A_CHAMPION",),
        "baseline_engine",
    ),
    "DEFENSIVE_SLEEVE_ONLY": VariantProfile(
        "DEFENSIVE_SLEEVE_ONLY",
        ("DEFENSIVE_SLEEVE",),
        "defensive_benchmark",
    ),
    "NIFTY_BUY_HOLD": VariantProfile(
        "NIFTY_BUY_HOLD",
        ("NIFTY_BENCHMARK",),
        "market_benchmark",
    ),
    "GOLD_BUY_HOLD": VariantProfile(
        "GOLD_BUY_HOLD",
        ("GOLD_BENCHMARK",),
        "gold_benchmark",
    ),
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def status_rank(status: str) -> int:
    order = {
        "PASS": 0,
        "FRESH": 0,
        "WARN": 1,
        "WARN_STALE": 1,
        "STALE": 1,
        "UNKNOWN": 2,
        "NEEDS_MARKET_CALENDAR": 2,
        "FAIL": 3,
        "FAIL_MISSING": 3,
        "MISSING": 3,
    }
    return order.get(str(status).upper(), 2)


def worst_status(statuses: Iterable[str]) -> str:
    values = [str(s) for s in statuses if pd.notna(s) and str(s).strip()]
    if not values:
        return "UNKNOWN"
    return max(values, key=status_rank)


def yes_no(flag: bool) -> str:
    return "yes" if flag else "no"


def classify_freshness(profile: VariantProfile, freshness: pd.DataFrame) -> tuple[str, list[str]]:
    if freshness.empty:
        return "UNKNOWN", ["freshness_report_missing", PROMOTION_BLOCKED_STALE_DATA, REPORT_ONLY_NOT_PROMOTABLE]

    area_map = {
        "OLD_POOL_A_CHAMPION": "OLD_POOL_A_CHAMPION",
        "POOL_B_RECOVERY": "POOL_B_RECOVERY",
        "LOW_VOL_SECTOR_ROTATION": "LOW_VOL_SECTOR_ROTATION",
        "HMM_REGIME_DETECTOR": "HMM_REGIME_DETECTOR",
        "DEFENSIVE_SLEEVE": "FULL_SYSTEM_V0_7",
        "FULL_SYSTEM_V0_8": "FULL_SYSTEM_V0_7",
        "NIFTY_BENCHMARK": "FULL_SYSTEM_V0_7",
        "GOLD_BENCHMARK": "FULL_SYSTEM_V0_7",
    }
    statuses: list[str] = []
    reasons: list[str] = []
    for component in profile.components:
        area = area_map.get(component)
        if not area:
            reasons.append(f"{component}:freshness_area_unknown")
            statuses.append("UNKNOWN")
            continue
        row = freshness[freshness["strategy_area"] == area]
        if row.empty:
            reasons.append(f"{component}:freshness_row_missing")
            statuses.append("UNKNOWN")
            continue
        first = row.iloc[0]
        gate = str(first.get("freshness_gate", first.get("freshness_status", "UNKNOWN")))
        promotable_value = str(first.get("promotable", "")).strip().lower()
        promotion_status = str(first.get("promotion_status", ""))
        statuses.append(gate)
        if gate not in {"PASS", "FRESH"} or promotable_value == "false" or promotion_status == NOT_PROMOTABLE_DUE_TO_STALE_DATA:
            reasons.append(f"{component}:{gate}")
            reasons.append(f"{component}:{NOT_PROMOTABLE_DUE_TO_STALE_DATA}")
            reasons.append(PROMOTION_BLOCKED_STALE_DATA)
            reasons.append(REPORT_ONLY_NOT_PROMOTABLE)
    return worst_status(statuses), reasons


def component_guard_rows(profile: VariantProfile, guard_by_engine: pd.DataFrame) -> pd.DataFrame:
    if guard_by_engine.empty:
        return pd.DataFrame()
    return guard_by_engine[guard_by_engine["engine"].isin(profile.components)].copy()


def classify_variant_guard(profile: VariantProfile, guard_by_engine: pd.DataFrame) -> tuple[str, str, str, str, list[str]]:
    rows = component_guard_rows(profile, guard_by_engine)
    if rows.empty:
        return "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", ["guard_rows_missing"]

    data_guard_status = worst_status(rows["overall_guard_status"].tolist())
    critical = []
    for _, row in rows.iterrows():
        blocker = row.get("critical_blockers")
        if pd.notna(blocker) and str(blocker).strip():
            critical.append(f"{row['engine']}:{blocker}")

    ca_status = "WARN" if status_rank(data_guard_status) <= status_rank("WARN") else data_guard_status
    survivorship = "WARN"
    pit_universe = "WARN"
    pit_sector = "FAIL" if "LOW_VOL_SECTOR_ROTATION" in profile.components else "WARN"

    if profile.components == ("NIFTY_BENCHMARK",) or profile.components == ("GOLD_BENCHMARK",):
        survivorship = "WARN"
        pit_universe = "WARN"
        pit_sector = "not_applicable"
    if profile.components == ("OLD_POOL_A_CHAMPION",):
        pit_sector = "not_applicable"

    if "LOW_VOL_SECTOR_ROTATION" in profile.components:
        critical.append("LOW_VOL_SECTOR_ROTATION:PIT_sector_membership_not_certified")
    if "POOL_B_RECOVERY" in profile.components:
        critical.append("POOL_B_RECOVERY:WATCH_grade_replay_and_stale_chain")

    return data_guard_status, ca_status, survivorship, pit_universe, critical


def get_metric(row: pd.Series, name: str, default: float | str = ""):
    value = row.get(name, default)
    if pd.isna(value):
        return default
    return value


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    """Render a simple GitHub-flavored markdown table without tabulate."""
    if df.empty:
        return "_No rows._"
    view = df.copy()
    if max_rows is not None:
        view = view.head(max_rows)
    cols = [str(c) for c in view.columns]
    lines = [
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join(["---"] * len(cols)) + " |",
    ]
    for _, row in view.iterrows():
        cells = []
        for col in view.columns:
            value = row[col]
            if pd.isna(value):
                value = ""
            text = str(value).replace("|", "\\|").replace("\n", " ")
            cells.append(text)
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def build_summary() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, str]:
    summary = read_csv(SUMMARY_PATH)
    cost = read_csv(COST_PATH)
    guard_by_engine = read_csv(GUARD_ENGINE_PATH)
    promotion = read_csv(GUARD_PROMOTION_PATH)
    checklist = read_csv(GUARD_CHECKLIST_PATH)
    freshness = read_csv(FRESHNESS_PATH)

    if summary.empty:
        raise FileNotFoundError(f"Missing required v0.8 summary: {SUMMARY_PATH}")

    global_guard_status = "UNKNOWN"
    global_blockers = ""
    if not promotion.empty:
        global_guard_status = str(promotion.iloc[0].get("guard_status", "UNKNOWN"))
        global_blockers = str(promotion.iloc[0].get("critical_blockers", ""))

    summary_rows = []
    blocker_rows = []

    for variant in TARGET_VARIANTS:
        profile = PROFILES[variant]
        match = summary[summary["variant"] == variant]
        if match.empty:
            base = pd.Series({"variant": variant})
        else:
            base = match.iloc[0]

        cost_match = cost[cost["variant"] == variant] if not cost.empty else pd.DataFrame()
        cost_status = "UNKNOWN"
        cost_adjusted_return = ""
        cost_adjusted_dd = ""
        if not cost_match.empty:
            cost_status = str(cost_match.iloc[0].get("data_quality", "APPROX"))
            cost_adjusted_return = round(float(cost_match.iloc[0].get("cost_adjusted_return_pct", 0.0)), 2)
            cost_adjusted_dd = round(float(cost_match.iloc[0].get("cost_adjusted_max_drawdown_pct", 0.0)), 2)

        freshness_status, freshness_reasons = classify_freshness(profile, freshness)
        (
            data_guard_status,
            corporate_action_status,
            survivorship_bias_status,
            pit_universe_status,
            component_blockers,
        ) = classify_variant_guard(profile, guard_by_engine)

        pit_sector_status = "FAIL" if "LOW_VOL_SECTOR_ROTATION" in profile.components else "not_applicable"
        if "POOL_B_RECOVERY" in profile.components:
            pit_sector_status = "WARN" if pit_sector_status == "not_applicable" else pit_sector_status

        blockers = []
        blockers.extend(component_blockers)
        blockers.extend(freshness_reasons)
        if global_guard_status != "PASS":
            blockers.append(f"FULL_SYSTEM_V0_8:{global_guard_status}_global_guard")
        if global_blockers and global_blockers.lower() != "nan":
            blockers.append(f"global:{global_blockers}")
        if corporate_action_status != "PASS":
            blockers.append("corporate_action_verification_incomplete")
        if survivorship_bias_status != "PASS":
            blockers.append("survivorship_or_current_universe_bias_not_cleared")
        if pit_universe_status != "PASS":
            blockers.append("PIT_universe_not_cleared")
        if pit_sector_status == "FAIL":
            blockers.append("PIT_sector_status_FAIL")

        uses_lowvol = "LOW_VOL_SECTOR_ROTATION" in profile.components
        uses_poolb = "POOL_B_RECOVERY" in profile.components
        is_benchmark = variant in {"NIFTY_BUY_HOLD", "GOLD_BUY_HOLD", "DEFENSIVE_SLEEVE_ONLY"}
        if freshness_status not in {"PASS", "FRESH"}:
            blockers.append(NOT_PROMOTABLE_DUE_TO_STALE_DATA)

        research_baseline_eligible = not is_benchmark and data_guard_status != "FAIL"
        if variant == "V0_8_CORE_PLUS_LOWVOL_5":
            research_baseline_eligible = True
            recommended_role = "CURRENT_RESEARCH_BASELINE"
        elif variant == "V0_8_SIMPLE_CORE":
            recommended_role = "CLEANER_PROMOTION_CANDIDATE"
        elif variant == "POOL_A_HMM_TRAIN_EXPANDING_SOFT":
            recommended_role = "WATCH_SATELLITE"
        elif variant == "POOL_A_HMM_TRAIN_EXPANDING_STRICT":
            recommended_role = "RESEARCH_ONLY"
        elif variant == "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10":
            recommended_role = "RESEARCH_ONLY"
        elif variant == "OLD_POOL_A_FREE_RUN":
            recommended_role = "RESEARCH_ONLY"
        elif is_benchmark:
            recommended_role = "RESEARCH_ONLY"
        else:
            recommended_role = "RESEARCH_ONLY"

        paper_shadow_candidate = variant == "V0_8_SIMPLE_CORE"
        if uses_lowvol or uses_poolb or is_benchmark:
            paper_shadow_candidate = False
        if data_guard_status == "FAIL":
            paper_shadow_candidate = False

        if uses_lowvol and variant != "V0_8_CORE_PLUS_LOWVOL_5":
            recommended_role = "REJECT_FOR_PROMOTION"
        if uses_lowvol and variant == "V0_8_CORE_PLUS_LOWVOL_5":
            paper_shadow_candidate = False

        if freshness_status not in {"PASS", "FRESH"}:
            paper_shadow_candidate = False

        blocker_count = len(dict.fromkeys(blockers))

        summary_rows.append(
            {
                "variant": variant,
                "components": ";".join(profile.components),
                "raw_return_pct": get_metric(base, "total_return_pct"),
                "raw_max_drawdown_pct": get_metric(base, "max_drawdown_pct"),
                "return_drawdown_score": get_metric(base, "return_drawdown_score"),
                "cost_adjusted_return_pct": cost_adjusted_return,
                "cost_adjusted_max_drawdown_pct": cost_adjusted_dd,
                "research_baseline_eligible": yes_no(bool(research_baseline_eligible)),
                "paper_shadow_candidate": yes_no(bool(paper_shadow_candidate)),
                "data_guard_status": data_guard_status,
                "freshness_status": freshness_status,
                "cost_status": cost_status,
                "corporate_action_status": corporate_action_status,
                "survivorship_bias_status": survivorship_bias_status,
                "PIT_universe_status": pit_universe_status,
                "PIT_sector_status": pit_sector_status,
                "blocker_count": blocker_count,
                "recommended_role": recommended_role,
            }
        )

        for blocker in dict.fromkeys(blockers):
            priority = "P0"
            if "LOW_VOL" in blocker or "PIT_sector" in blocker:
                priority = "P0_FOR_LOW_VOL_PROMOTION"
            elif "POOL_B" in blocker:
                priority = "P1_FOR_CORE_ROUTER"
            elif is_benchmark:
                priority = "P0_BENCHMARK_AUDIT"
            blocker_rows.append(
                {
                    "variant": variant,
                    "component_scope": ";".join(profile.components),
                    "blocker": blocker,
                    "priority": priority,
                    "blocks_research_baseline": "no" if variant == "V0_8_CORE_PLUS_LOWVOL_5" else "partial",
                    "blocks_paper_shadow": "yes",
                    "required_fix": required_fix_for_blocker(blocker),
                }
            )

    summary_df = pd.DataFrame(summary_rows)
    blockers_df = pd.DataFrame(blocker_rows)

    clean_variants = [
        "V0_8_SIMPLE_CORE",
        "POOL_A_HMM_TRAIN_EXPANDING_SOFT",
        "POOL_A_HMM_TRAIN_EXPANDING_STRICT",
        "V0_8_CORE_PLUS_LOWVOL_5",
        "FULL_SYSTEM_V0_7_HMM_STRICT_SCALER_CAP_10",
    ]
    clean_df = summary_df[summary_df["variant"].isin(clean_variants)].copy()
    clean_df["promotion_cleanliness_rank"] = clean_df.apply(cleanliness_rank, axis=1)
    clean_df = clean_df.sort_values(["promotion_cleanliness_rank", "raw_return_pct"], ascending=[True, False])

    report = build_report(summary_df, blockers_df, clean_df, checklist, promotion)
    return summary_df, blockers_df, clean_df, report


def cleanliness_rank(row: pd.Series) -> int:
    if row["variant"] == "V0_8_SIMPLE_CORE":
        return 1
    if row["variant"] == "POOL_A_HMM_TRAIN_EXPANDING_SOFT":
        return 2
    if row["variant"] == "POOL_A_HMM_TRAIN_EXPANDING_STRICT":
        return 3
    if row["variant"] == "V0_8_CORE_PLUS_LOWVOL_5":
        return 4
    return 5


def required_fix_for_blocker(blocker: str) -> str:
    text = blocker.lower()
    if text.startswith("global:"):
        return "Refresh stale chains, verify corporate actions, document dividends, add PIT evidence, and clear manual review queue."
    if "pit_sector" in text or "sector" in text:
        return "Certify point-in-time sector membership/constituents or keep Low-Vol out of promotion path."
    if "fresh" in text or "stale" in text:
        return "Refresh stale input chains and rerun research_data_freshness_rollout.py."
    if "pool_b" in text:
        return "Complete Pool B production-certification and clear stale/research-grade blockers."
    if "corporate" in text or "split" in text:
        return "Verify adjusted OHLCV against split/corporate-action events and clear manual review queue."
    if "dividend" in text:
        return "Document adjusted-close dividend proxy or implement explicit dividend cashflow treatment."
    if "survivorship" in text or "universe" in text:
        return "Add PIT universe/delisted-symbol evidence or keep survivorship bias as promotion blocker."
    return "Review and close this blocker before paper-shadow promotion."


def build_report(
    summary_df: pd.DataFrame,
    blockers_df: pd.DataFrame,
    clean_df: pd.DataFrame,
    checklist: pd.DataFrame,
    promotion: pd.DataFrame,
) -> str:
    research = summary_df[summary_df["recommended_role"] == "CURRENT_RESEARCH_BASELINE"].iloc[0]
    cleaner = summary_df[summary_df["recommended_role"] == "CLEANER_PROMOTION_CANDIDATE"].iloc[0]
    lowvol = summary_df[summary_df["variant"] == "V0_8_CORE_PLUS_LOWVOL_5"].iloc[0]

    global_verdict = "UNKNOWN"
    global_blockers = ""
    if not promotion.empty:
        global_verdict = str(promotion.iloc[0].get("guard_status", "UNKNOWN"))
        global_blockers = str(promotion.iloc[0].get("critical_blockers", ""))

    lines = [
        "# Full System v0.8 Promotion Path Audit",
        "",
        "Research/audit only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify live Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## Executive Verdict",
        f"Current research baseline: **{research['variant']}** with raw return **{research['raw_return_pct']}%**, max DD **{research['raw_max_drawdown_pct']}%**, and cost-adjusted return **{research['cost_adjusted_return_pct']}%**.",
        f"Cleaner promotion-path candidate: **{cleaner['variant']}** with raw return **{cleaner['raw_return_pct']}%**, max DD **{cleaner['raw_max_drawdown_pct']}%**, and cost-adjusted return **{cleaner['cost_adjusted_return_pct']}%**.",
        f"Global v0.8 data-guard status remains **{global_verdict}**. No variant is auto-promoted.",
        "",
        "## Why This Split Exists",
        "`V0_8_CORE_PLUS_LOWVOL_5` is the strongest research result, but it includes Low-Vol Sector Rotation. The corporate-action/data-guard checklist currently marks Low-Vol as `FAIL` because point-in-time sector membership and data-bias evidence are unresolved. That makes it valid to keep in research, but not clean enough for the paper-shadow path.",
        "",
        "`V0_8_SIMPLE_CORE` removes Low-Vol and Pool B from the promotion path. It still has global WARN blockers, but avoids the explicit Low-Vol PIT-sector FAIL. That makes it the cleaner candidate to harden first.",
        "",
        "## Variant Classification",
        markdown_table(summary_df),
        "",
        "## Clean Candidate Comparison",
        markdown_table(clean_df),
        "",
        "## Low-Vol Decision",
        f"Low-Vol 5% remains worth keeping in research because it lifted v0.8 by about **9.23 percentage points** versus the simple core and did not materially worsen drawdown in the v0.8 sanity audit. It should be removed from the paper-shadow promotion path until PIT sector membership, survivorship/current-universe bias, and corporate-action evidence are cleared.",
        "",
        "## Paper-Shadow Blockers",
        "The largest blockers are:",
        "",
        "- Freshness WARN/STALENESS in the Pool B/full-system/benchmark chain.",
        "- Incomplete adjusted-price and corporate-action verification.",
        "- Explicit dividend cash handling is not proven.",
        "- Survivorship/current-universe bias remains possible.",
        "- Point-in-time universe evidence is incomplete.",
        "- Low-Vol point-in-time sector membership is a FAIL for promotion.",
        "",
        f"Global blocker text from the data-guard summary: {global_blockers}",
        "",
        "## Blocker Table",
        markdown_table(blockers_df),
        "",
        "## Answers",
        "",
        "1. Current research baseline: `V0_8_CORE_PLUS_LOWVOL_5`.",
        "2. Cleaner paper-shadow candidate: `V0_8_SIMPLE_CORE`, but only after guard blockers are fixed.",
        "3. Low-Vol is worth keeping in research because the incremental return is measurable, but it must stay out of promotion until PIT sector evidence is available.",
        "4. Low-Vol should be removed from the promotion path for now.",
        "5. Exact blockers are listed in `full_system_v0_8_promotion_blockers.csv`.",
        "6. Next engineering task: refresh the v0.8 input chain, rerun freshness, then certify PIT sector/universe and adjusted OHLCV handling for the simple-core promotion candidate.",
        "",
        "## Source Notes",
        f"- v0.8 summary: `{SUMMARY_PATH.relative_to(ROOT)}`",
        f"- v0.8 cost summary: `{COST_PATH.relative_to(ROOT)}`",
        f"- data guard by engine: `{GUARD_ENGINE_PATH.relative_to(ROOT)}`",
        f"- freshness guard: `{FRESHNESS_PATH.relative_to(ROOT)}`",
        "",
        "## No-Production-Mutation Disclaimer",
        "This audit writes only documentation and research/report outputs. It does not modify live trading, broker/execution code, Pool A/Pool B execution, production JSON state, or `approved_universe.json`.",
    ]
    return "\n".join(lines) + "\n"


def write_doc(summary_df: pd.DataFrame, blockers_df: pd.DataFrame) -> None:
    research = summary_df[summary_df["recommended_role"] == "CURRENT_RESEARCH_BASELINE"].iloc[0]
    cleaner = summary_df[summary_df["recommended_role"] == "CLEANER_PROMOTION_CANDIDATE"].iloc[0]
    content = f"""# v0.8 Promotion Path Audit

Documentation/audit only. This dossier separates the growth-oriented research baseline from the cleaner paper-shadow promotion candidate.

## Current Decision

- Current research baseline: `{research['variant']}`.
- Cleaner promotion-path candidate: `{cleaner['variant']}`.
- No variant is approved for paper-shadow promotion yet.

## Why the Research Baseline Differs from the Promotion Candidate

`V0_8_CORE_PLUS_LOWVOL_5` has the best v0.8 research result, but Low-Vol Sector Rotation currently fails the Corporate Action/Data Guard checklist because point-in-time sector membership and data-bias evidence are unresolved.

`V0_8_SIMPLE_CORE` keeps the Old Pool A Champion, HMM train-expanding scaler, and Defensive Sleeve while excluding Low-Vol and Pool B. It is therefore the cleaner candidate to harden first, although it remains blocked by global freshness, corporate-action, dividend, survivorship, and point-in-time universe warnings.

## Promotion Rule

- Research baseline can tolerate documented WARN/FAIL satellite evidence if clearly disclosed.
- Paper-shadow promotion cannot include a FAIL component.
- Low-Vol stays research-only or WATCH until PIT sector evidence is certified.
- Pool B stays outside the v0.8 core promotion path until its research-grade replay and freshness blockers clear.

## Required Fixes Before Paper-Shadow

- Refresh stale full-system/Pool B/benchmark input chains.
- Rerun Data Freshness Guard.
- Verify adjusted OHLCV around corporate-action events and clear manual review queue.
- Document or implement dividend cashflow handling.
- Add point-in-time universe evidence.
- Certify Low-Vol point-in-time sector membership before it returns to the promotion path.

## Generated Evidence

Run:

```powershell
python research/v0_8_promotion_path_audit.py
```

Outputs:

- `reports/full_system_replay/full_system_v0_8_promotion_path_summary.csv`
- `reports/full_system_replay/full_system_v0_8_promotion_blockers.csv`
- `reports/full_system_replay/full_system_v0_8_clean_candidate_comparison.csv`
- `reports/full_system_replay/full_system_v0_8_promotion_path_report.md`

No live trading, broker calls, production JSON mutation, Pool A/Pool B execution changes, or `approved_universe.json` edits are permitted.
"""
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(content, encoding="utf-8")


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    summary_df, blockers_df, clean_df, report = build_summary()
    summary_df.to_csv(OUT_SUMMARY, index=False)
    blockers_df.to_csv(OUT_BLOCKERS, index=False)
    clean_df.to_csv(OUT_CLEAN, index=False)
    OUT_REPORT.write_text(report, encoding="utf-8")
    write_doc(summary_df, blockers_df)
    print(f"Wrote {OUT_SUMMARY.relative_to(ROOT)}")
    print(f"Wrote {OUT_BLOCKERS.relative_to(ROOT)}")
    print(f"Wrote {OUT_CLEAN.relative_to(ROOT)}")
    print(f"Wrote {OUT_REPORT.relative_to(ROOT)}")
    print(f"Wrote {DOC_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
