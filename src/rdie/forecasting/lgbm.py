"""Global LightGBM: Tweedie point forecast + one quantile model per level."""
from __future__ import annotations

import lightgbm as lgb
import numpy as np

from ..config import QUANTILES
from .data import CATEGORICAL, FEATURES

BASE = dict(learning_rate=0.06, num_leaves=63, min_data_in_leaf=60, feature_fraction=0.8,
            bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbosity=-1, seed=7, n_jobs=-1)


def _fit(train, objective, n_estimators, **extra):
    params = dict(BASE, objective=objective, **extra)
    ds = lgb.Dataset(train[FEATURES], train["sales"], categorical_feature=CATEGORICAL, free_raw_data=False)
    return lgb.train(params, ds, num_boost_round=n_estimators)


def fit_models(train, n_estimators=200, quantiles=QUANTILES):
    point = _fit(train, "tweedie", n_estimators, tweedie_variance_power=1.15)
    qmods = {q: _fit(train, "quantile", n_estimators, alpha=q) for q in quantiles}
    return point, qmods


def predict(point, qmods, rows, S, h, quantiles=QUANTILES):
    """rows must be ordered series-major (series, day). Returns mu [S,h], q [S,h,Q] (sorted, >=0)."""
    mu = np.maximum(point.predict(rows[FEATURES]), 0.0).reshape(S, h)
    q = np.stack([qmods[a].predict(rows[FEATURES]) for a in quantiles], axis=1).reshape(S, h, len(quantiles))
    q = np.maximum(np.sort(q, axis=2), 0.0)       # remove quantile crossing, no negative demand
    return mu, q
