"""The walk-forward HMM test-day decoder must be causal: day t uses only obs <= t."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "research"))
import hmm_regime_detector_experiment as hb  # noqa: E402


def _model_and_data():
    rng = np.random.default_rng(3)
    n_feat = len(hb.FEATURE_COLS)
    a = rng.normal(-1.0, 1.0, size=(200, n_feat))
    b = rng.normal(1.5, 0.7, size=(200, n_feat))
    train = np.vstack([a, b, a])
    test = rng.normal(0.5, 1.2, size=(40, n_feat))
    train_z, test_z, _, _ = hb.standardize(train, test)
    return train_z, test_z, hb.fit_hmm(train_z, 3)


def test_filter_is_prefix_stable_and_ignores_future():
    train_z, test_z, model = _model_and_data()
    states, _ = hb.causal_test_states(train_z, test_z, model)
    rng = np.random.default_rng(11)
    for k in range(len(test_z) - 1):
        # truncate: decoding only the prefix gives the same states on that prefix
        pre, _ = hb.causal_test_states(train_z, test_z[: k + 1], model)
        assert (pre == states[: k + 1]).all()
        # mangle the future: states at or before k must not move
        z2 = test_z.copy()
        z2[k + 1:] = rng.normal(0, 4, size=z2[k + 1:].shape)
        mangled, _ = hb.causal_test_states(train_z, z2, model)
        assert (mangled[: k + 1] == states[: k + 1]).all()


def test_filtered_probabilities_are_normalised():
    train_z, test_z, model = _model_and_data()
    lb = hb.log_emissions(test_z, model.means, model.variances)
    p = hb.forward_filter(lb, model.startprob, model.transmat)
    assert np.allclose(p.sum(axis=1), 1.0)
