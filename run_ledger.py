"""Run ledger — every backtest result gets a verifiable record.

The 2026-08-04 audit asked a simple question: "verify the backtest result logs".
There were none. `strategy_arena_candidate_registry.csv` carries governance
status but not a single return figure, and the numbers on the dashboard
(+1004%, +743.7%, +466.0%) had been transcribed by hand out of markdown prose.

Nothing recorded which data file produced a number, over which window, on which
universe, or how many configurations were tried before that one was reported.
That is why a corrupt panel -- 231 stock splits booked as real 50-90% losses --
survived for months inside a "CERTIFIED" strategy.

This module makes a result claimable only if it is reproducible:

    from run_ledger import log_run
    log_run(strategy="PA52", data_files=["panel/px_v3.parquet"],
            window=("2021-02-01", "2025-12-31"), universe="PIT-200",
            config={"lookback": 252, "volmult": 2.0}, n_configs_tried=1,
            trades=trade_list, results={"headline_pct": 433.7},
            certificate={"passed": 5, "of": 7})

Every entry stores a SHA-256 of each input data file, so a number can be tied to
the exact bytes it came from. If the panel is rebuilt, old entries no longer
match and are flagged stale instead of silently drifting.

`n_configs_tried` is mandatory and not decorative: a Sharpe found after 200
attempts is worth far less than the same Sharpe found on the first, and the
deflated-Sharpe gate needs the count to be honest.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime
from typing import Any, Iterable

LEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports", "run_ledger.jsonl")
_HASH_CACHE: dict[tuple[str, float, int], str] = {}


def file_fingerprint(path: str) -> dict:
    """SHA-256 (cached by mtime+size) plus size, so a result can be tied to bytes."""
    if not os.path.exists(path):
        return {"path": path, "exists": False}
    st = os.stat(path)
    key = (os.path.abspath(path), st.st_mtime, st.st_size)
    digest = _HASH_CACHE.get(key)
    if digest is None:
        h = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                h.update(chunk)
        digest = h.hexdigest()
        _HASH_CACHE[key] = digest
    return {"path": path, "exists": True, "sha256": digest,
            "bytes": st.st_size, "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")}


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                             text=True, timeout=10,
                             cwd=os.path.dirname(os.path.abspath(__file__)))
        return out.stdout.strip() or None
    except Exception:
        return None


def _trade_digest(trades: Iterable[dict] | None) -> dict:
    """Summarise the trade list AND hash it, so two runs can be compared exactly."""
    if not trades:
        return {"n": 0}
    rows = list(trades)
    keys = sorted(
        f"{t.get('symbol')}|{t.get('entry_date')}|{t.get('exit_date')}|"
        f"{round(float(t.get('entry_price', 0)), 4)}" for t in rows
    )
    return {
        "n": len(rows),
        "sha256": hashlib.sha256("\n".join(keys).encode()).hexdigest(),
        "first_entry": min((str(t.get("entry_date")) for t in rows), default=None),
        "last_exit": max((str(t.get("exit_date")) for t in rows), default=None),
        "symbols": len({t.get("symbol") for t in rows}),
    }


def log_run(
    *,
    strategy: str,
    data_files: list[str],
    window: tuple[str, str],
    universe: str,
    config: dict[str, Any],
    n_configs_tried: int,
    results: dict[str, Any],
    trades: Iterable[dict] | None = None,
    certificate: dict[str, Any] | None = None,
    accounting: str = "unspecified",
    notes: str = "",
) -> dict:
    """Append one immutable run record. Returns the record."""
    if not isinstance(n_configs_tried, int) or n_configs_tried < 1:
        raise ValueError(
            "n_configs_tried must be a positive int — it is what the deflated "
            "Sharpe gate deflates by. If you genuinely ran one config, pass 1."
        )
    # The time-machine rig can re-run a strategy with a rule changed after seeing
    # what happened next. That is legitimate for understanding behaviour and
    # illegitimate as a result, so its traces carry an `integrity` stamp and
    # anything derived from a DEBUG_ONLY one is refused entry here. Without this
    # the rig would be the most persuasive way yet found to put a hindsight-fitted
    # number on the board.
    integrity = (config or {}).get("trace_integrity")
    if integrity is not None and integrity != "CERTIFIED_CONFIG":
        raise ValueError(
            f"refusing to log a run derived from a {integrity} trace "
            f"({(config or {}).get('debug_reason', 'no reason recorded')}). "
            f"The configuration was changed with knowledge of the outcome, so any "
            f"number from it is contaminated. Use the trace to understand "
            f"behaviour; take results from run_arena / qs_validate."
        )
    rec = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "strategy": strategy,
        "git": _git_commit(),
        "window": {"start": window[0], "end": window[1]},
        "universe": universe,
        "accounting": accounting,
        "config": config,
        "n_configs_tried": n_configs_tried,
        "data": [file_fingerprint(p) for p in data_files],
        "trades": _trade_digest(trades),
        "results": results,
        "certificate": certificate,
        "notes": notes,
    }
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(rec, default=str) + "\n")
    return rec


def load_ledger() -> list[dict]:
    if not os.path.exists(LEDGER):
        return []
    out = []
    with open(LEDGER, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return out


def verify(entry: dict) -> tuple[bool, list[str]]:
    """Do this entry's input files still hash to what they did at run time?"""
    problems = []
    for d in entry.get("data", []):
        if not d.get("exists"):
            problems.append(f"{d['path']}: was missing at run time")
            continue
        now = file_fingerprint(d["path"])
        if not now.get("exists"):
            problems.append(f"{d['path']}: file no longer exists")
        elif now.get("sha256") != d.get("sha256"):
            problems.append(f"{d['path']}: contents changed since the run")
    return (not problems), problems


def report() -> None:
    rows = load_ledger()
    if not rows:
        print("run ledger is empty — no backtest result has been recorded yet.")
        return
    print(f"{'WHEN':<17}{'STRATEGY':<16}{'UNIVERSE':<12}{'CFGS':>5}"
          f"{'TRADES':>7}{'HEADLINE':>11}  CERT  DATA")
    print("-" * 96)
    for r in rows:
        ok, _ = verify(r)
        cert = r.get("certificate") or {}
        c = f"{cert.get('passed','-')}/{cert.get('of','-')}" if cert else "none"
        head = r.get("results", {}).get("headline_pct")
        print(f"{r['ts'][:16]:<17}{r['strategy'][:15]:<16}{r.get('universe','')[:11]:<12}"
              f"{r.get('n_configs_tried',0):>5}{r.get('trades',{}).get('n',0):>7}"
              f"{(f'{head:.1f}%' if isinstance(head,(int,float)) else '—'):>11}"
              f"  {c:<5} {'ok' if ok else 'STALE'}")


if __name__ == "__main__":
    report()
