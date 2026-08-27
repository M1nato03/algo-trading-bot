"""Generate the video-course intake pipeline specification.

Sibling of tradingview_pinescript_intake_pipeline_spec.py. That one governs code
arriving from TradingView; this one governs RULES arriving from a public video
course, which is a channel the PineScript spec's allowed-source list never had.

This is a design/specification generator only. It does not download video, extract
audio, run speech-to-text, store verbatim transcripts, bypass paywalls or DRM,
scrape logged-in content, republish course material, fetch market data, execute
strategies, place orders, call brokers, mutate runtime state, or authorize
tiny-paper/production/live use.

Written after building the thing it describes (GTF_DAILY_ZONE_PROXY_v1/v2), so
every clause below is a rule that was actually needed rather than one imagined in
advance.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
OUT_DIR = ARENA / "gtf_course_intake"

RIGHTS_OUT = OUT_DIR / "course_intake_rights_policy.csv"
ALLOWED_OUT = OUT_DIR / "course_intake_allowed_source_types.csv"
REJECTED_OUT = OUT_DIR / "course_intake_rejected_source_types.csv"
METADATA_OUT = OUT_DIR / "course_intake_metadata_schema.csv"
EXTRACT_OUT = OUT_DIR / "course_intake_extraction_contract.csv"
CONFAB_OUT = OUT_DIR / "course_intake_confabulation_policy.csv"
FEASIBLE_OUT = OUT_DIR / "course_intake_window_feasibility.csv"
LADDER_OUT = OUT_DIR / "course_intake_meta_arena_integration.csv"
READY_OUT = OUT_DIR / "course_intake_readiness.csv"
REPORT_OUT = OUT_DIR / "COURSE_INTAKE_PIPELINE_SPEC.md"
DOSSIER_OUT = DOCS / "GTF_COURSE_INTAKE_PIPELINE_SPEC.md"

FINAL_LABEL = "GTF_COURSE_INTAKE_PIPELINE_SPEC_READY_SAFE_NON_DOWNLOADING"
NEXT_TASK = "EXTEND_CONFABULATION_GATE_TO_DEFINITIONAL_CLAIMS_NOT_ONLY_NUMERIC"

HARD_WARNING = ("This does not authorize live trading, broker execution, tiny paper, "
                "or production routing.")


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def rights_policy() -> pd.DataFrame:
    """Extends the PineScript rights ladder with the video-specific statuses.

    The distinction that matters: reading a public URL through a first-party model
    API is metadata extraction. Downloading the file, or running ASR over it, is
    reproduction — and lands in TERMS_RISK regardless of intent.
    """
    rows = [
        ("PUBLIC_VIDEO_MODEL_READ_NO_DOWNLOAD", "ALLOW",
         "Publicly listed video read from its own URL by a first-party model API.",
         "Derived rule descriptions, paraphrased, with timestamps.",
         "No download, no stored transcript, no republication. Paraphrase only."),
        ("USER_OWNED_COURSE_NOTES", "ALLOW",
         "Notes the user wrote themselves while studying a course.",
         "Full intake as user-authored strategy notes.",
         "Still requires the same validation as any other candidate."),
        ("AUTHOR_PERMISSION_GRANTED", "ALLOW",
         "Course author has granted written permission.",
         "Whatever the permission covers, and no more.",
         "Attach the evidence reference."),
        ("MANUAL_METADATA_ONLY", "ALLOW",
         "Title, URL and topic recorded by hand; no content ingested.",
         "Backlog placement only.",
         "Cannot pin a parameter — there is no source for one."),
        ("VIDEO_DOWNLOAD_OR_ASR", "REJECT",
         "Any path that downloads the media or transcribes it locally.",
         "",
         "Maps to TERMS_RISK. The URL path exists and has no such problem."),
        ("VERBATIM_TRANSCRIPT_STORAGE", "REJECT",
         "Storing the spoken words rather than a paraphrase.",
         "",
         "Reproduction, not metadata. Paraphrase and cite a timestamp instead."),
        ("PAID_OR_DRM_COURSE", "REJECT",
         "Content behind a paywall, login, or DRM.",
         "",
         "LOGIN_SCRAPED / TERMS_RISK. Purchase does not confer redistribution."),
        ("COURSE_MATERIAL_REPUBLICATION", "REJECT",
         "Reproducing slides, charts or wording into a shipped artifact.",
         "",
         "PLAGIARISM_RISK. Rules are facts; expression is the author's."),
    ]
    return pd.DataFrame(rows, columns=[
        "rights_status", "decision", "definition", "permits", "guardrail"])


def allowed_source_types() -> pd.DataFrame:
    rows = [
        ("public_video_url_model_read",
         "A public video URL passed to the model API as a file_uri.",
         "PUBLIC_VIDEO_MODEL_READ_NO_DOWNLOAD",
         "The only automated channel. Nothing is written to disk but derived cards."),
        ("public_video_clipped_url_read",
         "The same, restricted to a time range via video_metadata offsets.",
         "PUBLIC_VIDEO_MODEL_READ_NO_DOWNLOAD",
         "Required above ~900k tokens. Timestamps must be returned to absolute time."),
        ("user_created_course_notes",
         "The user's own written notes from studying the course.",
         "USER_OWNED_COURSE_NOTES",
         "The fallback when the API channel is unavailable. Preferred by the original "
         "design, which held that a course should sharpen the human's hypotheses."),
        ("manual_url_metadata_entry",
         "Title/URL/topic recorded without ingesting content.",
         "MANUAL_METADATA_ONLY",
         "Backlog placement only."),
    ]
    return pd.DataFrame(rows, columns=[
        "allowed_mode", "definition", "rights_status", "guardrail"]).assign(allowed=True)


def rejected_source_types() -> pd.DataFrame:
    rows = [
        ("video_download", "VIDEO_DOWNLOAD_OR_ASR", "yt-dlp and friends. Not needed."),
        ("local_asr_transcription", "VIDEO_DOWNLOAD_OR_ASR",
         "Whisper over a downloaded file. Also discards the visual channel, which is "
         "where the zone drawing actually happens."),
        ("caption_endpoint_scrape", "TERMS_RISK",
         "Pulling the timedtext endpoint. Cheap, and a different rights posture."),
        ("paid_course_ingest", "PAID_OR_DRM_COURSE", "Paywalled or DRM content."),
        ("slide_or_chart_reproduction", "COURSE_MATERIAL_REPUBLICATION",
         "Do not ship the author's images or wording."),
    ]
    return pd.DataFrame(rows, columns=["rejected_mode", "blocked_status", "reason"]).assign(
        allowed=False, requires_manual_rights_review=True)


def metadata_schema() -> pd.DataFrame:
    """The PineScript 29 fields are inherited unchanged. These are the additions."""
    fields = [
        ("source_video_id", "string", True, "", "Which video the claim came from."),
        ("timestamp_start_mmss", "string", True, "MM:SS or HH:MM:SS",
         "Absolute course time. A card whose timestamp cannot be checked against the "
         "video is worth nothing."),
        ("timestamp_end_mmss", "string", True, "MM:SS or HH:MM:SS", "End of the claim."),
        ("clip_offset_s", "integer", False, "",
         "Offset applied to convert clip-relative citations back to absolute time. "
         "Recorded so the correction is auditable rather than silent."),
        ("modality", "enum", True, "SPOKEN/ON_SCREEN_TEXT/CHART_DRAWING",
         "A number read off a slide is stronger evidence than one heard once."),
        ("claim_paraphrase", "string", True, "",
         "Paraphrase, never verbatim. This is what keeps the rights posture intact."),
        ("rule_type", "enum", True,
         "DEFINITION/PARAMETER/PROCEDURE/PERFORMANCE_CLAIM/CONTEXT",
         "PERFORMANCE_CLAIM is forced whenever profitability is asserted."),
        ("codifiability", "enum", True,
         "GEOMETRIC/PARAMETRIC/DISCRETIONARY/UNTESTABLE_ON_DAILY",
         "The triage that decides what can be built."),
        ("evidence_role", "enum", True,
         "DEFINITION_ONLY/FIXTURE_ONLY/PRIOR_CLAIM_NOT_EVIDENCE/FORBIDDEN",
         "The definition-vs-evidence firewall, enforced in the schema."),
        ("daily_bar_testable", "boolean", True, "True/False", "Scope limit, per card."),
        ("contradicts_card_id", "string", False, "",
         "Courses contradict themselves. Surface it rather than averaging silently."),
        ("extraction_confidence", "enum", True, "HIGH/MEDIUM/LOW",
         "Drives which cards a human adjudicates first."),
        ("passes_agreeing", "integer", True, "",
         "How many independent extraction passes recovered this claim. Below two, "
         "nothing may be pinned."),
    ]
    return pd.DataFrame(fields, columns=[
        "field", "type", "required", "allowed_values", "notes"]).assign(
        extends="tradingview_pinescript_intake_pipeline_spec.metadata_schema")


def extraction_contract() -> pd.DataFrame:
    rows = [
        ("never_invent_a_number",
         "If no threshold is stated, numeric_params must be empty and codifiability "
         "must not be PARAMETRIC.",
         "The single worst failure mode. On GTF Ep3, 58 HIGH-confidence cards across "
         "two passes contained zero thresholds — because the course states none. That "
         "silence is the finding."),
        ("timestamp_every_claim", "Absolute MM:SS for start and end.",
         "Makes a card auditable against the video in about thirty seconds."),
        ("paraphrase_never_transcribe", "The extractor writes its own words.",
         "Rights posture, and it forces comprehension over copying."),
        ("separate_claims_from_definitions",
         "Anything asserting profitability is PERFORMANCE_CLAIM even if it also defines.",
         "Such cards are barred from setting parameter values."),
        ("prioritise_geometry",
         "Candle anatomy, the zone patterns, line placement, freshness, entry/stop/target, "
         "scoring, timeframe. Skip motivational content.",
         "Keeps output density high on a multi-hour lesson."),
        ("declare_low_confidence",
         "Uncertain readings are marked LOW rather than guessed.",
         "Low-confidence cards get reviewed; invented ones poison the pipeline."),
    ]
    return pd.DataFrame(rows, columns=["clause", "requirement", "why"])


def confabulation_policy() -> pd.DataFrame:
    """The video-course analogue of the PineScript repaint/lookahead policy.

    The risk is not repainting; it is an LLM writing a plausible rule the teacher
    never said. This project has already paid once for prose-vs-source drift: the
    PA52 docstring produced a 491-trade replica against the real 144.
    """
    rows = [
        ("single_pass_numeric_value", "HIGH", "May not be pinned. Marked FREE.",
         "A number appearing in one pass and not another is model noise."),
        ("multi_pass_agreeing_number", "LOW", "May be DOCTRINE_PINNED.",
         "Independent agreement is the only licence to pin."),
        ("definitional_claim_single_pass", "MEDIUM", "Usable, flagged for review.",
         "Definitions are recovered far more reliably than numbers."),
        ("definitional_claim_multi_pass", "LOW", "Usable as structure.",
         "GTF's proximal=body / distal=wick asymmetry was recovered by both passes "
         "with timestamps agreeing to within seconds."),
        ("number_absent_from_course", "N/A",
         "Parameter stays FREE and is set once by a stated principle, never searched.",
         "Sweeping FREE thresholds is what makes the deflated-Sharpe gate unpassable: "
         "a 1,296-config grid raises the bar from ann SR 0.99 to 2.23."),
        ("chart_example_from_the_course", "HIGH",
         "FIXTURE_ONLY at most. Never evidence.",
         "Pedagogical survivorship: the teacher shows examples that worked, and on a "
         "chart shown after the fact the 'correct' zone is the one price reversed from."),
        ("agreeing_passes_same_model_same_prompt", "NOT ELIMINATED",
         "Agreement licenses pinning but does NOT establish correctness. Contradictions "
         "between pinned claims must be resolved by a DIFFERENTLY FRAMED re-read.",
         "Two passes of one model at temperature 0 are correlated, not independent. "
         "They catch sampling noise; a systematic misreading reproduces identically and "
         "arrives looking like corroboration. Observed: both Ep6 passes returned "
         "'a base candle has a body greater than its wick' at the same timestamp, while "
         "the same episode defines an exciting candle as body >50% of range — which "
         "would make the two candle types identical and the whole geometry incoherent. "
         "The gate passed it as doctrine. Only the internal contradiction exposed it."),
        ("internally_contradictory_pinned_claims", "HIGH",
         "Neither may be used. Re-read the passage with a question phrased differently "
         "from the extraction prompt, e.g. asking which of two readings the speaker "
         "states and to quote any on-screen text.",
         "Changing the question breaks the correlation that repeating it preserves."),
    ]
    return pd.DataFrame(rows, columns=[
        "claim_kind", "confabulation_risk", "disposition", "reason"])


def window_feasibility() -> pd.DataFrame:
    """Measured, not assumed. These numbers cost nothing to obtain and save quota."""
    rows = [
        ("nominal_context", "1048576", "Advertised input limit."),
        ("practical_ceiling_unclipped", "~900000",
         "864,578 went through; 972,522 and above were rejected at generate time with "
         "400 InvalidArgument even though count_tokens reported them under the limit. "
         "The two counts disagree and the larger one decides."),
        ("count_tokens_is_free", "yes",
         "Always budget before spending. It also returns video length."),
        ("tokens_per_second_of_video", "~103",
         "So a 2.5-hour lesson is ~900k tokens and one video fills the window."),
        ("clipping_removes_the_ceiling", "yes",
         "video_metadata start_offset/end_offset. Requires the google-genai package; "
         "the older google-generativeai Part proto has no such field."),
        ("install_isolation", "required",
         "google-genai goes in a DEDICATED venv. The project venv is shared with other "
         "sessions and carries live Gemini call sites."),
        ("recommended_chunk_seconds", "2700",
         "~280k tokens. A 618k chunk still drew ServerError; reliability beats size."),
        ("chunking_is_quota_neutral", "yes",
         "The free tier charges video minutes, which chunking does not change."),
        ("clip_relative_timestamps", "must_be_corrected",
         "A clipped video appears to start at 00:00. Convert to absolute and keep the "
         "offset."),
    ]
    return pd.DataFrame(rows, columns=["property", "value", "notes"])


def meta_arena_integration_plan() -> pd.DataFrame:
    """Identical ladder to the PineScript spec. Nothing enters ranked."""
    steps = [
        (1, "RIGHTS_GATE", "BLOCKED or RAW_IDEA"),
        (2, "DOCTRINE_EXTRACTION", "RAW_IDEA"),
        (3, "CONFABULATION_GATE", "NEEDS_CONVERSION_REVIEW or BLOCKED"),
        (4, "HUMAN_SIGNED_SPEC", "NEEDS_ADAPTER"),
        (5, "FIXTURES_THEN_ENGINE", "NEEDS_LEDGER"),
        (6, "CENSUS_NO_PNL", "NEEDS_LEDGER"),
        (7, "PRE_REGISTRATION", "NEEDS_OOS_WF"),
        (8, "SINGLE_CERTIFIED_RUN", "LOW_PRIORITY_RETAINED / ROLE_CANDIDATE_ONLY / RANK_READY_SHADOW"),
        (9, "GOVERNANCE_REVIEW", "REGISTERED_RESEARCH_ONLY"),
        (10, "RECERTIFICATION", "REGISTERED_RESEARCH_ONLY"),
    ]
    return pd.DataFrame(steps, columns=["step", "stage", "resulting_status"]).assign(
        rank_ready_directly_from_intake=False, promotion_eligible=False,
        tiny_paper_allowed=False, production_allowed=False, live_router_allowed=False)


def readiness() -> pd.DataFrame:
    return pd.DataFrame([{
        "spec_created": True,
        "video_download_allowed": False,
        "asr_transcription_allowed": False,
        "verbatim_transcript_stored": False,
        "paid_or_drm_ingest_allowed": False,
        "market_data_scraping_allowed": False,
        "public_url_model_read_allowed": True,
        "clipped_url_read_allowed": True,
        "user_course_notes_allowed": True,
        "source_rights_policy_defined": True,
        "metadata_schema_defined": True,
        "extraction_contract_defined": True,
        "confabulation_policy_defined": True,
        "window_feasibility_measured": True,
        "meta_arena_integration_defined": True,
        "promotion_eligible": False,
        "tiny_paper_allowed": False,
        "production_allowed": False,
        "live_router_allowed": False,
        "final_course_intake_spec_label": FINAL_LABEL,
        "exact_next_task": NEXT_TASK,
        "generated_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }])


def validate_outputs(paths: list[Path], ready: pd.DataFrame) -> None:
    missing = [rel(p) for p in paths if not p.exists() or p.stat().st_size == 0]
    if missing:
        raise RuntimeError(f"Missing or empty output artifacts: {missing}")
    row = ready.iloc[0].to_dict()
    false_fields = ["video_download_allowed", "asr_transcription_allowed",
                    "verbatim_transcript_stored", "paid_or_drm_ingest_allowed",
                    "market_data_scraping_allowed", "promotion_eligible",
                    "tiny_paper_allowed", "production_allowed", "live_router_allowed"]
    true_fields = ["spec_created", "public_url_model_read_allowed",
                   "clipped_url_read_allowed", "user_course_notes_allowed",
                   "source_rights_policy_defined", "metadata_schema_defined",
                   "extraction_contract_defined", "confabulation_policy_defined",
                   "window_feasibility_measured", "meta_arena_integration_defined"]
    for f in false_fields:
        if bool(row[f]):
            raise RuntimeError(f"Safety invariant failed: {f} must be False")
    for f in true_fields:
        if not bool(row[f]):
            raise RuntimeError(f"Readiness invariant failed: {f} must be True")
    if row["final_course_intake_spec_label"] != FINAL_LABEL:
        raise RuntimeError("Final label mismatch.")


def md_table(df: pd.DataFrame) -> str:
    """Render markdown without pandas.to_markdown, which needs `tabulate`.

    The project venv is shared with another session and carries four live Gemini
    call sites, so adding a dependency for cosmetics is not worth the risk.
    """
    cols = [str(c) for c in df.columns]
    def cell(v):
        return "" if v is None else str(v).replace("|", "\\|").replace("\n", " ")
    out = ["| " + " | ".join(cols) + " |",
           "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(cell(r[c]) for c in df.columns) + " |")
    return "\n".join(out)


def build_report(frames: dict[str, pd.DataFrame]) -> str:
    lines = [
        "# GTF course intake pipeline specification", "",
        HARD_WARNING, "",
        "Sibling of the TradingView/PineScript intake spec, for rules arriving from a",
        "public video course. Written after building what it describes",
        "(`GTF_DAILY_ZONE_PROXY_v1`/`v2`), so every clause is one that was actually",
        "needed.", "",
        "## The two rules that carry the weight", "",
        "**Definition, never evidence.** A course may define what a valid setup *is*.",
        "It may never be evidence that the setup *works* — the teacher shows examples",
        "that worked, and on a chart shown after the fact the 'correct' zone is by",
        "construction the one price reversed from.", "",
        "**Agreement across passes, or it is not doctrine.** An LLM reading a",
        "two-hour lesson is reading a docstring, and this project already paid for",
        "prose-vs-source drift once: the PA52 docstring produced a 491-trade replica",
        "against the real 144.", "",
    ]
    for title, df in frames.items():
        lines += [f"## {title}", "", md_table(df), ""]
    lines += ["## Status", "", f"- label: `{FINAL_LABEL}`",
              f"- exact next task: `{NEXT_TASK}`", "",
              "No course-derived strategy becomes rank-ready from intake. It walks the",
              "same ladder as everything else.", ""]
    return "\n".join(lines)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    frames = {
        "Rights policy": rights_policy(),
        "Allowed source types": allowed_source_types(),
        "Rejected source types": rejected_source_types(),
        "Metadata schema (additions to the PineScript 29)": metadata_schema(),
        "Extraction contract": extraction_contract(),
        "Confabulation policy": confabulation_policy(),
        "Context-window feasibility (measured)": window_feasibility(),
        "Meta-Arena integration ladder": meta_arena_integration_plan(),
    }
    outs = [RIGHTS_OUT, ALLOWED_OUT, REJECTED_OUT, METADATA_OUT,
            EXTRACT_OUT, CONFAB_OUT, FEASIBLE_OUT, LADDER_OUT]
    for path, df in zip(outs, frames.values()):
        df.to_csv(path, index=False)

    ready = readiness()
    ready.to_csv(READY_OUT, index=False)

    report = build_report(frames)
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.write_text(report, encoding="utf-8")

    validate_outputs(outs + [READY_OUT, REPORT_OUT, DOSSIER_OUT], ready)

    print(f"{HARD_WARNING}\n")
    for p in outs + [READY_OUT, REPORT_OUT, DOSSIER_OUT]:
        print(f"  wrote {rel(p)}")
    print(f"\n  label     {FINAL_LABEL}")
    print(f"  next task {NEXT_TASK}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
