from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research import build_pit_universe as pit

GAP_AUDIT_PATH = pit.OUT_DIR / "old_pool_a_pit_gap_symbol_audit.csv"
TEMPLATE_PATH = pit.MANUAL_EVIDENCE_PATH

LINEAGE_REQUIRED = {"ETERNAL", "LODHA"}
IPO_LIKE = {
    "AIIL",
    "DIXON",
    "HYUNDAI",
    "INDIGO",
    "JIOFIN",
    "MAXHEALTH",
    "MAZDOCK",
    "MEDANTA",
    "PREMIERENE",
    "WAAREEENER",
}
LEGACY_INTERVAL = {"AIAENG", "APARINDS", "BLUESTARCO", "GODFRYPHLP", "NESTLEIND"}


def load_gap_audit() -> pd.DataFrame:
    if not GAP_AUDIT_PATH.exists():
        raise FileNotFoundError(f"Gap audit missing: {GAP_AUDIT_PATH}")
    return pd.read_csv(GAP_AUDIT_PATH)


def build_placeholder_rows(gap_audit: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for _, row in gap_audit.sort_values(["trade_count", "symbol"], ascending=[False, True]).iterrows():
        symbol = pit.normalize_symbol(row.get("symbol"))
        trade_count = int(row.get("trade_count", 0) or 0)
        first_date = str(row.get("first_old_pool_a_evidence_date", "") or "")
        needs_early_pdf = bool(row.get("needs_2020_2021_pdfs", False))

        if symbol in LINEAGE_REQUIRED:
            evidence_specs = [
                (
                    "SYMBOL_RENAME_LINEAGE",
                    "Lineage proof required before interval evidence is trustworthy.",
                ),
                (
                    "INDEX_MEMBERSHIP_INTERVAL",
                    "Membership interval still required after lineage is resolved.",
                ),
            ]
        elif symbol in IPO_LIKE:
            evidence_specs = [
                (
                    "IPO_INDEX_ENTRY",
                    "Need IPO/new-listing or later index-entry proof from an official source.",
                )
            ]
        elif symbol in LEGACY_INTERVAL:
            evidence_specs = [
                (
                    "INDEX_MEMBERSHIP_INTERVAL",
                    "Need official interval proof or broad-market review evidence.",
                )
            ]
        else:
            evidence_specs = [
                (
                    "INDEX_MEMBERSHIP_INTERVAL",
                    "Need manual interval evidence from an official or derived official source.",
                )
            ]

        for evidence_type, base_note in evidence_specs:
            notes = [
                base_note,
                f"Current strict PIT gap symbol. trade_count={trade_count}.",
            ]
            if first_date:
                notes.append(f"First Old Pool A evidence date={first_date}.")
            if needs_early_pdf:
                notes.append("Missing 2020/2021 broad-market PDF may help.")
            if symbol in LINEAGE_REQUIRED:
                notes.append("Both lineage and membership interval evidence are required.")
            rows.append(
                {
                    "symbol": symbol,
                    "index_name": "",
                    "membership_start": "",
                    "membership_end": "",
                    "evidence_type": evidence_type,
                    "source_name": "",
                    "source_url_or_file": "",
                    "source_date": "",
                    "source_confidence": "",
                    "notes": " ".join(notes),
                }
            )
    return pd.DataFrame(rows, columns=pit.MANUAL_EVIDENCE_COLUMNS)


def merge_with_existing(template_rows: pd.DataFrame) -> pd.DataFrame:
    if not TEMPLATE_PATH.exists():
        return template_rows
    try:
        existing = pd.read_csv(TEMPLATE_PATH).fillna("")
    except Exception:
        return template_rows
    missing_columns = [col for col in pit.MANUAL_EVIDENCE_COLUMNS if col not in existing.columns]
    if missing_columns:
        return template_rows

    existing = existing[pit.MANUAL_EVIDENCE_COLUMNS].copy()
    template_keys = set(
        zip(
            template_rows["symbol"].map(pit.normalize_symbol),
            template_rows["evidence_type"].astype(str).str.upper(),
        )
    )
    existing_keys = set(
        zip(
            existing["symbol"].map(pit.normalize_symbol),
            existing["evidence_type"].astype(str).str.upper(),
        )
    )
    missing_specs = template_keys - existing_keys
    missing_rows = template_rows[
        [
            (pit.normalize_symbol(row["symbol"]), str(row["evidence_type"]).upper()) in missing_specs
            for _, row in template_rows.iterrows()
        ]
    ]
    combined = pd.concat([existing, missing_rows], ignore_index=True)
    return combined[pit.MANUAL_EVIDENCE_COLUMNS]


def main() -> None:
    pit.MANUAL_EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    gap_audit = load_gap_audit()
    template_rows = build_placeholder_rows(gap_audit)
    final_rows = merge_with_existing(template_rows)
    final_rows.to_csv(TEMPLATE_PATH, index=False)
    unique_symbols = final_rows["symbol"].map(pit.normalize_symbol).replace("", pd.NA).dropna().nunique()
    print(
        f"Wrote manual PIT evidence template to {pit.rel(TEMPLATE_PATH)} "
        f"with {len(final_rows)} rows covering {unique_symbols} symbols."
    )


if __name__ == "__main__":
    main()
