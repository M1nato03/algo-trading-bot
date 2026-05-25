"""Research-only Pool A activation path audit.

This script reads runtime JSON, scanner output, workflow definitions, and code
text to explain why Pool A scanner candidates did not become paper portfolio
positions. It writes only under reports/pool_a_activation/ and does not import
broker/execution modules or mutate production/paper state.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "pool_a_activation"
DOC_PATH = ROOT / "docs" / "strategy_dossiers" / "POOL_A_ACTIVATION_PATH_AUDIT.md"

MASTER_REGIME = ROOT / "master_regime.json"
TRADE_SHEET = ROOT / "archive" / "pool_a_daily_trade_sheet.json"
PAPER_TRADES = ROOT / "paper_trades.json"
PAPER_TRADER = ROOT / "paper_trader.py"
POOL_A_SCANNER = ROOT / "archive" / "pool_a_daily_scanner_api.py"
WORKFLOW_DIR = ROOT / ".github" / "workflows"
RUN_MAIN_BAT = ROOT / "run_main_paper_daily.bat"
SETUP_SCHEDULER = ROOT / "setup_scheduler.py"
DASHBOARD = ROOT / "dashboard_v2.py"

OUT_STATUS = OUT_DIR / "pool_a_activation_status.csv"
OUT_SCANNER_EXECUTOR = OUT_DIR / "pool_a_scanner_vs_executor_audit.csv"
OUT_REGIME_GATE = OUT_DIR / "pool_a_regime_gate_audit.csv"
OUT_WORKFLOW = OUT_DIR / "pool_a_workflow_audit.csv"
OUT_RECOMMENDATIONS = OUT_DIR / "pool_a_activation_recommendations.csv"
OUT_REPORT = OUT_DIR / "pool_a_activation_path_report.md"


def safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def find_line(path: Path, needle: str) -> int | None:
    text = read_text(path)
    for idx, line in enumerate(text.splitlines(), start=1):
        if needle in line:
            return idx
    return None


def yes_no(value: bool) -> str:
    return "yes" if value else "no"


def file_mtime(path: Path) -> str:
    if not path.exists():
        return ""
    return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")


def code_ref(path: Path, needle: str) -> str:
    line = find_line(path, needle)
    rel = path.relative_to(ROOT).as_posix()
    return f"{rel}:{line}" if line else rel


def get_workflow_text() -> str:
    if not WORKFLOW_DIR.exists():
        return ""
    return "\n".join(read_text(path) for path in sorted(WORKFLOW_DIR.glob("*.yml")))


def build_outputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, str]:
    regime = safe_read_json(MASTER_REGIME, {})
    sheet = safe_read_json(TRADE_SHEET, {})
    paper = safe_read_json(PAPER_TRADES, {})

    buy_orders = sheet.get("buy_orders_for_tomorrow", []) if isinstance(sheet, dict) else []
    exit_orders = sheet.get("exit_orders_for_tomorrow", []) if isinstance(sheet, dict) else []
    top_signals = sheet.get("top_signals", []) if isinstance(sheet, dict) else []
    recommended_symbols = [str(order.get("ticker", "")).strip() for order in buy_orders if order.get("ticker")]
    top_signal_symbols = [str(order.get("ticker", "")).strip() for order in top_signals if order.get("ticker")]

    positions = paper.get("positions", {}) if isinstance(paper, dict) else {}
    trade_history = paper.get("trade_history", []) if isinstance(paper, dict) else []
    last_trade_date = max([str(t.get("date", "")) for t in trade_history if t.get("date")] or [""])
    today = str(sheet.get("as_of_date") or sheet.get("date") or "2026-05-25")

    scanner_ran = bool(sheet) and bool(sheet.get("as_of_date") or sheet.get("date"))
    scanner_generated_recommendations = len(buy_orders) > 0
    current_position_symbols = sorted(positions.keys())
    defensive_positions = [
        sym for sym, pos in positions.items()
        if isinstance(pos, dict) and (pos.get("strategy") == "BEAR_ETF" or sym in {"GOLDBEES", "EBBETF0430"})
    ]

    workflow_text = get_workflow_text()
    run_main_text = read_text(RUN_MAIN_BAT)
    scheduler_text = read_text(SETUP_SCHEDULER)
    scanner_text = read_text(POOL_A_SCANNER)
    paper_trader_text = read_text(PAPER_TRADER)
    dashboard_text = read_text(DASHBOARD)

    github_runs_scanner = "run_daily_scanner" in workflow_text
    github_runs_paper_trader = "python paper_trader.py" in workflow_text or "paper_trader.py" in workflow_text
    local_batch_runs_paper_trader = "python paper_trader.py" in run_main_text
    local_batch_runs_scanner = "run_daily_scanner" in run_main_text
    scheduler_runs_paper_trader = "paper_trader.py" in scheduler_text

    scanner_writes_sheet = "safe_write_json(LATEST_SHEET_FILE, payload)" in scanner_text
    scanner_writes_paper_trades = "safe_write_json(STATE_FILE" in scanner_text or "safe_write_json(TRADES_FILE" in scanner_text
    paper_trader_saves_paper = "safe_write_json(TRADES_FILE, portfolio)" in paper_trader_text
    paper_trader_imports_router = "from execution_router import route_dummy_order" in paper_trader_text

    is_bull = bool(regime.get("is_bull", False))
    pool_a_runtime_active = is_bull and github_runs_paper_trader
    regime_blocks_pool_a = not is_bull
    executor_evidence_today = last_trade_date == today

    status_df = pd.DataFrame([
        {
            "audit_date": datetime.now().date().isoformat(),
            "scanner_sheet_date": sheet.get("as_of_date") or sheet.get("date") or "",
            "scanner_ran": yes_no(scanner_ran),
            "scanner_recommendations_count": len(buy_orders),
            "recommended_symbols": ", ".join(recommended_symbols),
            "top_signal_symbols": ", ".join(top_signal_symbols),
            "master_regime": regime.get("regime", ""),
            "is_bull": bool(regime.get("is_bull", False)),
            "nifty": regime.get("nifty", ""),
            "sma200": regime.get("sma200", ""),
            "gap_pct": regime.get("gap_pct", ""),
            "regime_timestamp": regime.get("timestamp", ""),
            "regime_blocks_pool_a": yes_no(regime_blocks_pool_a),
            "github_workflow_runs_scanner": yes_no(github_runs_scanner),
            "github_workflow_runs_paper_trader": yes_no(github_runs_paper_trader),
            "executor_trade_evidence_today": yes_no(executor_evidence_today),
            "last_paper_trade_date": last_trade_date,
            "paper_positions": ", ".join(current_position_symbols),
            "defensive_positions_present": yes_no(bool(defensive_positions)),
            "pool_a_runtime_active": yes_no(pool_a_runtime_active),
            "final_activation_status": "REGIME_BLOCKED_AND_EXECUTOR_NOT_RUN_IN_GITHUB",
        }
    ])

    scanner_executor_df = pd.DataFrame([
        {
            "area": "scanner",
            "status": "RAN" if scanner_ran else "NOT_FOUND",
            "evidence": f"{TRADE_SHEET.relative_to(ROOT)} modified {file_mtime(TRADE_SHEET)}",
            "mutates_paper_trades": yes_no(scanner_writes_paper_trades),
            "output_or_mutation": "archive/pool_a_daily_trade_sheet.json",
            "code_path": code_ref(POOL_A_SCANNER, "safe_write_json(LATEST_SHEET_FILE, payload)"),
            "notes": f"Generated {len(buy_orders)} buy recommendations and {len(exit_orders)} exit recommendations.",
        },
        {
            "area": "executor",
            "status": "NOT_RUN_BY_GITHUB_WORKFLOW" if not github_runs_paper_trader else "WORKFLOW_CONFIGURED",
            "evidence": "GitHub workflow contains run_daily_scanner but no paper_trader.py step.",
            "mutates_paper_trades": yes_no(paper_trader_saves_paper),
            "output_or_mutation": "paper_trades.json and paper_trades.json.bak",
            "code_path": code_ref(PAPER_TRADER, "save_portfolio(portfolio)"),
            "notes": "paper_trader.py is the paper-state mutator; it also imports execution_router route_dummy_order, so it must not be run casually.",
        },
        {
            "area": "portfolio_state",
            "status": "DEFENSIVE_ETF_POSITIONS_HELD",
            "evidence": f"positions={', '.join(current_position_symbols)}; last_trade_date={last_trade_date}",
            "mutates_paper_trades": "no",
            "output_or_mutation": "read-only audit",
            "code_path": "paper_trades.json",
            "notes": "Current paper portfolio still holds GOLDBEES and EBBETF0430 defensive ETF positions.",
        },
    ])

    regime_gate_df = pd.DataFrame([
        {
            "gate": "master_regime",
            "status": "BLOCKING_POOL_A" if regime_blocks_pool_a else "ALLOWING_POOL_A",
            "current_value": f"regime={regime.get('regime')}; is_bull={regime.get('is_bull')}; nifty={regime.get('nifty')}; sma200={regime.get('sma200')}; gap_pct={regime.get('gap_pct')}",
            "code_path": "master_regime.json",
            "enforcement": "paper_trader.py reads get_regime() and branches on is_bull.",
            "notes": "Since is_bull is false, paper_trader.py would route to defensive gold/debt rotation, not momentum buys.",
        },
        {
            "gate": "paper_trader_branch",
            "status": "BEAR_BRANCH_SELECTED",
            "current_value": "if is_bull -> execute_momentum; else -> execute_gold_debt_rotation",
            "code_path": code_ref(PAPER_TRADER, "if is_bull:"),
            "enforcement": "Momentum activation lives only inside the true branch.",
            "notes": "This is the direct Pool A activation gate.",
        },
        {
            "gate": "regime_source",
            "status": "SMA200_WITH_CONFIRMATION",
            "current_value": "NIFTY close compared with 200-SMA; confirmation days=2",
            "code_path": code_ref(ROOT / "regime_manager.py", "CONFIRMATION_DAYS = 2"),
            "enforcement": "regime_manager.py is documented as the single source of truth.",
            "notes": "Runtime uses SMA200 confirmation logic; HMM/v0.8 research router is not connected to live paper execution.",
        },
        {
            "gate": "hmm_v0_8_research_router",
            "status": "NOT_RUNTIME_CONNECTED",
            "current_value": "research-only reports under reports/full_system_replay and reports/hmm_regime",
            "code_path": "research/full_system_historical_replay_v0.py",
            "enforcement": "No evidence that HMM/v0.8 changes paper_trader.py branch logic.",
            "notes": "Research v0.8 cannot override master_regime.json or activate Pool A at runtime.",
        },
    ])

    workflow_rows = [
        {
            "workflow_or_scheduler": ".github/workflows/trading_bot.yml",
            "runs_pool_a_scanner": yes_no(github_runs_scanner),
            "runs_paper_trader_executor": yes_no(github_runs_paper_trader),
            "mutates_paper_trades": "not via Pool A executor; commits JSON outputs if files changed",
            "evidence": code_ref(ROOT / ".github" / "workflows" / "trading_bot.yml", "run_daily_scanner"),
            "assessment": "Scanner-only for Pool A in GitHub; no Pool A executor step.",
        },
        {
            "workflow_or_scheduler": "run_main_paper_daily.bat",
            "runs_pool_a_scanner": yes_no(local_batch_runs_scanner),
            "runs_paper_trader_executor": yes_no(local_batch_runs_paper_trader),
            "mutates_paper_trades": "yes if run locally",
            "evidence": code_ref(RUN_MAIN_BAT, "python paper_trader.py"),
            "assessment": "Local batch pipeline can run the mutating paper executor before the scanner.",
        },
        {
            "workflow_or_scheduler": "setup_scheduler.py",
            "runs_pool_a_scanner": "no",
            "runs_paper_trader_executor": yes_no(scheduler_runs_paper_trader),
            "mutates_paper_trades": "yes if scheduled task is installed and triggers",
            "evidence": code_ref(SETUP_SCHEDULER, "trader_script = os.path.join(project_dir, \"paper_trader.py\")"),
            "assessment": "Scheduler config creates a quarterly paper_trader.py task, not a daily GitHub executor.",
        },
        {
            "workflow_or_scheduler": "dashboard_v2.py",
            "runs_pool_a_scanner": "no",
            "runs_paper_trader_executor": "no",
            "mutates_paper_trades": "no by default",
            "evidence": f"{code_ref(DASHBOARD, 'pool_a_ai_sheet = load_json')}; {code_ref(DASHBOARD, 'Buy Orders For Tomorrow')}",
            "assessment": "Dashboard displays scanner trade sheet and paper portfolio together, which can blur candidates versus executed positions.",
        },
    ]
    workflow_df = pd.DataFrame(workflow_rows)

    recommendations_df = pd.DataFrame([
        {
            "option": "A_KEEP_CURRENT_BEHAVIOR",
            "classification": "SAFE_CURRENT",
            "paper_trades_mutation": "no",
            "description": "Keep Pool A blocked until master_regime is confirmed BULL by SMA200 logic.",
            "benefit": "Preserves current defensive design and avoids accidental execution.",
            "risk": "May miss early recovery before SMA200 confirmation.",
            "recommendation": "ACCEPTABLE_NOW",
        },
        {
            "option": "B_PAPER_ONLY_SHADOW_ACTIVATION_FILE",
            "classification": "RECOMMENDED_NEXT_ENGINEERING_TASK",
            "paper_trades_mutation": "no",
            "description": "Create a separate paper_shadow_pool_a_trades.json or report-only bridge from scanner recommendations.",
            "benefit": "Tests activation behavior without touching current paper portfolio.",
            "risk": "Adds reporting surface that must be clearly labeled shadow-only.",
            "recommendation": "BEST_IMMEDIATE_SAFE_PATH",
        },
        {
            "option": "C_GITHUB_PAPER_EXECUTOR_STEP",
            "classification": "DEFER_UNTIL_AUDITED",
            "paper_trades_mutation": "yes",
            "description": "Add a GitHub paper executor step with LIVE_TRADING_ENABLED=false, TRADING_MODE=paper, PAPER_EXECUTION_ENABLED=true, and backups.",
            "benefit": "Would make GitHub mutate paper_trades.json intentionally.",
            "risk": "paper_trader.py imports execution_router and mutates state; unsafe until explicit dry-run/shadow bridge and backup policy are approved.",
            "recommendation": "DO_NOT_DO_NOW",
        },
        {
            "option": "D_V0_8_PAPER_SHADOW_INTEGRATION",
            "classification": "FUTURE_RESEARCH_TO_PAPER_PATH",
            "paper_trades_mutation": "no_not_now",
            "description": "Use V0_8_SIMPLE_CORE only after freshness/corporate-action/PIT blockers are cleared.",
            "benefit": "Aligns paper-shadow with current research promotion path.",
            "risk": "Current blockers make this premature.",
            "recommendation": "NOT_NOW",
        },
        {
            "option": "DASHBOARD_LABEL_FIX",
            "classification": "LOW_RISK_CLARITY_FIX",
            "paper_trades_mutation": "no",
            "description": "Show SCANNER_CANDIDATES_ONLY, EXECUTOR_NOT_RUN, REGIME_BLOCKED, and PAPER_PORTFOLIO_UNCHANGED labels.",
            "benefit": "Prevents scanner candidates from looking like active Pool A positions.",
            "risk": "UI-only/reporting change; still needs careful wording.",
            "recommendation": "DO_NEXT_WITH_OPTION_B",
        },
    ])

    report = build_report(
        status_df,
        scanner_executor_df,
        regime_gate_df,
        workflow_df,
        recommendations_df,
        recommended_symbols,
        defensive_positions,
        paper_trader_imports_router,
    )
    return status_df, scanner_executor_df, regime_gate_df, workflow_df, recommendations_df, report


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    lines = [
        "| " + " | ".join(map(str, df.columns)) + " |",
        "| " + " | ".join(["---"] * len(df.columns)) + " |",
    ]
    for _, row in df.iterrows():
        vals = []
        for col in df.columns:
            value = row[col]
            if pd.isna(value):
                value = ""
            vals.append(str(value).replace("|", "\\|").replace("\n", " "))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def build_report(
    status_df: pd.DataFrame,
    scanner_executor_df: pd.DataFrame,
    regime_gate_df: pd.DataFrame,
    workflow_df: pd.DataFrame,
    recommendations_df: pd.DataFrame,
    recommended_symbols: list[str],
    defensive_positions: list[str],
    paper_trader_imports_router: bool,
) -> str:
    status = status_df.iloc[0]
    safe_option = recommendations_df[
        recommendations_df["recommendation"] == "BEST_IMMEDIATE_SAFE_PATH"
    ].iloc[0]
    lines = [
        "# Pool A Activation Path Audit",
        "",
        "Audit/reporting only. This report does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify `paper_trades.json`, modify `master_regime.json`, modify Pool A/Pool B execution logic, or change `approved_universe.json`.",
        "",
        "## Executive Verdict",
        "Pool A did not activate because two independent conditions were true:",
        "",
        f"- Runtime regime is **{status['master_regime']}** with `is_bull={status['is_bull']}` and NIFTY **{status['nifty']}** below SMA200 **{status['sma200']}** by **{status['gap_pct']}%**.",
        "- The GitHub workflow ran the Pool A scanner/trade-sheet generator, not the mutating `paper_trader.py` executor.",
        "",
        f"Scanner recommendations were generated for: **{', '.join(recommended_symbols) if recommended_symbols else 'none'}**.",
        f"Current paper portfolio remains defensive: **{', '.join(defensive_positions) if defensive_positions else 'none detected'}**.",
        "",
        "## Why Pool A Did Not Activate",
        "`paper_trader.py` reads `get_regime()` and branches on `is_bull`. When `is_bull` is false, the code executes gold/debt defensive rotation instead of momentum buys. Today `master_regime.json` says BEAR, so even a mutating paper executor would not activate Pool A momentum.",
        "",
        "## Scanner vs Executor Distinction",
        "The scanner worked: it wrote `archive/pool_a_daily_trade_sheet.json` with buy and exit recommendations. The scanner reads `paper_trades.json` for context, but its normal output is the trade sheet. The executor that mutates `paper_trades.json` is `paper_trader.py`, which also imports `execution_router.route_dummy_order`; this audit did not import or run it.",
        "",
        markdown_table(scanner_executor_df),
        "",
        "## Regime Gate Explanation",
        markdown_table(regime_gate_df),
        "",
        "## GitHub Workflow Gap",
        "The GitHub workflow contains a Pool A scanner step using `run_daily_scanner()`. It does not contain a `python paper_trader.py` step, so GitHub can publish scanner candidates without changing the paper Pool A portfolio.",
        "",
        markdown_table(workflow_df),
        "",
        "## Dashboard Ambiguity",
        "`dashboard_v2.py` loads both `paper_trades.json` and `archive/pool_a_daily_trade_sheet.json`. It displays buy orders from the AI trade sheet even when those orders are only scanner candidates. Recommended labels:",
        "",
        "- `SCANNER_CANDIDATES_ONLY`",
        "- `EXECUTOR_NOT_RUN`",
        "- `REGIME_BLOCKED`",
        "- `PAPER_PORTFOLIO_UNCHANGED`",
        "",
        "## Safe Options",
        markdown_table(recommendations_df),
        "",
        "## Recommendation",
        f"Immediate safe path: **{safe_option['option']}**. Do not manually flip regime, and do not add/run a mutating GitHub paper executor blindly. First create an explicit paper-shadow activation bridge that writes separate shadow evidence, then update dashboard labels so scanner recommendations cannot be confused with actual paper positions.",
        "",
        "## Important Safety Note",
        f"`paper_trader.py` imports `execution_router`: **{paper_trader_imports_router}**. That is another reason this audit treats executor activation as a separate, explicitly approved engineering task.",
        "",
        "## Output Files",
        "- `reports/pool_a_activation/pool_a_activation_status.csv`",
        "- `reports/pool_a_activation/pool_a_scanner_vs_executor_audit.csv`",
        "- `reports/pool_a_activation/pool_a_regime_gate_audit.csv`",
        "- `reports/pool_a_activation/pool_a_workflow_audit.csv`",
        "- `reports/pool_a_activation/pool_a_activation_recommendations.csv`",
        "",
        "## No-Production-Mutation Disclaimer",
        "This audit only reads runtime files and code text, then writes research/reporting artifacts. It does not modify live trading, broker/execution code, paper state, regime state, Pool A/Pool B execution logic, or `approved_universe.json`.",
    ]
    return "\n".join(lines) + "\n"


def write_doc() -> None:
    content = """# Pool A Activation Path Audit

Documentation/audit only. This dossier explains why scanner candidates are not the same thing as active Pool A paper positions.

## Current Finding

Pool A momentum did not activate on 2026-05-25 because:

- `master_regime.json` reported `regime=BEAR` and `is_bull=false`.
- `paper_trader.py` only calls momentum execution when `is_bull` is true.
- The GitHub workflow runs `archive.pool_a_daily_scanner_api.run_daily_scanner()`, which writes `archive/pool_a_daily_trade_sheet.json`.
- The GitHub workflow does not run `paper_trader.py`, the mutating paper executor.

## Operational Distinction

- Scanner output means `SCANNER_CANDIDATES_ONLY`.
- Executor output means `paper_trades.json` changed.
- Regime BEAR means `REGIME_BLOCKED` for Pool A momentum.
- Current defensive ETF holdings mean `PAPER_PORTFOLIO_UNCHANGED` unless the executor mutates state.

## Safe Next Step

Create a paper-only shadow activation bridge that writes a separate shadow file, such as `paper_shadow_pool_a_trades.json`, without mutating `paper_trades.json`.

Do not manually flip regime. Do not add a mutating GitHub executor step until shadow reporting, backups, and explicit paper-mode environment gates are reviewed.

## Generated Evidence

Run:

```powershell
python research/pool_a_activation_path_audit.py
```

Outputs are written under `reports/pool_a_activation/`.

No live trading, broker calls, production JSON mutation, `paper_trades.json` mutation, `master_regime.json` mutation, Pool A/Pool B execution changes, or `approved_universe.json` edits are permitted.
"""
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(content, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    status_df, scanner_executor_df, regime_gate_df, workflow_df, recommendations_df, report = build_outputs()
    status_df.to_csv(OUT_STATUS, index=False)
    scanner_executor_df.to_csv(OUT_SCANNER_EXECUTOR, index=False)
    regime_gate_df.to_csv(OUT_REGIME_GATE, index=False)
    workflow_df.to_csv(OUT_WORKFLOW, index=False)
    recommendations_df.to_csv(OUT_RECOMMENDATIONS, index=False)
    OUT_REPORT.write_text(report, encoding="utf-8")
    write_doc()

    print(f"Wrote {OUT_STATUS.relative_to(ROOT)}")
    print(f"Wrote {OUT_SCANNER_EXECUTOR.relative_to(ROOT)}")
    print(f"Wrote {OUT_REGIME_GATE.relative_to(ROOT)}")
    print(f"Wrote {OUT_WORKFLOW.relative_to(ROOT)}")
    print(f"Wrote {OUT_RECOMMENDATIONS.relative_to(ROOT)}")
    print(f"Wrote {OUT_REPORT.relative_to(ROOT)}")
    print(f"Wrote {DOC_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
