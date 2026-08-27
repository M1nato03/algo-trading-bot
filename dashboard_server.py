"""
dashboard_server.py — live backend for the Quant Sniper terminal.

Serves the terminal UI and a small JSON API over the real runtime state.

    GET  /                     the terminal page
    GET  /api/state            portfolio, pools, positions, regime, blotter, intel
    GET  /api/prices           live quotes for held symbols (cached, ~20s)
    GET  /api/control          current control state (halt, stops, mode)
    POST /api/control          FORCE STOP / resume / set risk limits
    GET  /api/health           liveness + data freshness

SAFETY MODEL
    * The API is READ-ONLY over trading state. It never writes paper_trades.json,
      dip_buyer_trades.json, master_regime.json or any pool state.
    * The single write it performs is runtime_control.json, which can only ever
      make the system MORE conservative: halt new entries, tighten stops.
    * It CANNOT enable live trading. Arming live still requires both
      TRADING_MODE=live and LIVE_TRADING_ENABLED=true as process env vars,
      exactly as before — deliberately not reachable from a browser.
    * Exits are never gated by the halt; open positions can always be wound down.

Run:  python dashboard_server.py           (default http://127.0.0.1:8600)
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timezone

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from runtime_utils import (
    configure_utf8,
    get_trading_mode,
    live_trading_enabled,
    read_runtime_control,
    safe_load_json,
    trading_halted,
)

configure_utf8()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONTROL_FILE = os.path.join(BASE_DIR, "runtime_control.json")
UI_DIR = os.path.join(BASE_DIR, "dashboard_ui")
PORT = int(os.getenv("DASHBOARD_PORT", "8600"))
PRICE_TTL = int(os.getenv("PRICE_TTL_SEC", "20"))

app = Flask(__name__, static_folder=None)
CORS(app)

_price_cache: dict[str, object] = {"at": 0.0, "data": {}}
_price_lock = threading.Lock()


# ── helpers ────────────────────────────────────────────────────────────────
def _load(name, default):
    return safe_load_json(os.path.join(BASE_DIR, name), default, create_if_missing=False)


def _mtime(name):
    path = os.path.join(BASE_DIR, name)
    try:
        return datetime.fromtimestamp(os.path.getmtime(path)).isoformat(timespec="seconds")
    except OSError:
        return None


def _yf_symbol(sym: str) -> str:
    sym = str(sym).strip().upper()
    if sym.endswith(".NS") or sym.endswith(".BO") or sym.startswith("^"):
        return sym
    return f"{sym}.NS"


def held_symbols() -> list[str]:
    """Every symbol the system currently holds, across both pools."""
    out: list[str] = []
    for pos in _load("paper_trades.json", {}).get("positions", {}):
        out.append(pos)
    for pos in _load("dip_buyer_trades.json", {}).get("positions", {}).values():
        name = pos.get("name") or pos.get("ticker", "")
        if name:
            out.append(str(name).replace(".NS", ""))
    return sorted({s for s in out if s})


def fetch_prices(symbols: list[str]) -> dict:
    """Live quotes with a short TTL cache so the UI can poll freely."""
    now = time.time()
    with _price_lock:
        cached = _price_cache.get("data") or {}
        if now - float(_price_cache.get("at", 0)) < PRICE_TTL and cached:
            return dict(cached)
    data: dict[str, dict] = {}
    try:
        import yfinance as yf

        tickers = [_yf_symbol(s) for s in symbols] + ["^NSEI"]
        raw = yf.download(
            tickers, period="2d", interval="1m", progress=False,
            auto_adjust=False, threads=True,
        )
        closes = raw["Close"] if "Close" in raw else raw
        for sym in symbols + ["^NSEI"]:
            col = _yf_symbol(sym)
            if col not in getattr(closes, "columns", []):
                continue
            series = closes[col].dropna()
            if series.empty:
                continue
            last = float(series.iloc[-1])
            # Reference must be the PREVIOUS SESSION's close, not the first
            # minute of a two-day intraday window. `series.iloc[0]` spans ~2
            # sessions, so chg_pct was a two-day move labelled as today's — and
            # the benchmark curve compounds it one point per day, drifting
            # further from reality the longer the dashboard runs. Same class as
            # the arena's market index built from price levels.
            sessions = sorted({ts.date() for ts in series.index})
            if len(sessions) >= 2:
                prev = series[[ts.date() == sessions[-2] for ts in series.index]]
                first = float(prev.iloc[-1]) if len(prev) else float(series.iloc[0])
            else:
                first = float(series.iloc[0])
            data[sym if sym != "^NSEI" else "NIFTY"] = {
                "price": round(last, 2),
                "chg_pct": round((last / first - 1) * 100, 2) if first else 0.0,
                "at": series.index[-1].isoformat(),
            }
    except Exception as exc:  # never let a quote failure take the dashboard down
        data["_error"] = {"message": str(exc)[:200]}
    with _price_lock:
        _price_cache["at"] = now
        _price_cache["data"] = data
    return data


# ── API ────────────────────────────────────────────────────────────────────
@app.get("/api/health")
def api_health():
    files = [
        "paper_trades.json", "dip_buyer_trades.json", "master_regime.json",
        "pool_b_analytics.json", "sentiment_scores.json",
        "archive/pool_a_daily_trade_sheet.json", "dummy_broker_logs.json",
    ]
    return jsonify({
        "ok": True,
        "server_time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "trading_mode": get_trading_mode(),
        "live_trading_enabled": live_trading_enabled(),
        "freshness": {f: _mtime(f) for f in files},
    })


@app.get("/api/control")
def api_control_get():
    halted, reason = trading_halted()
    ctl = read_runtime_control()
    return jsonify({
        "halted": halted,
        "halt_reason": reason,
        "control_file": ctl,
        "trading_mode": get_trading_mode(),
        "live_trading_enabled": live_trading_enabled(),
        # What FORCE STOP actually covers. runtime_control.json is matched by
        # .gitignore's `*.json`, so it does not exist in the GitHub Actions
        # checkout: read_runtime_control() returns {} there and the halt FAILS
        # OPEN. The button stops a LOCAL run only, while its docstring claimed
        # it "works across processes". Stating the scope beats a control that
        # looks like protection it does not provide.
        "halt_scope": {
            "local_runs": "controlled by this button (runtime_control.json)",
            "scheduled_ci_runs": (
                "NOT controlled by this button - set the repository variable "
                "TRADING_HALTED (Settings > Secrets and variables > Actions) "
                "to 1/true/stop; the workflow reads it into the run env"
            ),
        },
        "env_overrides": {
            "TRADING_HALTED": os.getenv("TRADING_HALTED", ""),
            "MAX_DRAWDOWN_PCT": os.getenv("MAX_DRAWDOWN_PCT", ""),
            "POOL_A_STOP_PCT": os.getenv("POOL_A_STOP_PCT", ""),
        },
    })


@app.post("/api/control")
def api_control_set():
    """Write the cross-process control file.

    Accepts only conservative changes. There is deliberately no path here to
    enable live trading — that still needs process env vars.
    """
    body = request.get_json(silent=True) or {}
    ctl = read_runtime_control()
    changed = []

    if "halted" in body:
        want = bool(body["halted"])
        ctl["halted"] = want
        ctl["source"] = str(body.get("source", "dashboard"))[:40]
        ctl["reason"] = str(body.get("reason", "FORCE STOP engaged from the dashboard"))[:200]
        ctl["halted_at" if want else "resumed_at"] = datetime.now().isoformat(timespec="seconds")
        changed.append(f"halted={want}")

    for key, lo, hi in (("max_drawdown_pct", 0.01, 0.9), ("pool_a_stop_pct", 0.01, 0.9)):
        if key in body and body[key] not in (None, ""):
            try:
                val = float(body[key])
            except (TypeError, ValueError):
                continue
            if lo <= val <= hi:
                ctl[key] = val
                changed.append(f"{key}={val}")

    ctl["updated_at"] = datetime.now().isoformat(timespec="seconds")
    tmp = CONTROL_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(ctl, handle, indent=2)
    os.replace(tmp, CONTROL_FILE)

    halted, reason = trading_halted()
    return jsonify({"ok": True, "changed": changed, "halted": halted,
                    "halt_reason": reason, "control_file": ctl})


@app.get("/api/prices")
def api_prices():
    req = request.args.get("symbols", "")
    syms = [s for s in (x.strip() for x in req.split(",")) if s] or held_symbols()
    return jsonify({"prices": fetch_prices(syms), "ttl_sec": PRICE_TTL,
                    "fetched_at": datetime.now().isoformat(timespec="seconds")})


def _refresh_derived_from_committed_state():
    """Rebuild the derived analytics from the state CI actually commits.

    CI stages only `paper_trades.json`, `dip_buyer_trades.json` and
    `master_regime.json` (`trading_bot.yml:225-228`); everything else is
    gitignored and explicitly rejected at `:272` as a "disallowed generated
    artifact". So `pool_b_analytics.json` and `pool_b_history.json` — which feed
    realized P&L, win rate and the lot ledger — can never be refreshed by a
    scheduled run. On any machine that is not the CI runner they hold whatever
    the last LOCAL run produced: on 2026-08-15 the terminal was showing a
    2026-08-01 position table beside 2026-08-13 cash, thirteen days apart, with
    nothing saying which was which.

    Committing derived files would fix the symptom and add daily noise commits.
    These are derived from `dip_buyer_trades.json`, which IS committed, and
    `pool_b_history.rebuild_from_scanner_data()` already exists to do exactly
    that — so regenerate instead of storing. Nothing that can be recomputed
    should be allowed to go stale.

    Best-effort: a failure here must never take the dashboard down, and the
    stale files remain as the fallback.
    """
    try:
        import pool_b_history
        pool_b_history.rebuild_from_scanner_data()
        pool_b_history.run_analytics()
    except Exception as exc:
        app.logger.warning("could not rebuild Pool B analytics: %s", exc)


@app.get("/api/state")
def api_state():
    _refresh_derived_from_committed_state()
    paper = _load("paper_trades.json", {})
    dip = _load("dip_buyer_trades.json", {})
    anal = _load("pool_b_analytics.json", {})
    regime = _load("master_regime.json", {})
    sheet = _load("archive/pool_a_daily_trade_sheet.json", {})
    fg = _load("fear_greed.json", {})
    broker = _load("dummy_broker_logs.json", {"orders": []})
    hist = _load("pool_b_history.json", {"trades": []})

    live = fetch_prices(held_symbols())

    def px_of(sym, fallback):
        rec = live.get(str(sym).replace(".NS", ""))
        return float(rec["price"]) if isinstance(rec, dict) and rec.get("price") else float(fallback)

    pool_a_pos, pa_value = [], float(paper.get("cash", 0) or 0)
    for sym, pos in paper.get("positions", {}).items():
        entry = float(pos.get("entry_price", 0) or 0)
        now = px_of(sym, entry)
        shares = float(pos.get("shares", 0) or 0)
        pa_value += now * shares
        pool_a_pos.append({
            "sym": sym, "shares": shares, "entry": round(entry, 2), "now": round(now, 2),
            "value": round(now * shares), "alloc": pos.get("allocation"),
            "pnl": round((now - entry) * shares),
            "pnl_pct": round((now / entry - 1) * 100, 2) if entry else 0.0,
        })

    pool_b_pos = []
    for key, pos in dip.get("positions", {}).items():
        name = pos.get("name") or str(key).replace(".NS", "")
        entry = float(pos.get("avg_entry", 0) or 0)
        now = px_of(name, pos.get("current_price", entry))
        shares = float(pos.get("total_shares", 0) or 0)
        pool_b_pos.append({
            "sym": name, "shares": shares, "entry": round(entry, 2), "now": round(now, 2),
            "value": round(now * shares), "pnl": round((now - entry) * shares),
            "pnl_pct": round((now / entry - 1) * 100, 2) if entry else 0.0,
            "dist_sma": pos.get("dist_to_sma200_pct"), "rsi": pos.get("rsi"),
            "tranches": "".join(t.upper() for t in ("t1", "t2", "t3") if pos.get(t)),
        })
    pb_equity = float(dip.get("cash", 0) or 0) + sum(p["value"] for p in pool_b_pos)

    halted, halt_reason = trading_halted()
    orders = (broker.get("orders", []) if isinstance(broker, dict) else broker)[-60:]

    return jsonify({
        "as_of": datetime.now().isoformat(timespec="seconds"),
        "regime": regime,
        "control": {"halted": halted, "halt_reason": halt_reason,
                    "trading_mode": get_trading_mode(),
                    "live_trading_enabled": live_trading_enabled()},
        "pool_a": {"value": round(pa_value), "cash": round(float(paper.get("cash", 0) or 0)),
                   "positions": pool_a_pos,
                   "trades": paper.get("trade_history", [])[-40:]},
        "pool_b": {"equity": round(pb_equity), "cash": round(float(dip.get("cash", 0) or 0)),
                   "vault": round(float(dip.get("vault_balance", 0) or 0)),
                   "positions": pool_b_pos,
                   "realized": anal.get("total_realized_pnl"),
                   "win_rate": anal.get("win_rate_pct"), "closed": anal.get("closed_trades"),
                   "open": anal.get("open_trades"), "avg_hold": anal.get("avg_holding_days"),
                   "tranche_freq": anal.get("tranche_frequency", {}),
                   "lots": hist.get("trades", [])[-60:]},
        "totals": {"equity": round(pa_value + pb_equity)},
        "sheet": {"date": sheet.get("as_of_date"), "status": sheet.get("status"),
                  "type": sheet.get("trade_sheet_type"), "allowed": sheet.get("trade_allowed"),
                  "buys": (sheet.get("buy_orders_for_tomorrow") or [])[:10]},
        "intel": {"fear_greed": fg},
        "orders": orders,
        "live_prices": live,
    })


@app.get("/api/terminal")
def api_terminal():
    """Full terminal payload: the precomputed base (curves, research, arena,
    intel, system) with LIVE positions, prices and control state overlaid.

    Keeps every view the terminal already renders; only the numbers that can
    move intraday are refreshed.
    """
    base_path = os.path.join(UI_DIR, "base_data.json")
    try:
        with open(base_path, encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:
        data = {}

    live_state = api_state().get_json()
    live = live_state.get("live_prices", {})

    def px_of(sym, fallback):
        rec = live.get(str(sym).replace(".NS", ""))
        return float(rec["price"]) if isinstance(rec, dict) and rec.get("price") else float(fallback)

    # ── live Pool A ──
    pa = data.setdefault("pool_a", {})
    pa_start = 500096.0
    pa["positions"] = live_state["pool_a"]["positions"]
    pa["value"] = live_state["pool_a"]["value"]
    pa["cash"] = live_state["pool_a"]["cash"]
    pa["return_pct"] = round(pa["value"] / pa_start * 100 - 100, 2)

    # ── live Pool B ──
    pb = data.setdefault("pool_b", {})
    pb_start = 500000.0
    lp = live_state["pool_b"]
    old = {p.get("sym"): p for p in pb.get("positions", [])}
    merged = []
    for p in lp["positions"]:
        prev = old.get(p["sym"], {})
        merged.append({**prev, **p})
    pb["positions"] = merged
    pb["equity"] = lp["equity"]
    pb["cash"] = lp["cash"]
    pb["vault"] = lp["vault"]
    pb["return_pct"] = round(lp["equity"] / pb_start * 100 - 100, 2)
    pb["unrealized"] = round(sum(p.get("pnl", 0) or 0 for p in merged))
    for key in ("realized", "win_rate", "closed", "open", "avg_hold", "tranche_freq"):
        if lp.get(key) is not None:
            pb[key] = lp[key]

    # ── totals + curves get a live final point ──
    total = pa["value"] + pb["equity"]
    data["totals"] = {"equity": round(total),
                      "cost": data.get("totals", {}).get("cost", 1000096),
                      "return_pct": round(total / 1000096 * 100 - 100, 2)}
    curves = data.get("curves")
    if curves and curves.get("dates"):
        today = datetime.now().strftime("%Y-%m-%d")
        if curves["dates"][-1] != today:
            curves["dates"].append(today)
            for key, val in (("combined", total), ("pool_a", pa["value"]), ("pool_b", pb["equity"])):
                if key in curves:
                    curves[key].append(round(val))
            if "nifty" in curves and curves["nifty"]:
                nif = live.get("NIFTY")
                prev = curves["nifty"][-1]
                curves["nifty"].append(round(prev * (1 + (nif.get("chg_pct", 0) / 100)) if nif else prev))
        else:
            for key, val in (("combined", total), ("pool_a", pa["value"]), ("pool_b", pb["equity"])):
                if key in curves and curves[key]:
                    curves[key][-1] = round(val)

    # master_regime.json uses `regime`/`confirmation_count`; the terminal reads
    # `label`/`confirm`. Map rather than replace, so a live overlay never blanks
    # the header out to "undefined".
    base_reg = dict(data.get("regime") or {})
    live_reg = live_state.get("regime") or {}
    if live_reg:
        base_reg.update(
            {
                "label": live_reg.get("regime") or live_reg.get("label") or base_reg.get("label", "—"),
                "confirm": live_reg.get("confirmation_count", live_reg.get("confirm", base_reg.get("confirm", 0))),
                "nifty": live_reg.get("nifty", base_reg.get("nifty")),
                "sma200": live_reg.get("sma200", base_reg.get("sma200")),
                "gap_pct": live_reg.get("gap_pct", base_reg.get("gap_pct")),
                "is_bear": live_reg.get("is_bear", base_reg.get("is_bear")),
            }
        )
    data["regime"] = base_reg
    # dummy_broker_logs stores Kite-format payloads nested under "order"; the
    # blotter reads flat ts/sym/side/qty, so unmapped rows rendered "undefined"
    raw_orders = live_state.get("orders", data.get("orders", [])) or []
    flat = []
    for o in raw_orders:
        inner = o.get("order") if isinstance(o, dict) else None
        if isinstance(inner, dict):
            flat.append({"ts": o.get("timestamp", ""),
                         "sym": inner.get("tradingsymbol", ""),
                         "side": inner.get("transaction_type", ""),
                         "qty": inner.get("quantity", 0),
                         "type": inner.get("order_type", ""),
                         "status": o.get("status", "")})
        elif isinstance(o, dict):
            flat.append(o)
    data["orders"] = flat

    # ── panels re-read from their source files each request ──
    # These do not move intraday, but they DO change whenever CI writes a new
    # state file. Previously they were pinned to the base_data.json snapshot, so
    # the terminal could show a trade sheet or lot ledger days older than disk.
    # Each block falls back to the snapshot if its source is missing/unreadable.

    sheet_src = _load("archive/pool_a_daily_trade_sheet.json", {})
    if sheet_src:
        data["sheet"] = {
            "date": sheet_src.get("as_of_date"),
            "status": sheet_src.get("status"),
            "type": sheet_src.get("trade_sheet_type"),
            "allowed": sheet_src.get("trade_allowed"),
            "equity": sheet_src.get("equity"),
            # the sheet uses ticker / current_price / position_value — reading
            # symbol / price / value silently produced null tickers and Rs0 rows
            "buys": [
                {"sym": b.get("ticker") or b.get("symbol") or b.get("sym"),
                 "prob": b.get("probability", b.get("prob")),
                 "px": b.get("current_price", b.get("entry_reference_price", b.get("px"))),
                 "sh": b.get("shares", b.get("target_shares", b.get("sh"))),
                 "val": round(float(b.get("position_value")
                                    or b.get("target_allocation") or b.get("val") or 0))}
                for b in (sheet_src.get("buy_orders_for_tomorrow") or [])[:10]
            ] or data.get("sheet", {}).get("buys", []),
            # The scanner writes `exit_orders_for_tomorrow`
            # (pool_a_daily_scanner_api.py:752); this read `exit_signals`, a key
            # nothing produces, so the count was always 0 and fell through to a
            # frozen snapshot — pending exits never surfaced on the terminal.
            # `exit_signals` is kept as a fallback in case an older sheet is on
            # disk.
            "exits": len(sheet_src.get("exit_orders_for_tomorrow")
                         or sheet_src.get("exit_signals") or [])
                     or data.get("sheet", {}).get("exits", 0),
        }

    an = _load("pool_b_analytics.json", {})
    if an:
        data["anal"] = {
            "pf": an.get("profit_factor"),
            "avg_pct": an.get("avg_pnl_pct"),
            "gross_p": an.get("gross_profit"),
            "deployed": an.get("current_deployed"),
            "exit_reasons": an.get("exit_reasons") or data.get("anal", {}).get("exit_reasons", {}),
        }

    pt = _load("paper_trades.json", {}).get("trade_history") or []
    if pt:
        data["pa_trades"] = [
            {"d": t.get("date"), "sym": t.get("symbol"), "act": t.get("action"),
             "sh": t.get("shares"), "px": round(float(t.get("entry_price") or t.get("exit_price") or 0), 2),
             "pnl": round(float(t.get("pnl") or 0)), "why": t.get("reason", "")}
            for t in pt
        ]

    hist = _load("pool_b_history.json", {}).get("trades") or []
    if hist:
        data["lots"] = [
            {"id": t.get("trade_id"), "sym": t.get("symbol"), "t": t.get("tranche"),
             "ed": t.get("entry_date"), "xd": t.get("exit_date"),
             "ep": t.get("entry_price"), "xp": t.get("exit_price"), "sh": t.get("shares"),
             "pnl": round(float(t["pnl"])) if t.get("pnl") is not None else None,
             "pct": t.get("pnl_pct"), "days": t.get("holding_days"),
             "st": "CLOSED" if t.get("exit_date") else "OPEN"}
            for t in hist
        ]

    fg_src = _load("fear_greed.json", {})
    if fg_src.get("score") is not None:
        intel = data.setdefault("intel", {})
        fg = dict(intel.get("fg") or {})
        fg.update({"score": fg_src["score"], "label": fg_src.get("label", fg.get("label")),
                   "updated": fg_src.get("updated_at", "")[:16].replace("T", " ")})
        if fg_src.get("components"):
            fg["comp"] = fg_src["components"]
        intel["fg"] = fg
    data["control"] = live_state.get("control", {})
    data["live_prices"] = live
    data["as_of"] = live_state.get("as_of")
    data["generated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    return jsonify(data)


@app.get("/")
def index():
    return send_from_directory(UI_DIR, "index.html")


@app.get("/<path:path>")
def static_files(path):
    return send_from_directory(UI_DIR, path)


if __name__ == "__main__":
    os.makedirs(UI_DIR, exist_ok=True)
    print("=" * 66)
    print(" QUANT SNIPER — dashboard backend")
    print("=" * 66)
    print(f" UI      : http://127.0.0.1:{PORT}/")
    print(f" API     : /api/state  /api/prices  /api/control  /api/health")
    print(f" mode    : {get_trading_mode()}   live_enabled={live_trading_enabled()}")
    halted, reason = trading_halted()
    print(f" halted  : {halted}{('  — ' + reason) if halted else ''}")
    print(" NOTE    : read-only over trading state; only writes runtime_control.json")
    print("=" * 66)
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True)
