# GTF course intake pipeline specification

This does not authorize live trading, broker execution, tiny paper, or production routing.

Sibling of the TradingView/PineScript intake spec, for rules arriving from a
public video course. Written after building what it describes
(`GTF_DAILY_ZONE_PROXY_v1`/`v2`), so every clause is one that was actually
needed.

## The two rules that carry the weight

**Definition, never evidence.** A course may define what a valid setup *is*.
It may never be evidence that the setup *works* — the teacher shows examples
that worked, and on a chart shown after the fact the 'correct' zone is by
construction the one price reversed from.

**Agreement across passes, or it is not doctrine.** An LLM reading a
two-hour lesson is reading a docstring, and this project already paid for
prose-vs-source drift once: the PA52 docstring produced a 491-trade replica
against the real 144.

## Rights policy

| rights_status | decision | definition | permits | guardrail |
|---|---|---|---|---|
| PUBLIC_VIDEO_MODEL_READ_NO_DOWNLOAD | ALLOW | Publicly listed video read from its own URL by a first-party model API. | Derived rule descriptions, paraphrased, with timestamps. | No download, no stored transcript, no republication. Paraphrase only. |
| USER_OWNED_COURSE_NOTES | ALLOW | Notes the user wrote themselves while studying a course. | Full intake as user-authored strategy notes. | Still requires the same validation as any other candidate. |
| AUTHOR_PERMISSION_GRANTED | ALLOW | Course author has granted written permission. | Whatever the permission covers, and no more. | Attach the evidence reference. |
| MANUAL_METADATA_ONLY | ALLOW | Title, URL and topic recorded by hand; no content ingested. | Backlog placement only. | Cannot pin a parameter — there is no source for one. |
| VIDEO_DOWNLOAD_OR_ASR | REJECT | Any path that downloads the media or transcribes it locally. |  | Maps to TERMS_RISK. The URL path exists and has no such problem. |
| VERBATIM_TRANSCRIPT_STORAGE | REJECT | Storing the spoken words rather than a paraphrase. |  | Reproduction, not metadata. Paraphrase and cite a timestamp instead. |
| PAID_OR_DRM_COURSE | REJECT | Content behind a paywall, login, or DRM. |  | LOGIN_SCRAPED / TERMS_RISK. Purchase does not confer redistribution. |
| COURSE_MATERIAL_REPUBLICATION | REJECT | Reproducing slides, charts or wording into a shipped artifact. |  | PLAGIARISM_RISK. Rules are facts; expression is the author's. |

## Allowed source types

| allowed_mode | definition | rights_status | guardrail | allowed |
|---|---|---|---|---|
| public_video_url_model_read | A public video URL passed to the model API as a file_uri. | PUBLIC_VIDEO_MODEL_READ_NO_DOWNLOAD | The only automated channel. Nothing is written to disk but derived cards. | True |
| public_video_clipped_url_read | The same, restricted to a time range via video_metadata offsets. | PUBLIC_VIDEO_MODEL_READ_NO_DOWNLOAD | Required above ~900k tokens. Timestamps must be returned to absolute time. | True |
| user_created_course_notes | The user's own written notes from studying the course. | USER_OWNED_COURSE_NOTES | The fallback when the API channel is unavailable. Preferred by the original design, which held that a course should sharpen the human's hypotheses. | True |
| manual_url_metadata_entry | Title/URL/topic recorded without ingesting content. | MANUAL_METADATA_ONLY | Backlog placement only. | True |

## Rejected source types

| rejected_mode | blocked_status | reason | allowed | requires_manual_rights_review |
|---|---|---|---|---|
| video_download | VIDEO_DOWNLOAD_OR_ASR | yt-dlp and friends. Not needed. | False | True |
| local_asr_transcription | VIDEO_DOWNLOAD_OR_ASR | Whisper over a downloaded file. Also discards the visual channel, which is where the zone drawing actually happens. | False | True |
| caption_endpoint_scrape | TERMS_RISK | Pulling the timedtext endpoint. Cheap, and a different rights posture. | False | True |
| paid_course_ingest | PAID_OR_DRM_COURSE | Paywalled or DRM content. | False | True |
| slide_or_chart_reproduction | COURSE_MATERIAL_REPUBLICATION | Do not ship the author's images or wording. | False | True |

## Metadata schema (additions to the PineScript 29)

| field | type | required | allowed_values | notes | extends |
|---|---|---|---|---|---|
| source_video_id | string | True |  | Which video the claim came from. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| timestamp_start_mmss | string | True | MM:SS or HH:MM:SS | Absolute course time. A card whose timestamp cannot be checked against the video is worth nothing. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| timestamp_end_mmss | string | True | MM:SS or HH:MM:SS | End of the claim. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| clip_offset_s | integer | False |  | Offset applied to convert clip-relative citations back to absolute time. Recorded so the correction is auditable rather than silent. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| modality | enum | True | SPOKEN/ON_SCREEN_TEXT/CHART_DRAWING | A number read off a slide is stronger evidence than one heard once. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| claim_paraphrase | string | True |  | Paraphrase, never verbatim. This is what keeps the rights posture intact. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| rule_type | enum | True | DEFINITION/PARAMETER/PROCEDURE/PERFORMANCE_CLAIM/CONTEXT | PERFORMANCE_CLAIM is forced whenever profitability is asserted. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| codifiability | enum | True | GEOMETRIC/PARAMETRIC/DISCRETIONARY/UNTESTABLE_ON_DAILY | The triage that decides what can be built. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| evidence_role | enum | True | DEFINITION_ONLY/FIXTURE_ONLY/PRIOR_CLAIM_NOT_EVIDENCE/FORBIDDEN | The definition-vs-evidence firewall, enforced in the schema. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| daily_bar_testable | boolean | True | True/False | Scope limit, per card. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| contradicts_card_id | string | False |  | Courses contradict themselves. Surface it rather than averaging silently. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| extraction_confidence | enum | True | HIGH/MEDIUM/LOW | Drives which cards a human adjudicates first. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |
| passes_agreeing | integer | True |  | How many independent extraction passes recovered this claim. Below two, nothing may be pinned. | tradingview_pinescript_intake_pipeline_spec.metadata_schema |

## Extraction contract

| clause | requirement | why |
|---|---|---|
| never_invent_a_number | If no threshold is stated, numeric_params must be empty and codifiability must not be PARAMETRIC. | The single worst failure mode. On GTF Ep3, 58 HIGH-confidence cards across two passes contained zero thresholds — because the course states none. That silence is the finding. |
| timestamp_every_claim | Absolute MM:SS for start and end. | Makes a card auditable against the video in about thirty seconds. |
| paraphrase_never_transcribe | The extractor writes its own words. | Rights posture, and it forces comprehension over copying. |
| separate_claims_from_definitions | Anything asserting profitability is PERFORMANCE_CLAIM even if it also defines. | Such cards are barred from setting parameter values. |
| prioritise_geometry | Candle anatomy, the zone patterns, line placement, freshness, entry/stop/target, scoring, timeframe. Skip motivational content. | Keeps output density high on a multi-hour lesson. |
| declare_low_confidence | Uncertain readings are marked LOW rather than guessed. | Low-confidence cards get reviewed; invented ones poison the pipeline. |

## Confabulation policy

| claim_kind | confabulation_risk | disposition | reason |
|---|---|---|---|
| single_pass_numeric_value | HIGH | May not be pinned. Marked FREE. | A number appearing in one pass and not another is model noise. |
| multi_pass_agreeing_number | LOW | May be DOCTRINE_PINNED. | Independent agreement is the only licence to pin. |
| definitional_claim_single_pass | MEDIUM | Usable, flagged for review. | Definitions are recovered far more reliably than numbers. |
| definitional_claim_multi_pass | LOW | Usable as structure. | GTF's proximal=body / distal=wick asymmetry was recovered by both passes with timestamps agreeing to within seconds. |
| number_absent_from_course | N/A | Parameter stays FREE and is set once by a stated principle, never searched. | Sweeping FREE thresholds is what makes the deflated-Sharpe gate unpassable: a 1,296-config grid raises the bar from ann SR 0.99 to 2.23. |
| chart_example_from_the_course | HIGH | FIXTURE_ONLY at most. Never evidence. | Pedagogical survivorship: the teacher shows examples that worked, and on a chart shown after the fact the 'correct' zone is the one price reversed from. |

## Context-window feasibility (measured)

| property | value | notes |
|---|---|---|
| nominal_context | 1048576 | Advertised input limit. |
| practical_ceiling_unclipped | ~900000 | 864,578 went through; 972,522 and above were rejected at generate time with 400 InvalidArgument even though count_tokens reported them under the limit. The two counts disagree and the larger one decides. |
| count_tokens_is_free | yes | Always budget before spending. It also returns video length. |
| tokens_per_second_of_video | ~103 | So a 2.5-hour lesson is ~900k tokens and one video fills the window. |
| clipping_removes_the_ceiling | yes | video_metadata start_offset/end_offset. Requires the google-genai package; the older google-generativeai Part proto has no such field. |
| install_isolation | required | google-genai goes in a DEDICATED venv. The project venv is shared with other sessions and carries live Gemini call sites. |
| recommended_chunk_seconds | 2700 | ~280k tokens. A 618k chunk still drew ServerError; reliability beats size. |
| chunking_is_quota_neutral | yes | The free tier charges video minutes, which chunking does not change. |
| clip_relative_timestamps | must_be_corrected | A clipped video appears to start at 00:00. Convert to absolute and keep the offset. |

## Meta-Arena integration ladder

| step | stage | resulting_status | rank_ready_directly_from_intake | promotion_eligible | tiny_paper_allowed | production_allowed | live_router_allowed |
|---|---|---|---|---|---|---|---|
| 1 | RIGHTS_GATE | BLOCKED or RAW_IDEA | False | False | False | False | False |
| 2 | DOCTRINE_EXTRACTION | RAW_IDEA | False | False | False | False | False |
| 3 | CONFABULATION_GATE | NEEDS_CONVERSION_REVIEW or BLOCKED | False | False | False | False | False |
| 4 | HUMAN_SIGNED_SPEC | NEEDS_ADAPTER | False | False | False | False | False |
| 5 | FIXTURES_THEN_ENGINE | NEEDS_LEDGER | False | False | False | False | False |
| 6 | CENSUS_NO_PNL | NEEDS_LEDGER | False | False | False | False | False |
| 7 | PRE_REGISTRATION | NEEDS_OOS_WF | False | False | False | False | False |
| 8 | SINGLE_CERTIFIED_RUN | LOW_PRIORITY_RETAINED / ROLE_CANDIDATE_ONLY / RANK_READY_SHADOW | False | False | False | False | False |
| 9 | GOVERNANCE_REVIEW | REGISTERED_RESEARCH_ONLY | False | False | False | False | False |
| 10 | RECERTIFICATION | REGISTERED_RESEARCH_ONLY | False | False | False | False | False |

## Status

- label: `GTF_COURSE_INTAKE_PIPELINE_SPEC_READY_SAFE_NON_DOWNLOADING`
- exact next task: `EXTEND_CONFABULATION_GATE_TO_DEFINITIONAL_CLAIMS_NOT_ONLY_NUMERIC`

No course-derived strategy becomes rank-ready from intake. It walks the
same ladder as everything else.
