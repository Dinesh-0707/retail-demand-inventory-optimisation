"""Seasonal naive, seasonal average and exponential-smoothing baselines.

Each function forecasts the window [start, start+h) (0-based array indices) using only Y[:, :start].
Returns (mu [S,h], q [S,h,Q]) with quantiles from empirical in-sample residuals (naive/avg) or Gaussian (ETS).
"""
from __future__ import annotations

import warnings

import numpy as np
from joblib import Parallel, delayed
from scipy.stats import norm

from ..config import QUANTILES


def _resid_quantiles(mu, resid, qs=QUANTILES):
    """mu [S,h]; resid [S,m] in-sample one-step errors (actual - pred). Empirical quantile shift, floor at 0."""
    shifts = np.quantile(resid, qs, axis=1).T                    # S x Q
    q = mu[:, :, None] + shifts[:, None, :]
    return np.maximum(q, 0.0)


def seasonal_naive(Y, start, h, m=7, resid_days=91):
    k = (np.arange(h) // m) + 1
    src = start + np.arange(h) - m * k
    mu = Y[:, src]
    hist = Y[:, start - resid_days:start]
    pred = Y[:, start - resid_days - m:start - m]
    return mu, _resid_quantiles(mu, hist - pred)


def seasonal_avg4(Y, start, h, m=7, resid_days=91):
    """Mean of the last 4 same-weekday observations (a stronger seasonal-naive variant)."""
    k = (np.arange(h) // m) + 1
    mu = np.mean([Y[:, start + np.arange(h) - m * (k + j)] for j in range(4)], axis=0)
    def pred_at(t):  # in-sample prediction for day t using only days <= t-m
        return np.mean([Y[:, t - m * (j + 1)] for j in range(4)], axis=0)
    ts = np.arange(start - resid_days, start)
    pred = np.stack([pred_at(t) for t in ts], axis=1)
    return mu, _resid_quantiles(mu, Y[:, ts] - pred)


def _ets_one(y, h, qs):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = ExponentialSmoothing(y, trend=None, seasonal="add", seasonal_periods=7,
                                       initialization_method="estimated").fit()
            mu = np.maximum(fit.forecast(h), 0.0)
            sigma = float(np.std(fit.resid))
    except Exception:
        mu = np.full(h, y[-28:].mean()); sigma = float(y.std())
    z = norm.ppf(qs)
    return mu, np.maximum(mu[:, None] + sigma * z[None, :], 0.0)


def ets(Y, start, h, hist_days=182, n_jobs=-1):
    res = Parallel(n_jobs=n_jobs)(delayed(_ets_one)(Y[s, start - hist_days:start].astype(float), h, QUANTILES)
                                  for s in range(Y.shape[0]))
    return np.stack([r[0] for r in res]), np.stack([r[1] for r in res])


def ets_aggregate(Yagg, start, h):
    """ETS for already-aggregated hierarchy nodes ([nodes, N]); small so run serially."""
    res = [_ets_one(Yagg[i, start - 364:start].astype(float), h, QUANTILES) for i in range(Yagg.shape[0])]
    return np.stack([r[0] for r in res]), np.stack([r[1] for r in res])
