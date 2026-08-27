# TradingView / PineScript Strategy Intake Pipeline Specification

## Executive verdict

`TRADINGVIEW_PINESCRIPT_INTAKE_PIPELINE_SPEC_READY_SAFE_NON_SCRAPING`

This is a safe, non-scraping intake specification for future TradingView/PineScript strategy ideas. It supports manual user-provided material, user-owned scripts, author-permitted scripts, clearly reusable open-source scripts, and metadata-only entries. It rejects protected, closed-source, unknown-rights, login-scraped, market-data-scraped, ToS-risky, broker/execution, and plagiarism-risk sources.

## Hard warning

Research/specification only. This does not authorize scraping, login automation, protected-script extraction, TradingView market-data scraping, closed-source copying, live trading, broker execution, tiny paper, production routing, or runtime mutation.

## Source inventory

| source_name | source_path | exists | row_count | usable_for_spec_context | read_only | mutated | purpose |
| --- | --- | --- | --- | --- | --- | --- | --- |
| candidate_registry_refresh | reports/strategy_arena/candidate_registry_refresh/arena_candidate_registry_refresh_readiness.csv | True | 1 | True | True | False | META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN |
| refreshed_registry | reports/strategy_arena/candidate_registry_refresh/arena_candidate_registry_refreshed.csv | True | 28 | True | True | False | META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN |
| meta_arena_optimizer_spec | reports/strategy_arena/meta_arena_optimizer_spec/meta_arena_spec_readiness.csv | True | 1 | True | True | False | META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN |
| standalone_benchmark_gate | reports/strategy_arena/meta_arena_standalone_benchmark_gate_runner/meta_arena_gate_readiness.csv | True | 1 | True | True | False | META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN |
| controlled_tuning_spec | reports/strategy_arena/meta_arena_controlled_tuning_runner_spec/meta_arena_tuning_spec_readiness.csv | True | 1 | True | True | False | META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN |
| tuning_eligibility_reader | reports/strategy_arena/meta_arena_controlled_tuning_eligibility_reader/meta_arena_tuning_eligibility_readiness.csv | True | 1 | True | True | False | META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN |
| dry_run_grid_enumerator | reports/strategy_arena/meta_arena_dry_run_grid_enumerator/meta_arena_grid_readiness.csv | True | 1 | True | True | False | META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN |
| freeze_protocol_validator | reports/strategy_arena/meta_arena_freeze_protocol_validator/meta_arena_freeze_readiness.csv | True | 1 | True | True | False | META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN |
| controlled_tuning_execution_spec | reports/strategy_arena/meta_arena_controlled_tuning_execution_runner_spec/meta_arena_execution_spec_readiness.csv | True | 1 | True | True | False | META_ARENA_CONTEXT_AND_GOVERNANCE_CHAIN |

## Rights policy

| rights_status | decision | definition | permitted_use | restriction_or_required_action |
| --- | --- | --- | --- | --- |
| USER_OWNED | ALLOW | User confirms they own the source or authored the script. | Private research intake, metadata extraction, local parser, future adapter backlog. | Still cannot authorize live/production/tiny paper from intake. |
| USER_PASTED_FOR_PRIVATE_RESEARCH | ALLOW | User pasted text into the workspace for private research review. | Private parsing and metadata classification only. | Do not republish, redistribute, or use for live execution. |
| AUTHOR_PERMISSION_GRANTED | ALLOW | Permission evidence is attached or manually recorded. | Private research conversion review and adapter backlog. | Permission scope must be preserved in the ledger. |
| OPEN_SOURCE_PUBLIC_WITH_REUSE_ALLOWED | ALLOW | License or author notice clearly permits reuse. | Research intake, conversion review, adapter backlog. | License attribution and constraints must be retained. |
| MANUAL_METADATA_ONLY | ALLOW_METADATA_ONLY | No code is copied; user enters high-level metadata or Strategy Tester summary manually. | Catalogue idea and create adapter-review placeholder. | No source reconstruction from protected/closed content. |
| PROTECTED_INVITE_ONLY | REJECT | Script is protected, invite-only, obfuscated, or not exposed to the user as reusable source. | None. | No extraction, copying, bypassing, conversion, or adapter draft. |
| CLOSED_SOURCE_NO_PERMISSION | REJECT | Closed-source script without explicit permission. | None. | Do not copy or convert. |
| UNKNOWN_RIGHTS | REJECT | Rights status cannot be established. | Manual metadata only if no code is copied. | Block code intake until rights are clarified. |
| LOGIN_SCRAPED | REJECT | Obtained through login automation or automated UI scraping. | None. | Do not ingest. |
| TERMS_RISK | REJECT | Source or method creates likely ToS/compliance risk. | None. | Escalate to manual rights review. |
| MARKET_DATA_SCRAPE | REJECT | TradingView market data scraping or derived capture. | None. | Use existing validated research data sources instead. |
| BROKER_OR_EXECUTION_CONTENT | REJECT | Contains broker/execution automation instructions or live-routing logic. | None. | Keep intake research-only and isolate from execution systems. |
| PLAGIARISM_RISK | REJECT | Source appears copied without rights or attribution. | None. | Block until provenance is resolved. |

## Allowed intake modes

| intake_mode | description | allowed | allowed_rights_statuses | guardrail | scraping_required | login_required | live_use_allowed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| manual_pinescript_paste | Manual PineScript paste by user. | True | USER_OWNED / USER_PASTED_FOR_PRIVATE_RESEARCH / AUTHOR_PERMISSION_GRANTED / OPEN_SOURCE_PUBLIC_WITH_REUSE_ALLOWED | Store only in future intake ledger if rights evidence is present. | False | False | False |
| local_file_import | Local .pine/.txt/.md file import from user workspace. | True | Same rights statuses as manual paste. | Future parser reads local files only; no web automation. | False | False | False |
| manual_url_metadata_entry | User manually records URL and public metadata. | True | MANUAL_METADATA_ONLY or open-source allowed. | Do not scrape the URL; do not copy code unless rights allow. | False | False | False |
| user_created_strategy_notes | User-authored notes describing the strategy idea. | True | USER_OWNED | Safe source for adapter backlog, still requires full Arena validation. | False | False | False |
| author_permission_evidence_attachment | Manual attachment or note documenting author permission. | True | AUTHOR_PERMISSION_GRANTED | Record evidence path/hash in future ledger. | False | False | False |
| manual_strategy_tester_summary | User manually enters TradingView Strategy Tester summary values. | True | MANUAL_METADATA_ONLY | Diagnostic only; never rank-ready without independent adapter/ledger/OOS. | False | False | False |

## Rejected modes

| rejected_mode | blocked_status | reason | allowed | requires_manual_rights_review |
| --- | --- | --- | --- | --- |
| automated_login_scraping | LOGIN_SCRAPED | Automated TradingView login/UI scraping is disallowed. | False | True |
| protected_script_extraction | PROTECTED_INVITE_ONLY | Do not bypass protected/invite-only scripts. | False | True |
| private_indicator_scraping | TERMS_RISK | Do not scrape private indicators or hidden code. | False | True |
| tradingview_market_data_scraping | MARKET_DATA_SCRAPE | Do not scrape TradingView market data. | False | True |
| ui_restriction_bypass | TERMS_RISK | Do not bypass UI/API restrictions. | False | True |
| copy_without_permission | CLOSED_SOURCE_NO_PERMISSION | Do not copy scripts unless rights permit reuse. | False | True |
| unknown_rights_code_intake | UNKNOWN_RIGHTS | Unknown rights means code intake is blocked. | False | True |
| broker_or_execution_content | BROKER_OR_EXECUTION_CONTENT | Execution/broker automation content is out of scope. | False | True |
| plagiarism_risk_source | PLAGIARISM_RISK | Block suspected copied/unattributed code. | False | True |

## Metadata schema

| field_name | field_type | required | allowed_values | description |
| --- | --- | --- | --- | --- |
| source_id | string | True |  | Stable intake identifier. |
| strategy_name | string | True |  | Human-readable candidate name. |
| source_url | string | False |  | Manual URL metadata; never scraped by intake. |
| source_platform | string | True | TradingView/PineScript/Other | Declared platform. |
| author | string | False |  | Author or publisher if known. |
| rights_status | enum | True | Allowed/rejected rights policy statuses | Controls intake decision. |
| permission_evidence | string | False |  | Manual evidence reference/path/hash. |
| pine_version | string | False | v1/v2/v3/v4/v5/v6/unknown | Detected or entered Pine version. |
| script_type | string | False | strategy/indicator/library/unknown | Detected Pine script class. |
| strategy_or_indicator | string | True | strategy/indicator/notes_only | Whether execution semantics exist. |
| timeframe_assumption | string | False |  | Chart/timeframe dependency declared by user/parser. |
| asset_class | string | False | equity/index/futures/crypto/fx/unknown | Asset class assumption. |
| symbols_assumed | string | False |  | Symbols/tickers named or assumed. |
| entry_logic_summary | string | False |  | Plain-language entry logic. |
| exit_logic_summary | string | False |  | Plain-language exit logic. |
| inputs_detected | json/string | False |  | Detected input.* declarations. |
| indicators_detected | json/string | False |  | Detected ta.* and custom indicators. |
| uses_security | boolean | False | True/False/unknown | request.security usage. |
| uses_lookahead | boolean | False | True/False/unknown | Explicit lookahead usage. |
| uses_future_leak_risk | boolean | False | True/False/unknown | Potential future-bar dependency. |
| repaint_risk | enum | True | LOW/MEDIUM/HIGH/UNKNOWN | Risk classification. |
| conversion_complexity | enum | True | LOW/MEDIUM/HIGH/BLOCKED/UNKNOWN | Adapter conversion burden. |
| meta_arena_family | string | False |  | Candidate family mapping. |
| suggested_role | enum | False | STANDALONE_ALPHA/CONFIRMATION_FILTER/VETO_FILTER/EXIT_OVERLAY/REGIME_HELPER/RAW_IDEA | Initial hypothesis only. |
| adapter_priority | enum | False | P0/P1/P2/P3/UNASSIGNED | Backlog priority. |
| intake_status | enum | True | RAW_IDEA/NEEDS_ADAPTER/NEEDS_CONVERSION_REVIEW/NEEDS_LEDGER/NEEDS_OOS_WF/LOW_PRIORITY_RETAINED/ROLE_CANDIDATE_ONLY/BLOCKED | Initial lifecycle state. |
| blocked_reason | string | False |  | Required for blocked/rejected intake. |
| exact_next_task | string | True |  | Next workflow task. |

## Future parser contract

| extract_target | pine_constructs | future_detection_method | metadata_output | required_action | current_spec_builds_parser |
| --- | --- | --- | --- | --- | --- |
| script_declaration | strategy() or indicator() | regex/AST | script_type, title, overlay, pyramiding | UNKNOWN_IF_MISSING | False |
| input_parameters | input.* calls | parser | name, default, type, min/max/options | EMPTY_ALLOWED | False |
| plot_calls | plot/plotshape/plotchar/fill | parser | visual outputs and signal hints | DIAGNOSTIC_ONLY | False |
| alert_calls | alertcondition/alert | parser | alert logic and signal labels | DIAGNOSTIC_ONLY | False |
| strategy_entry_calls | strategy.entry/order | parser | entry IDs, direction, conditions | NEEDS_ADAPTER_REVIEW | False |
| strategy_exit_calls | strategy.exit/close/close_all | parser | stops, targets, trailing logic | NEEDS_LEDGER_REVIEW | False |
| ta_indicators | ta.* calls | parser | indicator families and periods | METADATA | False |
| security_usage | request.security | parser | symbol/timeframe/lookahead/gaps | REPAINT_REVIEW | False |
| lookahead_usage | barmerge.lookahead_on/off or implicit lookahead | parser | lookahead risk flag | BLOCK_OR_REVIEW | False |
| timeframe_dependencies | timeframe.*, request.security timeframe args | parser | timeframe assumptions | CONVERSION_REVIEW | False |
| pyramiding_assumptions | strategy() pyramiding, qty settings | parser | position sizing assumptions | LEDGER_REVIEW | False |
| stop_target_trailing_logic | stop/limit/trail_* arguments | parser | risk management semantics | ADAPTER_REVIEW | False |
| repaint_sensitive_constructs | pivots, barstate, intrabar, future refs | parser | repaint risk | REPAINT_REVIEW | False |

## Repaint/lookahead policy

| risk_signal | risk_level | detection_hint | required_action | rationale |
| --- | --- | --- | --- | --- |
| request.security with lookahead | HIGH | request.security(..., lookahead=barmerge.lookahead_on) | BLOCK_OR_REQUIRE_REWRITE | Likely future leakage. |
| future bar references | HIGH | Negative offsets or logic requiring unavailable future bars. | BLOCK_OR_REQUIRE_REWRITE | Non-causal in daily engine. |
| pivot confirmation issues | MEDIUM_HIGH | ta.pivothigh/ta.pivotlow with delayed confirmation. | REQUIRE_CAUSAL_REVIEW | Signals may appear after confirmation delay. |
| repainting signals | HIGH | barstate/intrabar constructs or moving historical labels. | BLOCK_OR_REQUIRE_REWRITE | Historical signals may not match live bar availability. |
| intrabar assumptions | MEDIUM_HIGH | calc_on_every_tick, lower-timeframe fills, intrabar stop/target assumptions. | REQUIRE_FILL_REALISM_REVIEW | May be incompatible with daily OHLCV fills. |
| lower timeframe aggregation | MEDIUM | request.security_lower_tf or custom aggregation. | REQUIRE_DATA_COMPATIBILITY_REVIEW | Research engine may not have equivalent data. |
| strategy tester incompatibility | MEDIUM_HIGH | Uses Pine tester behavior not reproducible with costed child-order ledger. | REQUIRE_ADAPTER_CONTRACT | Needs independent ledger/cost validation. |
| no source code; metadata only | UNKNOWN | Manual Strategy Tester summary without code. | METADATA_ONLY_NO_RANK | Cannot become rank-ready from intake. |

## Meta-Arena integration

| step_order | integration_step | description | allowed_transition | rank_ready_directly_from_intake | promotion_eligible | tiny_paper_allowed | production_allowed | live_router_allowed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | INTAKE_RIGHTS_GATE | Accept only allowed rights statuses or metadata-only rows. | BLOCKED or RAW_IDEA | False | False | False | False | False |
| 2 | METADATA_EXTRACTION | Parse/manual-enter strategy metadata and risk flags. | NEEDS_CONVERSION_REVIEW | False | False | False | False | False |
| 3 | REPAINT_LOOKAHEAD_REVIEW | Classify repaint/lookahead/intrabar risk. | NEEDS_CONVERSION_REVIEW or BLOCKED | False | False | False | False | False |
| 4 | ADAPTER_BACKLOG | Create future adapter task; no strategy ranking yet. | NEEDS_ADAPTER | False | False | False | False | False |
| 5 | PYTHON_ADAPTER_BUILD | Future task converts only rights-cleared logic into causal research adapter. | NEEDS_LEDGER | False | False | False | False | False |
| 6 | LEDGER_AND_COST_PROOF | Generate trade/child-order ledgers and verified costs/slippage. | NEEDS_OOS_WF | False | False | False | False | False |
| 7 | OOS_WF_STRESS_CONCENTRATION | Run Arena validations after adapter exists. | LOW_PRIORITY_RETAINED or ROLE_CANDIDATE_ONLY or RANK_READY_SHADOW | False | False | False | False | False |
| 8 | PIT_CORPORATE_ACTION_CHECKS | Verify point-in-time/corporate-action compatibility. | GOVERNANCE_REVIEW | False | False | False | False | False |
| 9 | BENCHMARK_GATE | Use Meta-Arena benchmark gate; intake alone cannot pass. | RANK_READY_SHADOW only after downstream proof | False | False | False | False | False |
| 10 | RECERTIFICATION | Separate governance recertification required before registration changes. | REGISTERED_RESEARCH_ONLY | False | False | False | False | False |

No script becomes rank-ready directly from intake. Every accepted script must pass adapter build, cost proof, fill realism, OOS/WF, stress, concentration, PIT/corporate-action checks, and the Meta-Arena benchmark gate.

## Roadmap

| version | milestone | scope | exact_next_task |
| --- | --- | --- | --- |
| v0.1 | Specification only | Define policy/schema/contracts; no parser/scraper. | COMPLETE_BY_THIS_TASK |
| v0.2 | Manual intake CSV/template generator | Create user-fillable intake template and validation report. | BUILD_TRADINGVIEW_PINESCRIPT_MANUAL_INTAKE_TEMPLATE_GENERATOR |
| v0.3 | Local PineScript parser | Parse user-provided/local rights-cleared files only. | BUILD_LOCAL_PINESCRIPT_PARSER |
| v0.4 | Conversion complexity classifier | Classify adapter complexity and repaint risk. | BUILD_PINE_CONVERSION_COMPLEXITY_CLASSIFIER |
| v0.5 | Adapter backlog generator | Generate prioritized future adapter tasks. | BUILD_PINE_ADAPTER_BACKLOG_GENERATOR |
| v0.6 | Semi-automatic Python adapter draft generator | Draft research adapters with human review; no live use. | BUILD_PINE_TO_RESEARCH_ADAPTER_DRAFT_GENERATOR |
| v0.7 | Dashboard intake panel | Read-only dashboard for intake queue/status. | BUILD_DASHBOARD_PINE_INTAKE_PANEL |
| v0.8 | Meta-Arena import bridge | Bridge accepted backlog to Arena candidate registry refresh. | BUILD_META_ARENA_PINE_IMPORT_BRIDGE |

## Readiness

| spec_created | scraping_allowed | login_automation_allowed | protected_script_extraction_allowed | market_data_scraping_allowed | manual_paste_allowed | local_file_import_allowed | author_permission_required | source_rights_policy_defined | metadata_schema_defined | parser_contract_defined | repaint_policy_defined | meta_arena_integration_defined | promotion_eligible | tiny_paper_allowed | production_allowed | live_router_allowed | final_tv_pine_intake_spec_label | exact_next_task | generated_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| True | False | False | False | False | True | True | True | True | True | True | True | True | False | False | False | False | TRADINGVIEW_PINESCRIPT_INTAKE_PIPELINE_SPEC_READY_SAFE_NON_SCRAPING | BUILD_TRADINGVIEW_PINESCRIPT_MANUAL_INTAKE_TEMPLATE_GENERATOR | 2026-06-24T19:54:25 |

## Exact next task

`BUILD_TRADINGVIEW_PINESCRIPT_MANUAL_INTAKE_TEMPLATE_GENERATOR`
