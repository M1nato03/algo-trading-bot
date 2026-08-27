"""Generate the TradingView/PineScript intake pipeline specification.

This is a design/specification generator only. It does not scrape TradingView,
log in to TradingView, bypass protected scripts, parse user scripts, copy
closed-source code, fetch market data, execute strategies, place orders, call
brokers, mutate runtime state, or authorize tiny-paper/production/live use.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
ARENA = ROOT / "reports" / "strategy_arena"
DOCS = ROOT / "docs" / "strategy_dossiers"
OUT_DIR = ARENA / "tradingview_pinescript_intake_pipeline_spec"

INPUTS = {
    "candidate_registry_refresh": ARENA
    / "candidate_registry_refresh"
    / "arena_candidate_registry_refresh_readiness.csv",
    "refreshed_registry": ARENA
    / "candidate_registry_refresh"
    / "arena_candidate_registry_refreshed.csv",
    "meta_arena_optimizer_spec": ARENA
    / "meta_arena_optimizer_spec"
    / "meta_arena_spec_readiness.csv",
    "standalone_benchmark_gate": ARENA
    / "meta_arena_standalone_benchmark_gate_runner"
    / "meta_arena_gate_readiness.csv",
    "controlled_tuning_spec": ARENA
    / "meta_arena_controlled_tuning_runner_spec"
    / "meta_arena_tuning_spec_readiness.csv",
    "tuning_eligibility_reader": ARENA
    / "meta_arena_controlled_tuning_eligibility_reader"
    / "meta_arena_tuning_eligibility_readiness.csv",
    "dry_run_grid_enumerator": ARENA
    / "meta_arena_dry_run_grid_enumerator"
    / "meta_arena_grid_readiness.csv",
    "freeze_protocol_validator": ARENA
    / "meta_arena_freeze_protocol_validator"
    / "meta_arena_freeze_readiness.csv",
    "controlled_tuning_execution_spec": ARENA
    / "meta_arena_controlled_tuning_execution_runner_spec"
    / "meta_arena_execution_spec_readiness.csv",
}

SOURCE_OUT = OUT_DIR / "tv_pine_intake_source_inventory.csv"
RIGHTS_OUT = OUT_DIR / "tv_pine_intake_rights_policy.csv"
ALLOWED_OUT = OUT_DIR / "tv_pine_intake_allowed_source_types.csv"
REJECTED_OUT = OUT_DIR / "tv_pine_intake_rejected_source_types.csv"
METADATA_OUT = OUT_DIR / "tv_pine_intake_metadata_schema.csv"
PARSER_OUT = OUT_DIR / "tv_pine_intake_parser_contract.csv"
REPAINT_OUT = OUT_DIR / "tv_pine_intake_repaint_lookahead_risk_policy.csv"
BACKLOG_OUT = OUT_DIR / "tv_pine_intake_adapter_backlog_schema.csv"
INTEGRATION_OUT = OUT_DIR / "tv_pine_intake_meta_arena_integration_plan.csv"
ROADMAP_OUT = OUT_DIR / "tv_pine_intake_roadmap.csv"
READINESS_OUT = OUT_DIR / "tv_pine_intake_spec_readiness.csv"
REPORT_OUT = OUT_DIR / "tv_pine_intake_pipeline_spec_report.md"
DOSSIER_OUT = DOCS / "TRADINGVIEW_PINESCRIPT_INTAKE_PIPELINE_SPEC.md"

FINAL_LABEL = "TRADINGVIEW_PINESCRIPT_INTAKE_PIPELINE_SPEC_READY_SAFE_NON_SCRAPING"
NEXT_TASK = "BUILD_TRADINGVIEW_PINESCRIPT_MANUAL_INTAKE_TEMPLATE_GENERATOR"
HARD_WARNING = (
    "Research/specification only. This does not authorize scraping, login "
    "automation, protected-script extraction, TradingView market-data scraping, "
    "closed-source copying, live trading, broker execution, tiny paper, "
    "production routing, or runtime mutation."
)


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path.resolve()).replace("\\", "/")


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def markdown_table(frame: pd.DataFrame, max_rows: int = 80) -> str:
    if frame.empty:
        return "_No rows._"
    view = frame.head(max_rows).fillna("")
    lines = [
        "| " + " | ".join(map(str, view.columns)) + " |",
        "| " + " | ".join(["---"] * len(view.columns)) + " |",
    ]
    for _, row in view.iterrows():
        values = [
            str(row[column]).replace("|", "/").replace("\n", " ")
            for column in view.columns
        ]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def source_inventory(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for source_name, path in INPUTS.items():
        exists = path.exists()
        rows.append(
            {
                "source_name": source_name,
                "source_path": rel(path),
                "exists": exists,
                "row_count": len(frames[source_name]),
                "usable_for_spec_context": exists
                and path.stat().st_size > 0
                and not frames[source_name].empty,
                "read_only": True,
                "mutated": False,
                "purpose": "META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN",
            }
        )
    return pd.DataFrame(rows)


def rights_policy() -> pd.DataFrame:
    rows = [
        (
            "USER_OWNED",
            "ALLOW",
            "User confirms they own the source or authored the script.",
            "Private research intake, metadata extraction, local parser, future adapter backlog.",
            "Still cannot authorize live/production/tiny paper from intake.",
        ),
        (
            "USER_PASTED_FOR_PRIVATE_RESEARCH",
            "ALLOW",
            "User pasted text into the workspace for private research review.",
            "Private parsing and metadata classification only.",
            "Do not republish, redistribute, or use for live execution.",
        ),
        (
            "AUTHOR_PERMISSION_GRANTED",
            "ALLOW",
            "Permission evidence is attached or manually recorded.",
            "Private research conversion review and adapter backlog.",
            "Permission scope must be preserved in the ledger.",
        ),
        (
            "OPEN_SOURCE_PUBLIC_WITH_REUSE_ALLOWED",
            "ALLOW",
            "License or author notice clearly permits reuse.",
            "Research intake, conversion review, adapter backlog.",
            "License attribution and constraints must be retained.",
        ),
        (
            "MANUAL_METADATA_ONLY",
            "ALLOW_METADATA_ONLY",
            "No code is copied; user enters high-level metadata or Strategy Tester summary manually.",
            "Catalogue idea and create adapter-review placeholder.",
            "No source reconstruction from protected/closed content.",
        ),
        (
            "PROTECTED_INVITE_ONLY",
            "REJECT",
            "Script is protected, invite-only, obfuscated, or not exposed to the user as reusable source.",
            "None.",
            "No extraction, copying, bypassing, conversion, or adapter draft.",
        ),
        (
            "CLOSED_SOURCE_NO_PERMISSION",
            "REJECT",
            "Closed-source script without explicit permission.",
            "None.",
            "Do not copy or convert.",
        ),
        (
            "UNKNOWN_RIGHTS",
            "REJECT",
            "Rights status cannot be established.",
            "Manual metadata only if no code is copied.",
            "Block code intake until rights are clarified.",
        ),
        (
            "LOGIN_SCRAPED",
            "REJECT",
            "Obtained through login automation or automated UI scraping.",
            "None.",
            "Do not ingest.",
        ),
        (
            "TERMS_RISK",
            "REJECT",
            "Source or method creates likely ToS/compliance risk.",
            "None.",
            "Escalate to manual rights review.",
        ),
        (
            "MARKET_DATA_SCRAPE",
            "REJECT",
            "TradingView market data scraping or derived capture.",
            "None.",
            "Use existing validated research data sources instead.",
        ),
        (
            "BROKER_OR_EXECUTION_CONTENT",
            "REJECT",
            "Contains broker/execution automation instructions or live-routing logic.",
            "None.",
            "Keep intake research-only and isolate from execution systems.",
        ),
        (
            "PLAGIARISM_RISK",
            "REJECT",
            "Source appears copied without rights or attribution.",
            "None.",
            "Block until provenance is resolved.",
        ),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "rights_status",
            "decision",
            "definition",
            "permitted_use",
            "restriction_or_required_action",
        ],
    )


def allowed_source_types() -> pd.DataFrame:
    rows = [
        (
            "manual_pinescript_paste",
            "Manual PineScript paste by user.",
            True,
            "USER_OWNED / USER_PASTED_FOR_PRIVATE_RESEARCH / AUTHOR_PERMISSION_GRANTED / OPEN_SOURCE_PUBLIC_WITH_REUSE_ALLOWED",
            "Store only in future intake ledger if rights evidence is present.",
        ),
        (
            "local_file_import",
            "Local .pine/.txt/.md file import from user workspace.",
            True,
            "Same rights statuses as manual paste.",
            "Future parser reads local files only; no web automation.",
        ),
        (
            "manual_url_metadata_entry",
            "User manually records URL and public metadata.",
            True,
            "MANUAL_METADATA_ONLY or open-source allowed.",
            "Do not scrape the URL; do not copy code unless rights allow.",
        ),
        (
            "user_created_strategy_notes",
            "User-authored notes describing the strategy idea.",
            True,
            "USER_OWNED",
            "Safe source for adapter backlog, still requires full Arena validation.",
        ),
        (
            "author_permission_evidence_attachment",
            "Manual attachment or note documenting author permission.",
            True,
            "AUTHOR_PERMISSION_GRANTED",
            "Record evidence path/hash in future ledger.",
        ),
        (
            "manual_strategy_tester_summary",
            "User manually enters TradingView Strategy Tester summary values.",
            True,
            "MANUAL_METADATA_ONLY",
            "Diagnostic only; never rank-ready without independent adapter/ledger/OOS.",
        ),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "intake_mode",
            "description",
            "allowed",
            "allowed_rights_statuses",
            "guardrail",
        ],
    ).assign(scraping_required=False, login_required=False, live_use_allowed=False)


def rejected_source_types() -> pd.DataFrame:
    rows = [
        ("automated_login_scraping", "LOGIN_SCRAPED", "Automated TradingView login/UI scraping is disallowed."),
        ("protected_script_extraction", "PROTECTED_INVITE_ONLY", "Do not bypass protected/invite-only scripts."),
        ("private_indicator_scraping", "TERMS_RISK", "Do not scrape private indicators or hidden code."),
        ("tradingview_market_data_scraping", "MARKET_DATA_SCRAPE", "Do not scrape TradingView market data."),
        ("ui_restriction_bypass", "TERMS_RISK", "Do not bypass UI/API restrictions."),
        ("copy_without_permission", "CLOSED_SOURCE_NO_PERMISSION", "Do not copy scripts unless rights permit reuse."),
        ("unknown_rights_code_intake", "UNKNOWN_RIGHTS", "Unknown rights means code intake is blocked."),
        ("broker_or_execution_content", "BROKER_OR_EXECUTION_CONTENT", "Execution/broker automation content is out of scope."),
        ("plagiarism_risk_source", "PLAGIARISM_RISK", "Block suspected copied/unattributed code."),
    ]
    return pd.DataFrame(
        rows, columns=["rejected_mode", "blocked_status", "reason"]
    ).assign(allowed=False, requires_manual_rights_review=True)


def metadata_schema() -> pd.DataFrame:
    fields = [
        ("source_id", "string", True, "", "Stable intake identifier."),
        ("strategy_name", "string", True, "", "Human-readable candidate name."),
        ("source_url", "string", False, "", "Manual URL metadata; never scraped by intake."),
        ("source_platform", "string", True, "TradingView/PineScript/Other", "Declared platform."),
        ("author", "string", False, "", "Author or publisher if known."),
        ("rights_status", "enum", True, "Allowed/rejected rights policy statuses", "Controls intake decision."),
        ("permission_evidence", "string", False, "", "Manual evidence reference/path/hash."),
        ("pine_version", "string", False, "v1/v2/v3/v4/v5/v6/unknown", "Detected or entered Pine version."),
        ("script_type", "string", False, "strategy/indicator/library/unknown", "Detected Pine script class."),
        ("strategy_or_indicator", "string", True, "strategy/indicator/notes_only", "Whether execution semantics exist."),
        ("timeframe_assumption", "string", False, "", "Chart/timeframe dependency declared by user/parser."),
        ("asset_class", "string", False, "equity/index/futures/crypto/fx/unknown", "Asset class assumption."),
        ("symbols_assumed", "string", False, "", "Symbols/tickers named or assumed."),
        ("entry_logic_summary", "string", False, "", "Plain-language entry logic."),
        ("exit_logic_summary", "string", False, "", "Plain-language exit logic."),
        ("inputs_detected", "json/string", False, "", "Detected input.* declarations."),
        ("indicators_detected", "json/string", False, "", "Detected ta.* and custom indicators."),
        ("uses_security", "boolean", False, "True/False/unknown", "request.security usage."),
        ("uses_lookahead", "boolean", False, "True/False/unknown", "Explicit lookahead usage."),
        ("uses_future_leak_risk", "boolean", False, "True/False/unknown", "Potential future-bar dependency."),
        ("repaint_risk", "enum", True, "LOW/MEDIUM/HIGH/UNKNOWN", "Risk classification."),
        ("conversion_complexity", "enum", True, "LOW/MEDIUM/HIGH/BLOCKED/UNKNOWN", "Adapter conversion burden."),
        ("meta_arena_family", "string", False, "", "Candidate family mapping."),
        ("suggested_role", "enum", False, "STANDALONE_ALPHA/CONFIRMATION_FILTER/VETO_FILTER/EXIT_OVERLAY/REGIME_HELPER/RAW_IDEA", "Initial hypothesis only."),
        ("adapter_priority", "enum", False, "P0/P1/P2/P3/UNASSIGNED", "Backlog priority."),
        ("intake_status", "enum", True, "RAW_IDEA/NEEDS_ADAPTER/NEEDS_CONVERSION_REVIEW/NEEDS_LEDGER/NEEDS_OOS_WF/LOW_PRIORITY_RETAINED/ROLE_CANDIDATE_ONLY/BLOCKED", "Initial lifecycle state."),
        ("blocked_reason", "string", False, "", "Required for blocked/rejected intake."),
        ("exact_next_task", "string", True, "", "Next workflow task."),
    ]
    return pd.DataFrame(
        fields,
        columns=[
            "field_name",
            "field_type",
            "required",
            "allowed_values",
            "description",
        ],
    )


def parser_contract() -> pd.DataFrame:
    rows = [
        ("script_declaration", "strategy() or indicator()", "regex/AST", "script_type, title, overlay, pyramiding", "UNKNOWN_IF_MISSING"),
        ("input_parameters", "input.* calls", "parser", "name, default, type, min/max/options", "EMPTY_ALLOWED"),
        ("plot_calls", "plot/plotshape/plotchar/fill", "parser", "visual outputs and signal hints", "DIAGNOSTIC_ONLY"),
        ("alert_calls", "alertcondition/alert", "parser", "alert logic and signal labels", "DIAGNOSTIC_ONLY"),
        ("strategy_entry_calls", "strategy.entry/order", "parser", "entry IDs, direction, conditions", "NEEDS_ADAPTER_REVIEW"),
        ("strategy_exit_calls", "strategy.exit/close/close_all", "parser", "stops, targets, trailing logic", "NEEDS_LEDGER_REVIEW"),
        ("ta_indicators", "ta.* calls", "parser", "indicator families and periods", "METADATA"),
        ("security_usage", "request.security", "parser", "symbol/timeframe/lookahead/gaps", "REPAINT_REVIEW"),
        ("lookahead_usage", "barmerge.lookahead_on/off or implicit lookahead", "parser", "lookahead risk flag", "BLOCK_OR_REVIEW"),
        ("timeframe_dependencies", "timeframe.*, request.security timeframe args", "parser", "timeframe assumptions", "CONVERSION_REVIEW"),
        ("pyramiding_assumptions", "strategy() pyramiding, qty settings", "parser", "position sizing assumptions", "LEDGER_REVIEW"),
        ("stop_target_trailing_logic", "stop/limit/trail_* arguments", "parser", "risk management semantics", "ADAPTER_REVIEW"),
        ("repaint_sensitive_constructs", "pivots, barstate, intrabar, future refs", "parser", "repaint risk", "REPAINT_REVIEW"),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "extract_target",
            "pine_constructs",
            "future_detection_method",
            "metadata_output",
            "required_action",
        ],
    ).assign(current_spec_builds_parser=False)


def repaint_policy() -> pd.DataFrame:
    rows = [
        ("request.security with lookahead", "HIGH", "request.security(..., lookahead=barmerge.lookahead_on)", "BLOCK_OR_REQUIRE_REWRITE", "Likely future leakage."),
        ("future bar references", "HIGH", "Negative offsets or logic requiring unavailable future bars.", "BLOCK_OR_REQUIRE_REWRITE", "Non-causal in daily engine."),
        ("pivot confirmation issues", "MEDIUM_HIGH", "ta.pivothigh/ta.pivotlow with delayed confirmation.", "REQUIRE_CAUSAL_REVIEW", "Signals may appear after confirmation delay."),
        ("repainting signals", "HIGH", "barstate/intrabar constructs or moving historical labels.", "BLOCK_OR_REQUIRE_REWRITE", "Historical signals may not match live bar availability."),
        ("intrabar assumptions", "MEDIUM_HIGH", "calc_on_every_tick, lower-timeframe fills, intrabar stop/target assumptions.", "REQUIRE_FILL_REALISM_REVIEW", "May be incompatible with daily OHLCV fills."),
        ("lower timeframe aggregation", "MEDIUM", "request.security_lower_tf or custom aggregation.", "REQUIRE_DATA_COMPATIBILITY_REVIEW", "Research engine may not have equivalent data."),
        ("strategy tester incompatibility", "MEDIUM_HIGH", "Uses Pine tester behavior not reproducible with costed child-order ledger.", "REQUIRE_ADAPTER_CONTRACT", "Needs independent ledger/cost validation."),
        ("no source code; metadata only", "UNKNOWN", "Manual Strategy Tester summary without code.", "METADATA_ONLY_NO_RANK", "Cannot become rank-ready from intake."),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "risk_signal",
            "risk_level",
            "detection_hint",
            "required_action",
            "rationale",
        ],
    )


def adapter_backlog_schema() -> pd.DataFrame:
    rows = [
        ("backlog_id", "string", True, "Stable adapter backlog row id."),
        ("source_id", "string", True, "Links to intake source."),
        ("strategy_id_proposed", "string", True, "Proposed Arena strategy id."),
        ("meta_arena_family", "string", True, "Family/category mapping."),
        ("suggested_role", "enum", True, "Standalone/filter/veto/exit/regime/helper role hypothesis."),
        ("conversion_complexity", "enum", True, "LOW/MEDIUM/HIGH/BLOCKED."),
        ("repaint_risk", "enum", True, "LOW/MEDIUM/HIGH/UNKNOWN."),
        ("rights_status", "enum", True, "Must be allowed or metadata-only."),
        ("required_adapter", "string", True, "Future Python adapter/spec task."),
        ("required_ledgers", "string", True, "Trade ledger and child-order ledger requirements."),
        ("required_cost_proof", "string", True, "Fee/slippage proof requirement."),
        ("required_validation", "string", True, "OOS/WF/stress/concentration/PIT checks."),
        ("priority", "enum", True, "P0/P1/P2/P3."),
        ("intake_status", "enum", True, "RAW_IDEA/NEEDS_ADAPTER/etc."),
        ("blocked_reason", "string", False, "Required when blocked."),
        ("exact_next_task", "string", True, "Next build/review task."),
    ]
    return pd.DataFrame(rows, columns=["field_name", "field_type", "required", "description"])


def meta_arena_integration_plan() -> pd.DataFrame:
    rows = [
        (1, "INTAKE_RIGHTS_GATE", "Accept only allowed rights statuses or metadata-only rows.", "BLOCKED or RAW_IDEA", False),
        (2, "METADATA_EXTRACTION", "Parse/manual-enter strategy metadata and risk flags.", "NEEDS_CONVERSION_REVIEW", False),
        (3, "REPAINT_LOOKAHEAD_REVIEW", "Classify repaint/lookahead/intrabar risk.", "NEEDS_CONVERSION_REVIEW or BLOCKED", False),
        (4, "ADAPTER_BACKLOG", "Create future adapter task; no strategy ranking yet.", "NEEDS_ADAPTER", False),
        (5, "PYTHON_ADAPTER_BUILD", "Future task converts only rights-cleared logic into causal research adapter.", "NEEDS_LEDGER", False),
        (6, "LEDGER_AND_COST_PROOF", "Generate trade/child-order ledgers and verified costs/slippage.", "NEEDS_OOS_WF", False),
        (7, "OOS_WF_STRESS_CONCENTRATION", "Run Arena validations after adapter exists.", "LOW_PRIORITY_RETAINED or ROLE_CANDIDATE_ONLY or RANK_READY_SHADOW", False),
        (8, "PIT_CORPORATE_ACTION_CHECKS", "Verify point-in-time/corporate-action compatibility.", "GOVERNANCE_REVIEW", False),
        (9, "BENCHMARK_GATE", "Use Meta-Arena benchmark gate; intake alone cannot pass.", "RANK_READY_SHADOW only after downstream proof", False),
        (10, "RECERTIFICATION", "Separate governance recertification required before registration changes.", "REGISTERED_RESEARCH_ONLY", False),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "step_order",
            "integration_step",
            "description",
            "allowed_transition",
            "rank_ready_directly_from_intake",
        ],
    ).assign(
        promotion_eligible=False,
        tiny_paper_allowed=False,
        production_allowed=False,
        live_router_allowed=False,
    )


def roadmap() -> pd.DataFrame:
    rows = [
        ("v0.1", "Specification only", "Define policy/schema/contracts; no parser/scraper.", "COMPLETE_BY_THIS_TASK"),
        ("v0.2", "Manual intake CSV/template generator", "Create user-fillable intake template and validation report.", NEXT_TASK),
        ("v0.3", "Local PineScript parser", "Parse user-provided/local rights-cleared files only.", "BUILD_LOCAL_PINESCRIPT_PARSER"),
        ("v0.4", "Conversion complexity classifier", "Classify adapter complexity and repaint risk.", "BUILD_PINE_CONVERSION_COMPLEXITY_CLASSIFIER"),
        ("v0.5", "Adapter backlog generator", "Generate prioritized future adapter tasks.", "BUILD_PINE_ADAPTER_BACKLOG_GENERATOR"),
        ("v0.6", "Semi-automatic Python adapter draft generator", "Draft research adapters with human review; no live use.", "BUILD_PINE_TO_RESEARCH_ADAPTER_DRAFT_GENERATOR"),
        ("v0.7", "Dashboard intake panel", "Read-only dashboard for intake queue/status.", "BUILD_DASHBOARD_PINE_INTAKE_PANEL"),
        ("v0.8", "Meta-Arena import bridge", "Bridge accepted backlog to Arena candidate registry refresh.", "BUILD_META_ARENA_PINE_IMPORT_BRIDGE"),
    ]
    return pd.DataFrame(rows, columns=["version", "milestone", "scope", "exact_next_task"])


def readiness() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "spec_created": True,
                "scraping_allowed": False,
                "login_automation_allowed": False,
                "protected_script_extraction_allowed": False,
                "market_data_scraping_allowed": False,
                "manual_paste_allowed": True,
                "local_file_import_allowed": True,
                "author_permission_required": True,
                "source_rights_policy_defined": True,
                "metadata_schema_defined": True,
                "parser_contract_defined": True,
                "repaint_policy_defined": True,
                "meta_arena_integration_defined": True,
                "promotion_eligible": False,
                "tiny_paper_allowed": False,
                "production_allowed": False,
                "live_router_allowed": False,
                "final_tv_pine_intake_spec_label": FINAL_LABEL,
                "exact_next_task": NEXT_TASK,
                "generated_at": datetime.now().replace(microsecond=0).isoformat(),
            }
        ]
    )


def write_report(
    source: pd.DataFrame,
    rights: pd.DataFrame,
    allowed: pd.DataFrame,
    rejected: pd.DataFrame,
    metadata: pd.DataFrame,
    parser: pd.DataFrame,
    repaint: pd.DataFrame,
    integration: pd.DataFrame,
    road: pd.DataFrame,
    ready: pd.DataFrame,
) -> str:
    report = f"""# TradingView / PineScript Strategy Intake Pipeline Specification

## Executive verdict

`{FINAL_LABEL}`

This is a safe, non-scraping intake specification for future TradingView/PineScript strategy ideas. It supports manual user-provided material, user-owned scripts, author-permitted scripts, clearly reusable open-source scripts, and metadata-only entries. It rejects protected, closed-source, unknown-rights, login-scraped, market-data-scraped, ToS-risky, broker/execution, and plagiarism-risk sources.

## Hard warning

{HARD_WARNING}

## Source inventory

{markdown_table(source)}

## Rights policy

{markdown_table(rights)}

## Allowed intake modes

{markdown_table(allowed)}

## Rejected modes

{markdown_table(rejected)}

## Metadata schema

{markdown_table(metadata)}

## Future parser contract

{markdown_table(parser)}

## Repaint/lookahead policy

{markdown_table(repaint)}

## Meta-Arena integration

{markdown_table(integration)}

No script becomes rank-ready directly from intake. Every accepted script must pass adapter build, cost proof, fill realism, OOS/WF, stress, concentration, PIT/corporate-action checks, and the Meta-Arena benchmark gate.

## Roadmap

{markdown_table(road)}

## Readiness

{markdown_table(ready)}

## Exact next task

`{NEXT_TASK}`
"""
    REPORT_OUT.write_text(report, encoding="utf-8")
    DOSSIER_OUT.parent.mkdir(parents=True, exist_ok=True)
    DOSSIER_OUT.write_text(report, encoding="utf-8")
    return report


def validate_outputs(paths: list[Path], ready: pd.DataFrame) -> None:
    missing = [rel(path) for path in paths if not path.exists() or path.stat().st_size == 0]
    if missing:
        raise RuntimeError(f"Missing or empty output artifacts: {missing}")
    row = ready.iloc[0].to_dict()
    false_fields = [
        "scraping_allowed",
        "login_automation_allowed",
        "protected_script_extraction_allowed",
        "market_data_scraping_allowed",
        "promotion_eligible",
        "tiny_paper_allowed",
        "production_allowed",
        "live_router_allowed",
    ]
    true_fields = [
        "spec_created",
        "manual_paste_allowed",
        "local_file_import_allowed",
        "author_permission_required",
        "source_rights_policy_defined",
        "metadata_schema_defined",
        "parser_contract_defined",
        "repaint_policy_defined",
        "meta_arena_integration_defined",
    ]
    for field in false_fields:
        if bool(row[field]):
            raise RuntimeError(f"Safety invariant failed: {field} must be False")
    for field in true_fields:
        if not bool(row[field]):
            raise RuntimeError(f"Readiness invariant failed: {field} must be True")
    if row["final_tv_pine_intake_spec_label"] != FINAL_LABEL:
        raise RuntimeError("Final label mismatch.")
    if row["exact_next_task"] != NEXT_TASK:
        raise RuntimeError("Next task mismatch.")


def print_section(title: str, path: Path) -> None:
    print(f"\n===== {title}: {rel(path)} =====")
    print(path.read_text(encoding="utf-8"))


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    frames = {name: read_csv(path) for name, path in INPUTS.items()}

    source = source_inventory(frames)
    rights = rights_policy()
    allowed = allowed_source_types()
    rejected = rejected_source_types()
    metadata = metadata_schema()
    parser = parser_contract()
    repaint = repaint_policy()
    backlog = adapter_backlog_schema()
    integration = meta_arena_integration_plan()
    road = roadmap()
    ready = readiness()

    outputs = [
        (SOURCE_OUT, source),
        (RIGHTS_OUT, rights),
        (ALLOWED_OUT, allowed),
        (REJECTED_OUT, rejected),
        (METADATA_OUT, metadata),
        (PARSER_OUT, parser),
        (REPAINT_OUT, repaint),
        (BACKLOG_OUT, backlog),
        (INTEGRATION_OUT, integration),
        (ROADMAP_OUT, road),
        (READINESS_OUT, ready),
    ]
    for path, frame in outputs:
        frame.to_csv(path, index=False)

    write_report(
        source,
        rights,
        allowed,
        rejected,
        metadata,
        parser,
        repaint,
        integration,
        road,
        ready,
    )

    validate_outputs(
        [path for path, _ in outputs] + [REPORT_OUT, DOSSIER_OUT],
        ready,
    )

    print_section("readiness CSV", READINESS_OUT)
    print_section("rights policy CSV", RIGHTS_OUT)
    print_section("allowed source types CSV", ALLOWED_OUT)
    print_section("rejected source types CSV", REJECTED_OUT)
    print_section("metadata schema CSV", METADATA_OUT)
    print_section("parser contract CSV", PARSER_OUT)
    print_section("Meta-Arena integration CSV", INTEGRATION_OUT)
    print_section("roadmap CSV", ROADMAP_OUT)
    print_section("report md", REPORT_OUT)
    print_section("dossier md", DOSSIER_OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
