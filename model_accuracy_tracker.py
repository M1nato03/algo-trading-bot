"""
model_accuracy_tracker.py — ML Model Performance Monitor
═══════════════════════════════════════════════════════════
Tracks every RF Sniper prediction, fills in actual returns,
computes rolling accuracy metrics, and exports model health
for the Streamlit dashboard.

Run daily: Mon-Fri at 4:15 PM IST (after paper_trader.py)
Schedule:  python setup_scheduler.py  (adds Windows Task)

Author: Jenil (IITRAM) — Quant Sniper Algo Trading Portfolio
"""

import json
import os
import sys
import joblib
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta

sys.stdout.reconfigure(encoding='utf-8')

# ─── Paths ──────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PREDICTIONS_FILE = os.path.join(SCRIPT_DIR, "model_predictions.json")
INSIGHTS_FILE    = os.path.join(SCRIPT_DIR, "model_insights.json")
HEALTH_FILE      = os.path.join(SCRIPT_DIR, "model_health.json")
MODEL_FILE       = os.path.join(SCRIPT_DIR, "rf_sniper_model.pkl")
SCALER_FILE      = os.path.join(SCRIPT_DIR, "scaler.pkl")

# Feature names — must match ml_model_train.py exactly
FEATURE_NAMES = ['RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist', 'HV_20', 'Dist_SMA_200']

# Return horizons to track (in trading days)
HORIZONS = [5, 10, 20]

# ─── INR Formatter ──────────────────────────────────────────
def fmt_inr(number):
    """Format a number in Indian rupee style with ₹ prefix."""
    if pd.isna(number) or number is None:
        return "₹0.00"
    neg = number < 0
    number = abs(number)
    s, *d = str(f"{number:.2f}").partition(".")
    r = ",".join(
        [s[x-2:x] for x in range(-3, -len(s), -2)][::-1] + [s[-3:]]
    ) if len(s) > 3 else s
    return f"{'-' if neg else ''}₹{r}{d[0]}{d[1][:2]}"


# ─────────────────────────────────────────────────────────────
# 1. Log a prediction (called from paper_trader.py)
# ─────────────────────────────────────────────────────────────
def log_prediction(symbol, predicted, rf_probability, features_dict=None, entry_price=None):
    """
    Append a single ML prediction record to model_predictions.json.

    Args:
        symbol:         Stock symbol (e.g. 'HDFCBANK')
        predicted:      'BUY' if prob >= 0.60, else 'HOLD' (vetoed)
        rf_probability: Float 0.0–1.0 from model.predict_proba
        features_dict:  Dict of feature values used for this prediction
        entry_price:    Current close price at time of prediction
    """
    # Load existing predictions
    predictions = _load_predictions()

    # Build the record
    record = {
        "date":       datetime.now().strftime("%Y-%m-%d"),
        "symbol":     symbol,
        "predicted":  predicted,
        "rf_probability": round(float(rf_probability), 4),
        "entry_price": round(float(entry_price), 2) if entry_price else None,
        "features":   features_dict or {},
    }

    # Add null placeholders for each return horizon
    for h in HORIZONS:
        record[f"actual_return_{h}d"] = None
        record[f"correct_{h}d"]      = None

    predictions.append(record)
    _save_predictions(predictions)
    print(f"    📝 Prediction logged: {symbol} → {predicted} ({rf_probability*100:.1f}%)")


# ─────────────────────────────────────────────────────────────
# 2. Fill actual returns for mature predictions
# ─────────────────────────────────────────────────────────────
def fill_actuals():
    """
    Scan model_predictions.json for entries with null actual returns.
    For predictions older than 5/10/20 trading days, fetch current
    price via yfinance and calculate if prediction was correct.
    """
    predictions = _load_predictions()
    if not predictions:
        print("  ℹ️  No predictions to update.")
        return 0

    today = datetime.now()
    updated = 0

    for pred in predictions:
        pred_date = datetime.strptime(pred["date"], "%Y-%m-%d")
        entry_price = pred.get("entry_price")
        if not entry_price or entry_price <= 0:
            continue

        symbol = pred["symbol"]
        # Calculate trading days elapsed (approximate: weekdays only)
        trading_days = np.busday_count(
            pred_date.strftime("%Y-%m-%d"),
            today.strftime("%Y-%m-%d")
        )

        for h in HORIZONS:
            key_return  = f"actual_return_{h}d"
            key_correct = f"correct_{h}d"

            # Skip if already filled
            if pred.get(key_return) is not None:
                continue

            # Only fill if enough trading days have passed
            if trading_days < h:
                continue

            # Fetch current price
            current_price = _get_price(symbol)
            if current_price is None:
                continue

            # Calculate actual return %
            actual_return = round((current_price - entry_price) / entry_price * 100, 2)
            pred[key_return] = actual_return

            # Determine correctness based on prediction type
            if pred["predicted"] == "BUY":
                # BUY is correct if price went up
                pred[key_correct] = actual_return > 0
            else:
                # HOLD (veto) is correct if price stayed flat or fell
                pred[key_correct] = actual_return <= 0

            updated += 1

    if updated > 0:
        _save_predictions(predictions)
    print(f"  ✅ Updated {updated} actual return field(s) across {len(predictions)} predictions.")
    return updated


# ─────────────────────────────────────────────────────────────
# 3. Extract feature importance from the RF model
# ─────────────────────────────────────────────────────────────
def extract_feature_importance():
    """
    Load rf_sniper_model.pkl, extract feature_importances_,
    map to feature names, and save to model_insights.json.
    """
    if not os.path.exists(MODEL_FILE):
        print(f"  ⚠️  Model file not found: {MODEL_FILE}")
        return None

    model = joblib.load(MODEL_FILE)
    importances = model.feature_importances_

    # Pair with names and sort descending
    ranked = sorted(
        zip(FEATURE_NAMES, importances.tolist()),
        key=lambda x: x[1],
        reverse=True
    )

    insights = {
        "model_file":       os.path.basename(MODEL_FILE),
        "n_estimators":     model.n_estimators,
        "max_depth":        model.max_depth,
        "feature_count":    len(FEATURE_NAMES),
        "features_ranked":  [
            {"name": name, "importance": round(imp, 4), "rank": i+1}
            for i, (name, imp) in enumerate(ranked)
        ],
        "top_3_drivers":    [name for name, _ in ranked[:3]],
        "extracted_at":     datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    _atomic_write(INSIGHTS_FILE, insights)
    print(f"  ✅ Feature importances saved → {os.path.basename(INSIGHTS_FILE)}")
    for feat in insights["features_ranked"]:
        bar = "█" * int(feat["importance"] * 50)
        print(f"     #{feat['rank']} {feat['name']:15s} {feat['importance']:.4f}  {bar}")
    return insights


# ─────────────────────────────────────────────────────────────
# 4. Export model health metrics for the dashboard
# ─────────────────────────────────────────────────────────────
def export_model_health():
    """
    Compute rolling accuracy, precision, recall, F1, confusion
    matrix, and per-stock accuracy from model_predictions.json.
    Writes model_health.json for dashboard consumption.
    """
    predictions = _load_predictions()
    if not predictions:
        print("  ℹ️  No predictions — skipping health export.")
        return None

    health = {
        "total_predictions":  len(predictions),
        "last_updated":       datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    # Compute metrics for each horizon
    for h in HORIZONS:
        key_correct = f"correct_{h}d"
        key_return  = f"actual_return_{h}d"

        # Filter to predictions that have been resolved for this horizon
        resolved = [p for p in predictions if p.get(key_correct) is not None]

        if not resolved:
            health[f"accuracy_{h}d"]       = None
            health[f"resolved_count_{h}d"] = 0
            continue

        health[f"resolved_count_{h}d"] = len(resolved)

        # Overall accuracy
        correct_count = sum(1 for p in resolved if p[key_correct])
        accuracy = round(correct_count / len(resolved) * 100, 2)
        health[f"accuracy_{h}d"] = accuracy

        # Rolling accuracy (last 30 and 90 predictions)
        for window in [30, 90]:
            recent = resolved[-window:]
            if recent:
                rc = sum(1 for p in recent if p[key_correct])
                health[f"accuracy_{h}d_{window}pred"] = round(rc / len(recent) * 100, 2)
            else:
                health[f"accuracy_{h}d_{window}pred"] = None

        # Confusion matrix (BUY predictions only for precision/recall)
        # TP = predicted BUY, actually went up
        # FP = predicted BUY, actually went down
        # TN = predicted HOLD, actually went down
        # FN = predicted HOLD, actually went up
        tp = sum(1 for p in resolved if p["predicted"] == "BUY"  and p.get(key_return, 0) > 0)
        fp = sum(1 for p in resolved if p["predicted"] == "BUY"  and p.get(key_return, 0) <= 0)
        tn = sum(1 for p in resolved if p["predicted"] == "HOLD" and p.get(key_return, 0) <= 0)
        fn = sum(1 for p in resolved if p["predicted"] == "HOLD" and p.get(key_return, 0) > 0)

        health[f"confusion_{h}d"] = {"TP": tp, "FP": fp, "TN": tn, "FN": fn}

        # Precision & Recall
        precision = round(tp / (tp + fp) * 100, 2) if (tp + fp) > 0 else 0.0
        recall    = round(tp / (tp + fn) * 100, 2) if (tp + fn) > 0 else 0.0
        f1        = round(2 * precision * recall / (precision + recall), 2) if (precision + recall) > 0 else 0.0

        health[f"precision_{h}d"] = precision
        health[f"recall_{h}d"]    = recall
        health[f"f1_{h}d"]        = f1

    # Per-stock accuracy (using 5d horizon as primary)
    resolved_5d = [p for p in predictions if p.get("correct_5d") is not None]
    per_stock = {}
    for p in resolved_5d:
        sym = p["symbol"]
        if sym not in per_stock:
            per_stock[sym] = {"total": 0, "correct": 0}
        per_stock[sym]["total"] += 1
        if p["correct_5d"]:
            per_stock[sym]["correct"] += 1

    health["per_stock_accuracy"] = {
        sym: {
            "total":    d["total"],
            "correct":  d["correct"],
            "accuracy": round(d["correct"] / d["total"] * 100, 1) if d["total"] > 0 else 0
        }
        for sym, d in sorted(per_stock.items(), key=lambda x: x[1]["total"], reverse=True)
    }

    # Accuracy trend (daily rolling average using 5d correctness)
    trend = []
    by_date = {}
    for p in resolved_5d:
        dt = p["date"]
        if dt not in by_date:
            by_date[dt] = {"total": 0, "correct": 0}
        by_date[dt]["total"] += 1
        if p["correct_5d"]:
            by_date[dt]["correct"] += 1

    for dt in sorted(by_date.keys()):
        d = by_date[dt]
        trend.append({
            "date": dt,
            "predictions": d["total"],
            "accuracy": round(d["correct"] / d["total"] * 100, 1) if d["total"] > 0 else 0
        })
    health["accuracy_trend"] = trend

    # Load feature insights if available
    if os.path.exists(INSIGHTS_FILE):
        try:
            with open(INSIGHTS_FILE, "r", encoding="utf-8") as f:
                insights = json.load(f)
            health["top_features"] = insights.get("top_3_drivers", [])
            health["features_ranked"] = insights.get("features_ranked", [])
        except Exception:
            pass

    _atomic_write(HEALTH_FILE, health)
    print(f"  ✅ Model health exported → {os.path.basename(HEALTH_FILE)}")
    return health


# ─────────────────────────────────────────────────────────────
# 5. Main daily runner
# ─────────────────────────────────────────────────────────────
def run_daily():
    """
    Full daily pipeline:
    1. Fill actual returns for mature predictions
    2. Extract feature importance from current model
    3. Export model health metrics
    """
    print("\n" + "=" * 60)
    print(f"🧠 ML MODEL ACCURACY TRACKER — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} IST")
    print("=" * 60)

    # Step 1: Fill actuals
    print("\n📊 Step 1: Filling actual returns...")
    fill_actuals()

    # Step 2: Feature importance
    print("\n🔬 Step 2: Extracting feature importance...")
    extract_feature_importance()

    # Step 3: Export health
    print("\n📈 Step 3: Computing model health metrics...")
    health = export_model_health()

    # Print summary
    print("\n" + "=" * 60)
    print("📋 MODEL HEALTH SUMMARY")
    print("=" * 60)

    predictions = _load_predictions()
    print(f"  Total predictions logged:  {len(predictions)}")

    if health:
        for h in HORIZONS:
            acc = health.get(f"accuracy_{h}d")
            resolved = health.get(f"resolved_count_{h}d", 0)
            if acc is not None:
                cm = health.get(f"confusion_{h}d", {})
                print(f"  {h}d Accuracy:  {acc}%  ({resolved} resolved)")
                print(f"     Precision: {health.get(f'precision_{h}d', 'N/A')}%  |  "
                      f"Recall: {health.get(f'recall_{h}d', 'N/A')}%  |  "
                      f"F1: {health.get(f'f1_{h}d', 'N/A')}%")
                print(f"     TP={cm.get('TP',0)} FP={cm.get('FP',0)} "
                      f"TN={cm.get('TN',0)} FN={cm.get('FN',0)}")
            else:
                print(f"  {h}d Accuracy:  Pending (0 resolved)")

        # Per-stock breakdown (top 5)
        psa = health.get("per_stock_accuracy", {})
        if psa:
            print(f"\n  📊 Per-Stock Accuracy (5d, top 5):")
            for i, (sym, data) in enumerate(list(psa.items())[:5]):
                print(f"     {sym:12s}: {data['accuracy']:5.1f}%  ({data['correct']}/{data['total']})")
    else:
        print("  ⚠️  No resolved predictions yet — metrics will appear after 5+ trading days.")

    print("=" * 60)


# ─────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────
def _load_predictions():
    """Load model_predictions.json, return empty list if missing."""
    if os.path.exists(PREDICTIONS_FILE):
        try:
            with open(PREDICTIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, ValueError):
            print(f"  ⚠️  Corrupt {os.path.basename(PREDICTIONS_FILE)} — starting fresh")
    return []


def _save_predictions(predictions):
    """Atomic write to model_predictions.json."""
    _atomic_write(PREDICTIONS_FILE, predictions)


def _atomic_write(filepath, data):
    """Write JSON atomically (tmp + replace) to prevent corruption."""
    tmp = filepath + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, filepath)


def _get_price(symbol):
    """Fetch latest closing price for a stock via yfinance."""
    ticker = symbol if symbol.endswith(".NS") else symbol + ".NS"
    try:
        df = yf.download(ticker, period="5d", auto_adjust=True, progress=False)
        if hasattr(df.columns, "droplevel"):
            try:
                df.columns = df.columns.droplevel("Ticker")
            except KeyError:
                df.columns = df.columns.droplevel(-1)
        df.dropna(inplace=True)
        if not df.empty:
            return float(df["Close"].iloc[-1])
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    run_daily()
