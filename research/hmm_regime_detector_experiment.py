"""Research-only HMM regime detector experiment.

This script builds walk-forward hidden-regime labels from local NIFTY data,
compares them with simple SMA/defensive-state baselines, and tests a soft
Old Pool A / Defensive Sleeve overlay. It writes only under reports/hmm_regime/.

No live trading, broker/execution imports, production JSON mutation, Pool A/Pool B
execution changes, or approved_universe.json changes are performed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import math

import numpy as np
import pandas as pd

try:
    from PIL import Image, ImageDraw

    HAS_PIL = True
except Exception:
    HAS_PIL = False


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT_DIR = REPORTS / "hmm_regime"

NIFTY_CACHE = REPORTS / "full_system_replay" / "nifty_benchmark_cache.csv"
DEFENSIVE_STATES = REPORTS / "defensive_cash" / "defensive_cash_state_history.csv"
V04_CURVE = REPORTS / "full_system_replay" / "full_system_v0_4_equity_curve.csv"
V05_CURVE = REPORTS / "full_system_replay" / "full_system_v0_5_equity_curve.csv"
V06_CURVE = REPORTS / "full_system_replay" / "full_system_v0_6_equity_curve.csv"
OLD_POOL_A_CURVE = REPORTS / "pool_a_champion_adapter" / "old_pool_a_champion_replay_equity_curve.csv"
STRATEGY_HEALTH = REPORTS / "strategy_health" / "strategy_health_snapshot.csv"

FEATURE_COLS = [
    "nifty_daily_return_pct",
    "realized_vol20",
    "realized_vol60",
    "vol20_vol60_ratio",
    "sma50_distance_pct",
    "sma200_distance_pct",
    "drawdown_252d_pct",
    "momentum_20d",
    "momentum_60d",
    "momentum_120d",
]

MODEL_VARIANTS = {
    "HMM_3_STATE": 3,
    "HMM_4_STATE": 4,
}

MIN_TRAIN_DAYS = 756
TRAIN_WINDOW_DAYS = 756
MAX_EM_ITER = 5
EM_TOL = 1e-4
MIN_VARIANCE = 1e-4
SELF_TRANSITION_PRIOR = 0.88

STATE_COLORS = {
    "BULL_TREND": (35, 143, 75),
    "WEAK_BULL_CHOP": (229, 181, 55),
    "BEAR_CORRECTION": (205, 72, 65),
    "HIGH_VOL_STRESS": (90, 90, 120),
    "UNKNOWN": (180, 180, 180),
}


@dataclass
class HMMModel:
    n_states: int
    startprob: np.ndarray
    transmat: np.ndarray
    means: np.ndarray
    variances: np.ndarray
    log_likelihood: float
    converged: bool
    iterations: int
    init_name: str


def read_csv_safe(path: Path, **kwargs: Any) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size <= 2:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except Exception:
        return pd.DataFrame()


def normalize_date_df(df: pd.DataFrame, date_col: str) -> pd.DataFrame:
    out = df.copy()
    out[date_col] = pd.to_datetime(out[date_col], errors="coerce").dt.tz_localize(None)
    out = out.dropna(subset=[date_col]).sort_values(date_col)
    out = out.drop_duplicates(subset=[date_col], keep="last")
    return out


def load_curve(path: Path, date_col: str, candidates: list[str]) -> pd.Series:
    df = read_csv_safe(path)
    if df.empty or date_col not in df.columns:
        return pd.Series(dtype=float)
    df = normalize_date_df(df, date_col).set_index(date_col)
    value_col = next((col for col in candidates if col in df.columns), None)
    if value_col is None:
        return pd.Series(dtype=float)
    series = pd.to_numeric(df[value_col], errors="coerce").dropna()
    return series[series > 0]


def drawdown_series(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return clean
    return (clean / clean.cummax() - 1.0) * 100.0


def annualized_years(index: pd.Index) -> float:
    if len(index) < 2:
        return 0.0
    days = (pd.Timestamp(index[-1]) - pd.Timestamp(index[0])).days
    return max(days / 365.25, 0.0)


def total_return_pct(series: pd.Series) -> float:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] == 0:
        return float("nan")
    return float((clean.iloc[-1] / clean.iloc[0] - 1.0) * 100.0)


def cagr_pct(series: pd.Series) -> float:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    years = annualized_years(clean.index)
    if len(clean) < 2 or clean.iloc[0] == 0 or years <= 0:
        return float("nan")
    return float(((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / years) - 1.0) * 100.0)


def metrics_from_curve(series: pd.Series) -> dict[str, float]:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return {
            "total_return_pct": np.nan,
            "cagr_pct": np.nan,
            "max_drawdown_pct": np.nan,
            "return_drawdown_score": np.nan,
        }
    total = total_return_pct(clean)
    cagr = cagr_pct(clean)
    max_dd = float(drawdown_series(clean).min())
    score = total / abs(max_dd) if max_dd < 0 else np.nan
    return {
        "total_return_pct": round(total, 4),
        "cagr_pct": round(cagr, 4),
        "max_drawdown_pct": round(max_dd, 4),
        "return_drawdown_score": round(score, 4) if pd.notna(score) else np.nan,
    }


def load_nifty_features() -> pd.DataFrame:
    nifty = read_csv_safe(NIFTY_CACHE)
    if nifty.empty or "Date" not in nifty.columns or "Close" not in nifty.columns:
        raise FileNotFoundError(f"Local NIFTY cache missing or malformed: {NIFTY_CACHE}")
    nifty = normalize_date_df(nifty, "Date")
    nifty["Close"] = pd.to_numeric(nifty["Close"], errors="coerce")
    nifty = nifty.dropna(subset=["Close"]).copy()
    close = nifty["Close"]
    ret = close.pct_change()
    nifty["nifty_daily_return_pct"] = ret * 100.0
    nifty["realized_vol20"] = ret.rolling(20, min_periods=20).std() * math.sqrt(252) * 100.0
    nifty["realized_vol60"] = ret.rolling(60, min_periods=60).std() * math.sqrt(252) * 100.0
    nifty["vol20_vol60_ratio"] = nifty["realized_vol20"] / nifty["realized_vol60"].replace(0, np.nan)
    nifty["sma50"] = close.rolling(50, min_periods=50).mean()
    nifty["sma200"] = close.rolling(200, min_periods=200).mean()
    nifty["sma50_distance_pct"] = (close / nifty["sma50"] - 1.0) * 100.0
    nifty["sma200_distance_pct"] = (close / nifty["sma200"] - 1.0) * 100.0
    nifty["high_252d"] = close.rolling(252, min_periods=200).max()
    nifty["drawdown_252d_pct"] = (close / nifty["high_252d"] - 1.0) * 100.0
    nifty["momentum_20d"] = close.pct_change(20) * 100.0
    nifty["momentum_60d"] = close.pct_change(60) * 100.0
    nifty["momentum_120d"] = close.pct_change(120) * 100.0
    nifty["sma200_risk_on"] = close > nifty["sma200"]
    nifty["sma50_risk_on"] = close > nifty["sma50"]
    nifty["sma_trend_regime"] = np.select(
        [
            nifty["sma200_risk_on"] & nifty["sma50_risk_on"],
            nifty["sma200_risk_on"] & ~nifty["sma50_risk_on"],
            ~nifty["sma200_risk_on"],
        ],
        ["BULL_TREND", "WEAK_BULL_CHOP", "BEAR_CORRECTION"],
        default="UNKNOWN",
    )

    defensive = read_csv_safe(DEFENSIVE_STATES)
    if not defensive.empty and "Date" in defensive.columns and "state" in defensive.columns:
        defensive = normalize_date_df(defensive, "Date")[["Date", "state"]]
        nifty = nifty.merge(defensive.rename(columns={"state": "defensive_cash_state"}), on="Date", how="left")
    else:
        nifty["defensive_cash_state"] = "UNAVAILABLE"

    valid = nifty.dropna(subset=FEATURE_COLS).copy()
    valid["sector_churn_available"] = False
    valid["india_vix_available"] = False
    return valid.reset_index(drop=True)


def standardize(train: np.ndarray, test: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    mean = np.nanmean(train, axis=0)
    std = np.nanstd(train, axis=0)
    std = np.where(std < 1e-8, 1.0, std)
    return (train - mean) / std, (test - mean) / std, mean, std


def logsumexp(arr: np.ndarray, axis: int | None = None) -> np.ndarray:
    max_arr = np.max(arr, axis=axis, keepdims=True)
    safe = np.where(np.isfinite(max_arr), max_arr, 0.0)
    summed = np.sum(np.exp(arr - safe), axis=axis, keepdims=True)
    out = safe + np.log(np.maximum(summed, 1e-300))
    if axis is not None:
        out = np.squeeze(out, axis=axis)
    return out


def log_emissions(x: np.ndarray, means: np.ndarray, variances: np.ndarray) -> np.ndarray:
    var = np.maximum(variances, MIN_VARIANCE)
    diff = x[:, None, :] - means[None, :, :]
    return -0.5 * np.sum(np.log(2.0 * np.pi * var)[None, :, :] + (diff * diff) / var[None, :, :], axis=2)


def initialize_params(x: np.ndarray, n_states: int, init_name: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    if init_name == "stress":
        score = x[:, 1] + x[:, 3] - x[:, 5] - x[:, 8]
    else:
        score = x[:, 5] + x[:, 8] + x[:, 9] - x[:, 1]
    order = np.argsort(score)
    labels = np.zeros(len(x), dtype=int)
    chunks = np.array_split(order, n_states)
    for state, idx in enumerate(chunks):
        labels[idx] = state
    means = []
    variances = []
    global_var = np.var(x, axis=0) + MIN_VARIANCE
    for state in range(n_states):
        block = x[labels == state]
        if len(block) < 5:
            means.append(np.mean(x, axis=0))
            variances.append(global_var)
        else:
            means.append(np.mean(block, axis=0))
            variances.append(np.var(block, axis=0) + MIN_VARIANCE)
    startprob = np.full(n_states, 1.0 / n_states)
    transmat = np.full((n_states, n_states), (1.0 - SELF_TRANSITION_PRIOR) / max(n_states - 1, 1))
    np.fill_diagonal(transmat, SELF_TRANSITION_PRIOR)
    return startprob, transmat, np.asarray(means), np.asarray(variances)


def forward_backward(
    log_b: np.ndarray,
    startprob: np.ndarray,
    transmat: np.ndarray,
) -> tuple[float, np.ndarray, np.ndarray]:
    t_len, n_states = log_b.shape
    log_start = np.log(np.maximum(startprob, 1e-300))
    log_trans = np.log(np.maximum(transmat, 1e-300))

    alpha = np.zeros((t_len, n_states))
    alpha[0] = log_start + log_b[0]
    for t in range(1, t_len):
        alpha[t] = log_b[t] + logsumexp(alpha[t - 1][:, None] + log_trans, axis=0)
    log_likelihood = float(logsumexp(alpha[-1], axis=0))

    beta = np.zeros((t_len, n_states))
    for t in range(t_len - 2, -1, -1):
        beta[t] = logsumexp(log_trans + log_b[t + 1][None, :] + beta[t + 1][None, :], axis=1)

    log_gamma = alpha + beta - log_likelihood
    gamma = np.exp(np.clip(log_gamma, -745, 50))
    gamma = gamma / np.maximum(gamma.sum(axis=1, keepdims=True), 1e-300)

    log_xi = (
        alpha[:-1, :, None]
        + log_trans[None, :, :]
        + log_b[1:, None, :]
        + beta[1:, None, :]
        - log_likelihood
    )
    xi = np.exp(np.clip(log_xi, -745, 50))
    xi = xi / np.maximum(xi.sum(axis=(1, 2), keepdims=True), 1e-300)
    xi_sum = xi.sum(axis=0)

    return log_likelihood, gamma, xi_sum


def fit_hmm(x: np.ndarray, n_states: int) -> HMMModel | None:
    best: HMMModel | None = None
    for init_name in ["stress", "momentum"]:
        startprob, transmat, means, variances = initialize_params(x, n_states, init_name)
        previous_ll = -np.inf
        converged = False
        iterations = 0
        for iteration in range(1, MAX_EM_ITER + 1):
            log_b = log_emissions(x, means, variances)
            ll, gamma, xi_sum = forward_backward(log_b, startprob, transmat)
            weights = np.maximum(gamma.sum(axis=0), 1e-300)
            startprob = gamma[0] / max(float(gamma[0].sum()), 1e-300)
            transmat = xi_sum / np.maximum(xi_sum.sum(axis=1, keepdims=True), 1e-300)
            transmat = np.nan_to_num(transmat, nan=1.0 / n_states)
            means = (gamma.T @ x) / weights[:, None]
            diff = x[:, None, :] - means[None, :, :]
            variances = np.sum(gamma[:, :, None] * diff * diff, axis=0) / weights[:, None]
            variances = np.maximum(variances, MIN_VARIANCE)
            iterations = iteration
            if abs(ll - previous_ll) < EM_TOL:
                converged = True
                break
            previous_ll = ll
        log_b = log_emissions(x, means, variances)
        ll, _, _ = forward_backward(log_b, startprob, transmat)
        model = HMMModel(n_states, startprob, transmat, means, variances, ll, converged, iterations, init_name)
        if best is None or model.log_likelihood > best.log_likelihood:
            best = model
    return best


def viterbi(x: np.ndarray, model: HMMModel) -> np.ndarray:
    log_b = log_emissions(x, model.means, model.variances)
    log_start = np.log(np.maximum(model.startprob, 1e-300))
    log_trans = np.log(np.maximum(model.transmat, 1e-300))
    t_len, n_states = log_b.shape
    delta = np.zeros((t_len, n_states))
    psi = np.zeros((t_len, n_states), dtype=int)
    delta[0] = log_start + log_b[0]
    for t in range(1, t_len):
        scores = delta[t - 1][:, None] + log_trans
        psi[t] = np.argmax(scores, axis=0)
        delta[t] = log_b[t] + np.max(scores, axis=0)
    states = np.zeros(t_len, dtype=int)
    states[-1] = int(np.argmax(delta[-1]))
    for t in range(t_len - 2, -1, -1):
        states[t] = psi[t + 1, states[t + 1]]
    return states


def forward_filter(log_b: np.ndarray, prior: np.ndarray, transmat: np.ndarray) -> np.ndarray:
    """Causal filtered probabilities P(state_t | obs_0..t), shape (T, n_states).

    `prior` is the predictive state distribution for t=0. Row t depends only on
    observations 0..t, so a day's state never uses later data (unlike Viterbi,
    whose backtrack makes state t depend on t+1..T).
    """
    log_trans = np.log(np.maximum(transmat, 1e-300))
    out = np.zeros_like(log_b)
    la = np.log(np.maximum(prior, 1e-300)) + log_b[0]
    out[0] = la - logsumexp(la, axis=0)
    for t in range(1, len(log_b)):
        la = log_b[t] + logsumexp(out[t - 1][:, None] + log_trans, axis=0)
        out[t] = la - logsumexp(la, axis=0)
    return np.exp(out)


def causal_test_states(train_z: np.ndarray, test_z: np.ndarray, model: HMMModel) -> tuple[np.ndarray, np.ndarray]:
    """Filtered argmax states for the test window, started from the training-end state.

    The filter runs over the training window first; its last filtered
    distribution, propagated one step through the transition matrix, is the
    prior for the first test day. Returns (states, max filtered probability).
    """
    a_train = forward_filter(log_emissions(train_z, model.means, model.variances), model.startprob, model.transmat)
    prior = a_train[-1] @ model.transmat
    filt = forward_filter(log_emissions(test_z, model.means, model.variances), prior, model.transmat)
    return filt.argmax(axis=1), filt.max(axis=1)


def semantic_mapping(model: HMMModel, train_mean: np.ndarray, train_std: np.ndarray) -> dict[int, str]:
    means = model.means * train_std[None, :] + train_mean[None, :]
    states = list(range(model.n_states))
    mapping: dict[int, str] = {}

    score = pd.DataFrame(
        {
            "state": states,
            "vol": means[:, FEATURE_COLS.index("realized_vol20")],
            "ratio": means[:, FEATURE_COLS.index("vol20_vol60_ratio")],
            "sma50": means[:, FEATURE_COLS.index("sma50_distance_pct")],
            "sma200": means[:, FEATURE_COLS.index("sma200_distance_pct")],
            "drawdown": means[:, FEATURE_COLS.index("drawdown_252d_pct")],
            "mom60": means[:, FEATURE_COLS.index("momentum_60d")],
            "mom120": means[:, FEATURE_COLS.index("momentum_120d")],
        }
    )
    score["stress_score"] = score["vol"].rank() + score["ratio"].rank() + (-score["drawdown"]).rank()
    score["trend_score"] = score["sma50"].rank() + score["sma200"].rank() + score["mom60"].rank() + score["mom120"].rank()

    high_state = int(score.sort_values("stress_score", ascending=False).iloc[0]["state"])
    mapping[high_state] = "HIGH_VOL_STRESS"
    remaining = score[~score["state"].isin(mapping.keys())].copy()
    if not remaining.empty:
        bear_state = int(remaining.sort_values("trend_score").iloc[0]["state"])
        mapping[bear_state] = "BEAR_CORRECTION"
    remaining = score[~score["state"].isin(mapping.keys())].copy()
    if not remaining.empty:
        bull_state = int(remaining.sort_values("trend_score", ascending=False).iloc[0]["state"])
        mapping[bull_state] = "BULL_TREND"
    for state in states:
        mapping.setdefault(state, "WEAK_BULL_CHOP")
    return mapping


def monthly_refit_dates(features: pd.DataFrame) -> list[pd.Timestamp]:
    dates = pd.DatetimeIndex(features["Date"])
    eligible = dates[MIN_TRAIN_DAYS:]
    if len(eligible) == 0:
        return []
    months = pd.Series(eligible).dt.to_period("M").drop_duplicates()
    out: list[pd.Timestamp] = []
    for month in months:
        month_dates = dates[dates.to_period("M") == month]
        if len(month_dates):
            out.append(pd.Timestamp(month_dates[0]))
    return out


def walk_forward_hmm(features: pd.DataFrame, model_name: str, n_states: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    dates = pd.DatetimeIndex(features["Date"])
    refits = monthly_refit_dates(features)
    state_rows: list[dict[str, Any]] = []
    metric_rows: list[dict[str, Any]] = []
    transition_accum = np.zeros((n_states, n_states))
    feature_values = features[FEATURE_COLS].to_numpy(dtype=float)
    failures = 0

    for idx, refit_date in enumerate(refits):
        test_end = refits[idx + 1] - pd.Timedelta(days=1) if idx + 1 < len(refits) else dates[-1]
        train_mask = features["Date"] < refit_date
        test_mask = (features["Date"] >= refit_date) & (features["Date"] <= test_end)
        train_positions = np.where(train_mask.to_numpy())[0]
        if len(train_positions) > TRAIN_WINDOW_DAYS:
            keep_positions = train_positions[-TRAIN_WINDOW_DAYS:]
            train_mask = pd.Series(False, index=features.index)
            train_mask.iloc[keep_positions] = True
        train = feature_values[train_mask.to_numpy()]
        test = feature_values[test_mask.to_numpy()]
        test_rows = features.loc[test_mask].copy()
        if len(train) < MIN_TRAIN_DAYS or len(test) == 0:
            continue
        train_z, test_z, train_mean, train_std = standardize(train, test)
        model = fit_hmm(train_z, n_states)
        if model is None:
            failures += 1
            continue
        train_states = viterbi(train_z, model)
        for a, b in zip(train_states[:-1], train_states[1:]):
            transition_accum[int(a), int(b)] += 1
        mapping = semantic_mapping(model, train_mean, train_std)
        # Causal decode: each test day's state uses only observations up to that day.
        # (Was viterbi(test_z, model), which decoded the whole month at once: up to
        # ~20 trading days of look-ahead. See quant_panel briefs/regime/bot_hmm_audit.)
        test_states, test_pmax = causal_test_states(train_z, test_z, model)
        for row, hidden_state, pmax in zip(test_rows.to_dict("records"), test_states, test_pmax):
            state_rows.append(
                {
                    "date": row["Date"],
                    "model_variant": model_name,
                    "model_type": "PURE_NUMPY_DIAGONAL_GAUSSIAN_HMM",
                    "state_count": n_states,
                    "hidden_state": int(hidden_state),
                    "semantic_state": mapping.get(int(hidden_state), "UNKNOWN"),
                    "decoder": "FORWARD_FILTER_CAUSAL",
                    "filtered_prob_max": float(pmax),
                    "train_start": features.loc[train_mask, "Date"].iloc[0],
                    "train_end": features.loc[train_mask, "Date"].iloc[-1],
                    "test_start": refit_date,
                    "test_end": test_end,
                    "train_window_days": len(train),
                    "hmm_log_likelihood": model.log_likelihood,
                    "hmm_converged": model.converged,
                    "hmm_iterations": model.iterations,
                    "initialization": model.init_name,
                }
            )
        metric_rows.append(
            {
                "model_variant": model_name,
                "refit_date": refit_date,
                "train_start": features.loc[train_mask, "Date"].iloc[0],
                "train_end": features.loc[train_mask, "Date"].iloc[-1],
                "test_start": refit_date,
                "test_end": test_end,
                "train_window_days": len(train),
                "test_window_days": len(test),
                "log_likelihood": model.log_likelihood,
                "converged": model.converged,
                "iterations": model.iterations,
                "initialization": model.init_name,
                "status": "OK",
            }
        )

    if not metric_rows and failures:
        metric_rows.append({"model_variant": model_name, "status": "FAILED_HMM_TRAINING", "failures": failures})

    trans_rows: list[dict[str, Any]] = []
    row_sums = transition_accum.sum(axis=1, keepdims=True)
    probs = np.zeros_like(transition_accum, dtype=float)
    np.divide(
        transition_accum,
        np.maximum(row_sums, 1.0),
        out=probs,
        where=row_sums > 0,
    )
    # If a hidden state never appears in walk-forward transitions, keep the
    # transition row deterministic instead of leaving it uninitialized.
    # A self-transition is the least invasive fallback: it preserves probability
    # mass without inventing cross-state transition evidence.
    zero_rows = np.where(row_sums.ravel() <= 0)[0]
    for row_idx in zero_rows:
        probs[row_idx, :] = 0.0
        probs[row_idx, row_idx] = 1.0
    for i in range(n_states):
        for j in range(n_states):
            trans_rows.append(
                {
                    "model_variant": model_name,
                    "from_hidden_state": i,
                    "to_hidden_state": j,
                    "transition_count": int(transition_accum[i, j]),
                    "transition_probability": round(float(probs[i, j]), 6),
                }
            )
    return pd.DataFrame(state_rows), pd.DataFrame(metric_rows), pd.DataFrame(trans_rows)


def run_lengths(values: list[str]) -> list[tuple[str, int]]:
    if not values:
        return []
    runs: list[tuple[str, int]] = []
    current = values[0]
    length = 1
    for value in values[1:]:
        if value == current:
            length += 1
        else:
            runs.append((current, length))
            current = value
            length = 1
    runs.append((current, length))
    return runs


def next_return(series: pd.Series, horizon: int = 20) -> pd.Series:
    return (series.shift(-horizon) / series - 1.0) * 100.0


def build_state_summary(states: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    merged = states.merge(features[["Date", *FEATURE_COLS]], left_on="date", right_on="Date", how="left")
    rows: list[dict[str, Any]] = []
    duration_lookup: dict[tuple[str, str], list[int]] = {}
    for model, model_group in merged.sort_values("date").groupby("model_variant"):
        for semantic, length in run_lengths(model_group["semantic_state"].astype(str).tolist()):
            duration_lookup.setdefault((str(model), semantic), []).append(length)
    for (model, semantic), group in merged.groupby(["model_variant", "semantic_state"]):
        g = group.sort_values("date")
        runs = duration_lookup.get((str(model), str(semantic)), [])
        rows.append(
            {
                "model_variant": model,
                "semantic_state": semantic,
                "day_count": int(len(g)),
                "pct_days": round(len(g) / max(len(merged[merged["model_variant"] == model]), 1) * 100.0, 2),
                "avg_state_duration_days": round(float(np.mean(runs)), 2) if runs else np.nan,
                "avg_realized_vol20": round(float(g["realized_vol20"].mean()), 4),
                "avg_vol20_vol60_ratio": round(float(g["vol20_vol60_ratio"].mean()), 4),
                "avg_sma200_distance_pct": round(float(g["sma200_distance_pct"].mean()), 4),
                "avg_drawdown_252d_pct": round(float(g["drawdown_252d_pct"].mean()), 4),
                "avg_momentum_60d": round(float(g["momentum_60d"].mean()), 4),
            }
        )
    return pd.DataFrame(rows)


def baseline_risk_on_from_defensive(state: str) -> bool:
    return str(state) == "NORMAL_RISK_ON"


def compare_to_baselines(states: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    close = features.set_index("Date")["Close"]
    future_20 = next_return(close, 20).rename("future_20d_return_pct")
    base = features.merge(future_20, left_on="Date", right_index=True, how="left")
    rows: list[dict[str, Any]] = []
    for model, group in states.groupby("model_variant"):
        merged = group.merge(base, left_on="date", right_on="Date", how="left").sort_values("date")
        semantic = merged["semantic_state"].astype(str)
        hmm_risk_on = semantic.isin(["BULL_TREND", "WEAK_BULL_CHOP"])
        sma_risk_on = merged["sma200_risk_on"].fillna(False).astype(bool)
        defensive_risk_on = merged["defensive_cash_state"].map(baseline_risk_on_from_defensive).fillna(False)
        future = pd.to_numeric(merged["future_20d_return_pct"], errors="coerce")
        switch_count = int((semantic != semantic.shift(1)).sum() - 1) if len(semantic) else 0
        whipsaws = sum(1 for _, length in run_lengths(semantic.tolist()) if length < 5)

        def quality(start: str, end: str, positive_states: set[str]) -> float:
            block = merged[(merged["date"] >= pd.Timestamp(start)) & (merged["date"] <= pd.Timestamp(end))]
            if block.empty:
                return np.nan
            return float(block["semantic_state"].isin(positive_states).mean() * 100.0)

        rows.append(
            {
                "model_variant": model,
                "model_type": "PURE_NUMPY_DIAGONAL_GAUSSIAN_HMM",
                "days_compared": int(len(merged)),
                "hmm_switch_count": max(switch_count, 0),
                "hmm_whipsaw_count_lt5d": int(whipsaws),
                "hmm_false_risk_on_days": int((hmm_risk_on & (future < -5.0)).sum()),
                "sma200_false_risk_on_days": int((sma_risk_on & (future < -5.0)).sum()),
                "defensive_state_false_risk_on_days": int((defensive_risk_on & (future < -5.0)).sum()),
                "hmm_missed_bull_days": int((~hmm_risk_on & (future > 5.0)).sum()),
                "sma200_missed_bull_days": int((~sma_risk_on & (future > 5.0)).sum()),
                "defensive_state_missed_bull_days": int((~defensive_risk_on & (future > 5.0)).sum()),
                "pct_2022_chop_or_stress": round(quality("2022-01-01", "2022-12-31", {"WEAK_BULL_CHOP", "BEAR_CORRECTION", "HIGH_VOL_STRESS"}), 4),
                "pct_2020_crash_stress": round(quality("2020-02-15", "2020-04-30", {"BEAR_CORRECTION", "HIGH_VOL_STRESS"}), 4),
                "pct_2023_bull": round(quality("2023-01-01", "2023-12-31", {"BULL_TREND"}), 4),
                "baseline_note": "False risk-on/missed bull use next 20D NIFTY return thresholds and are diagnostic only.",
            }
        )
    return pd.DataFrame(rows)


def yearly_returns(curve: pd.Series) -> dict[int, float]:
    clean = pd.to_numeric(curve, errors="coerce").dropna()
    out: dict[int, float] = {}
    if clean.empty:
        return out
    for year, block in clean.groupby(clean.index.year):
        if len(block) < 2:
            continue
        out[int(year)] = float((block.iloc[-1] / block.iloc[0] - 1.0) * 100.0)
    return out


def build_overlay_curve(states: pd.DataFrame, model: str, component_curves: pd.DataFrame) -> pd.Series:
    model_states = states[states["model_variant"] == model].copy()
    if model_states.empty:
        return pd.Series(dtype=float)
    model_states["date"] = pd.to_datetime(model_states["date"], errors="coerce")
    state_series = model_states.dropna(subset=["date"]).drop_duplicates("date").set_index("date")["semantic_state"].sort_index()
    common = component_curves.index.intersection(state_series.index).sort_values()
    if len(common) < 2:
        return pd.Series(dtype=float)
    data = component_curves.reindex(common).ffill().dropna()
    shifted_state = state_series.reindex(data.index).ffill().shift(1).fillna("WEAK_BULL_CHOP")
    old_ret = data["OLD_POOL_A_CHAMPION_ONLY"].pct_change().fillna(0.0)
    defensive_ret = data["DEFENSIVE_SLEEVE_ONLY"].pct_change().fillna(0.0)

    weights = {
        "BULL_TREND": (1.0, 0.0),
        "WEAK_BULL_CHOP": (0.6, 0.4),
        "BEAR_CORRECTION": (0.3, 0.7),
        "HIGH_VOL_STRESS": (0.0, 1.0),
    }
    daily = []
    for date in data.index:
        old_w, def_w = weights.get(str(shifted_state.loc[date]), (0.6, 0.4))
        daily.append(old_w * float(old_ret.loc[date]) + def_w * float(defensive_ret.loc[date]))
    curve = pd.Series((1.0 + pd.Series(daily, index=data.index)).cumprod() * 100.0, index=data.index, name=f"{model}_OVERLAY")
    return curve


def load_component_curves() -> pd.DataFrame:
    v06 = read_csv_safe(V06_CURVE)
    if v06.empty or "Date" not in v06.columns:
        raise FileNotFoundError(f"Missing v0.6 full-system curve: {V06_CURVE}")
    v06 = normalize_date_df(v06, "Date").set_index("Date")
    needed = ["NIFTY_BUY_HOLD", "GOLD_BUY_HOLD", "DEFENSIVE_SLEEVE_ONLY", "OLD_POOL_A_CHAMPION_ONLY"]
    missing = [col for col in needed if col not in v06.columns]
    if missing:
        raise ValueError(f"Missing required v0.6 component columns: {missing}")
    out = v06[needed].apply(pd.to_numeric, errors="coerce")
    for col in ["FULL_SYSTEM_V0_4_ROUTER", "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER", "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER"]:
        if col in v06.columns:
            out[col] = pd.to_numeric(v06[col], errors="coerce")
    return out.dropna(subset=["NIFTY_BUY_HOLD", "DEFENSIVE_SLEEVE_ONLY", "OLD_POOL_A_CHAMPION_ONLY"])


def build_overlay_backtest(states: pd.DataFrame) -> pd.DataFrame:
    components = load_component_curves()
    curves: dict[str, pd.Series] = {
        "OLD_POOL_A_CHAMPION_ONLY": components["OLD_POOL_A_CHAMPION_ONLY"],
        "DEFENSIVE_SLEEVE_ONLY": components["DEFENSIVE_SLEEVE_ONLY"],
        "NIFTY_BUY_HOLD": components["NIFTY_BUY_HOLD"],
        "GOLD_BUY_HOLD": components["GOLD_BUY_HOLD"],
    }
    for col in ["FULL_SYSTEM_V0_4_ROUTER", "FULL_SYSTEM_V0_5_HEALTH_GATED_ROUTER", "FULL_SYSTEM_V0_6_STATE_AWARE_HEALTH_ROUTER"]:
        if col in components.columns:
            curves[col] = components[col]
    for model in sorted(states["model_variant"].unique()):
        curve = build_overlay_curve(states, model, components)
        if not curve.empty:
            curves[f"{model}_OVERLAY"] = curve

    common_index = None
    for curve in curves.values():
        common_index = curve.index if common_index is None else common_index.intersection(curve.index)
    if common_index is None or len(common_index) < 2:
        return pd.DataFrame()
    common_index = common_index.sort_values()
    rows: list[dict[str, Any]] = []
    base_old = curves["OLD_POOL_A_CHAMPION_ONLY"].reindex(common_index).ffill()
    base_nifty = curves["NIFTY_BUY_HOLD"].reindex(common_index).ffill()
    yearly_old = yearly_returns(base_old)
    yearly_nifty = yearly_returns(base_nifty)
    for name, curve in curves.items():
        aligned = curve.reindex(common_index).ffill().dropna()
        metrics = metrics_from_curve(aligned)
        yr = yearly_returns(aligned)
        rows.append(
            {
                "variant": name,
                "start_date": aligned.index.min().date().isoformat(),
                "end_date": aligned.index.max().date().isoformat(),
                **metrics,
                "return_2022_pct": round(yr.get(2022, np.nan), 4),
                "return_2023_pct": round(yr.get(2023, np.nan), 4),
                "return_2024_pct": round(yr.get(2024, np.nan), 4),
                "return_2025_pct": round(yr.get(2025, np.nan), 4),
                "years_beating_nifty": int(sum(1 for year, value in yr.items() if year in yearly_nifty and value > yearly_nifty[year])),
                "years_beating_old_pool_a": int(sum(1 for year, value in yr.items() if year in yearly_old and value > yearly_old[year])),
                "drawdown_improvement_vs_old_pool_a_pct": round(metrics["max_drawdown_pct"] - metrics_from_curve(base_old)["max_drawdown_pct"], 4),
            }
        )
    return pd.DataFrame(rows)


def recommended_integration(comparison: pd.DataFrame, overlay: pd.DataFrame) -> tuple[str, str]:
    if comparison.empty or overlay.empty:
        return "SHADOW_ONLY", "Insufficient comparison data for promotion."
    best_overlay = overlay[overlay["variant"].astype(str).str.endswith("_OVERLAY")].copy()
    old = overlay[overlay["variant"] == "OLD_POOL_A_CHAMPION_ONLY"]
    if best_overlay.empty or old.empty:
        return "SHADOW_ONLY", "Overlay or Old Pool A baseline missing."
    old_score = float(old.iloc[0]["return_drawdown_score"])
    old_dd = float(old.iloc[0]["max_drawdown_pct"])
    candidate = best_overlay.sort_values("return_drawdown_score", ascending=False).iloc[0]
    missed = comparison["hmm_missed_bull_days"].min()
    switches = comparison["hmm_switch_count"].max()
    if float(candidate["return_drawdown_score"]) > old_score and float(candidate["max_drawdown_pct"]) > old_dd and missed < 250:
        return "ADVISOR_SCALER", f"{candidate['variant']} improved return/DD and drawdown versus Old Pool A."
    if float(candidate["return_drawdown_score"]) > old_score and float(candidate["max_drawdown_pct"]) > old_dd:
        return (
            "SHADOW_ONLY",
            f"{candidate['variant']} improved overlay return/DD and drawdown, but missed bull days ({int(missed)}) exceed the promotion guardrail.",
        )
    if switches > 800:
        return "REJECT", "State switching is too high for router use."
    return "SHADOW_ONLY", "State labels are useful for diagnostics, but overlay did not clearly beat Old Pool A."


def markdown_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df.empty:
        return "_No data available._"
    view = df.head(max_rows).copy() if max_rows else df.copy()
    view = view.fillna("")
    headers = [str(col) for col in view.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in view.iterrows():
        values = [str(row[col]).replace("|", "\\|") for col in view.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_timeline_png(states: pd.DataFrame) -> None:
    if not HAS_PIL or states.empty:
        return
    model = "HMM_4_STATE" if "HMM_4_STATE" in set(states["model_variant"]) else sorted(states["model_variant"].unique())[0]
    g = states[states["model_variant"] == model].copy()
    g["date"] = pd.to_datetime(g["date"], errors="coerce")
    g = g.dropna(subset=["date"]).sort_values("date")
    if g.empty:
        return
    width, height = 1400, 260
    margin_l, margin_r, margin_t, bar_h = 80, 30, 50, 80
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    start = g["date"].min()
    end = g["date"].max()
    total_days = max((end - start).days, 1)
    y0, y1 = margin_t, margin_t + bar_h
    last_x = margin_l
    for _, row in g.iterrows():
        x = margin_l + int(((row["date"] - start).days / total_days) * (width - margin_l - margin_r))
        color = STATE_COLORS.get(str(row["semantic_state"]), STATE_COLORS["UNKNOWN"])
        draw.line([(x, y0), (x, y1)], fill=color, width=2)
        last_x = x
    draw.rectangle([margin_l, y0, width - margin_r, y1], outline=(40, 40, 40), width=1)
    draw.text((margin_l, 18), f"{model} Walk-Forward Regime Timeline ({start.date()} to {end.date()})", fill=(20, 20, 20))
    for year in range(start.year, end.year + 1):
        d = pd.Timestamp(f"{year}-01-01")
        if start <= d <= end:
            x = margin_l + int(((d - start).days / total_days) * (width - margin_l - margin_r))
            draw.line([(x, y1), (x, y1 + 8)], fill=(60, 60, 60))
            draw.text((x - 12, y1 + 12), str(year), fill=(50, 50, 50))
    legend_y = y1 + 48
    x = margin_l
    for label, color in STATE_COLORS.items():
        if label == "UNKNOWN":
            continue
        draw.rectangle([x, legend_y, x + 18, legend_y + 18], fill=color)
        draw.text((x + 24, legend_y), label, fill=(30, 30, 30))
        x += 245
    img.save(OUT_DIR / "hmm_regime_timeline.png")


def write_report(
    features: pd.DataFrame,
    states: pd.DataFrame,
    state_summary: pd.DataFrame,
    transitions: pd.DataFrame,
    walk_metrics: pd.DataFrame,
    comparison: pd.DataFrame,
    overlay: pd.DataFrame,
) -> None:
    verdict, verdict_reason = recommended_integration(comparison, overlay)
    health = read_csv_safe(STRATEGY_HEALTH)
    health_view = health[["engine_name", "health_status", "router_permission"]] if not health.empty and "engine_name" in health.columns else pd.DataFrame()
    warnings = [
        "hmmlearn/sklearn unavailable; used PURE_NUMPY_DIAGONAL_GAUSSIAN_HMM.",
        "India VIX unavailable locally; skipped optional VIX feature.",
        "Sector churn unavailable locally; skipped optional sector leadership churn feature.",
        "HMM states are shadow/advisor research only and cannot bypass Strategy Health Monitor.",
    ]
    report = [
        "# HMM Regime Detector Experiment",
        "",
        "Research/backtest reporting only. This script does not enable live trading, place orders, call broker/execution code, mutate production JSON state, modify Pool A/Pool B execution, or change `approved_universe.json`.",
        "",
        "## 1. Purpose",
        "Test whether hidden-regime labels improve regime/routing diagnostics versus the current SMA/trend/volatility/defensive-state baseline. HMM is not a direct alpha engine.",
        "",
        "## 2. Inputs And Features",
        f"- Feature rows: **{len(features)}**",
        f"- Feature date range: **{features['Date'].min().date()} to {features['Date'].max().date()}**",
        "- Features: NIFTY daily return, realized vol20/vol60, vol20/vol60 ratio, SMA50/SMA200 distance, 252D drawdown, and 20D/60D/120D momentum.",
        "- Optional India VIX and sector churn are not used because clean local inputs were unavailable.",
        "",
        "## 3. Model Setup",
        "- Tested `HMM_3_STATE` and `HMM_4_STATE`.",
        "- Model type: pure NumPy diagonal Gaussian HMM using Baum-Welch EM; test days decoded with a causal forward filter (argmax of P(state_t | obs <= t)), started from the training-end state.",
        "- Refit schedule: monthly walk-forward after a 756-trading-day minimum training window.",
        "- Predictions are chronological: the model is trained only on prior data and each day's state uses only observations up to that day.",
        "",
        "## 4. Walk-Forward Protocol",
        markdown_table(walk_metrics.head(12)),
        "",
        "## 5. State Interpretation",
        markdown_table(state_summary),
        "",
        "## 6. Transition Matrix",
        markdown_table(transitions.head(40)),
        "",
        "## 7. Timeline / Regime Chart",
        "`hmm_regime_timeline.png` is generated with Pillow when available.",
        "",
        "## 8. Baseline Comparison",
        markdown_table(comparison),
        "",
        "## 9. 2022 Chop Case Study",
        "Use `pct_2022_chop_or_stress` to judge whether HMM recognized the weak-bull/chop environment instead of staying blindly risk-on.",
        "",
        "## 10. 2020 Crash Case Study",
        "Use `pct_2020_crash_stress` when the walk-forward state history covers the COVID crash window.",
        "",
        "## 11. 2023 Bull Case Study",
        "Use `pct_2023_bull` to check whether HMM preserved enough bull participation during a strong trend year.",
        "",
        "## 12. HMM Overlay Result",
        markdown_table(overlay),
        "",
        "## 13. Recommended Integration Level",
        f"Recommendation: **{verdict}**.",
        f"Reason: {verdict_reason}",
        "Hard-gate usage is not allowed in this first experiment.",
        "",
        "## 14. Strategy Health Context",
        markdown_table(health_view),
        "",
        "## 15. Failure Modes",
        "- overfitting",
        "- unstable state labels",
        "- too many switches",
        "- worse bull participation",
        "- lagging stress detection",
        "- no improvement over simple SMA200/defensive-state logic",
        "",
        "## 16. Warnings",
        *[f"- {item}" for item in warnings],
        "",
        "## 17. Next Task",
        "If the overlay is promising, run an HMM router-sweep simulation where HMM can only act as a soft scaler and must still obey Strategy Health permissions. If not, keep HMM as shadow diagnostics only.",
    ]
    (OUT_DIR / "hmm_regime_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    features = load_nifty_features()
    features.to_csv(OUT_DIR / "hmm_regime_features.csv", index=False)

    all_states: list[pd.DataFrame] = []
    all_metrics: list[pd.DataFrame] = []
    all_transitions: list[pd.DataFrame] = []
    for model_name, n_states in MODEL_VARIANTS.items():
        states, metrics, transitions = walk_forward_hmm(features, model_name, n_states)
        all_states.append(states)
        all_metrics.append(metrics)
        all_transitions.append(transitions)

    states_df = pd.concat(all_states, ignore_index=True) if all_states else pd.DataFrame()
    metrics_df = pd.concat(all_metrics, ignore_index=True) if all_metrics else pd.DataFrame()
    transitions_df = pd.concat(all_transitions, ignore_index=True) if all_transitions else pd.DataFrame()
    if states_df.empty:
        raise RuntimeError("No HMM states produced. Training failed or input data is insufficient.")

    states_df.to_csv(OUT_DIR / "hmm_regime_states.csv", index=False)
    metrics_df.to_csv(OUT_DIR / "hmm_walk_forward_metrics.csv", index=False)
    transitions_df.to_csv(OUT_DIR / "hmm_transition_matrix.csv", index=False)

    state_summary = build_state_summary(states_df, features)
    comparison = compare_to_baselines(states_df, features)
    overlay = build_overlay_backtest(states_df)

    state_summary.to_csv(OUT_DIR / "hmm_state_summary.csv", index=False)
    comparison.to_csv(OUT_DIR / "hmm_vs_baseline_regime_comparison.csv", index=False)
    overlay.to_csv(OUT_DIR / "hmm_overlay_backtest.csv", index=False)
    write_timeline_png(states_df)
    write_report(features, states_df, state_summary, transitions_df, metrics_df, comparison, overlay)

    verdict, reason = recommended_integration(comparison, overlay)
    print("=" * 72)
    print(" HMM Regime Detector Experiment")
    print("=" * 72)
    print("Model used       : PURE_NUMPY_DIAGONAL_GAUSSIAN_HMM")
    print(f"State rows       : {len(states_df)}")
    print(f"Feature rows     : {len(features)}")
    print(f"Recommendation   : {verdict}")
    print(f"Reason           : {reason}")
    print(f"Outputs          : {OUT_DIR}")
    print("No production state mutation performed.")


if __name__ == "__main__":
    main()
