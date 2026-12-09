"""Forecast accuracy and uncertainty metrics. All arrays are [series, time] (quantiles [series, time, Q])."""
from __future__ import annotations

import numpy as np

EPS = 1e-9


def wape(y, f) -> float:
    return float(np.abs(y - f).sum() / max(np.abs(y).sum(), EPS))


def mae(y, f) -> float:
    return float(np.abs(y - f).mean())


def bias(y, f) -> float:
    """Signed: (forecast - actual) / actual. Positive = over-forecast."""
    return float((f - y).sum() / max(np.abs(y).sum(), EPS))


def rmsse_per_series(y, f, y_train) -> np.ndarray:
    """Root mean squared scaled error (M5): scale = in-sample one-step naive MSE of each series."""
    scale = np.mean(np.diff(y_train, axis=1) ** 2, axis=1)
    ok = scale > EPS
    out = np.full(y.shape[0], np.nan)
    out[ok] = np.sqrt(np.mean((y[ok] - f[ok]) ** 2, axis=1) / scale[ok])
    return out


def rmsse(y, f, y_train, weights=None) -> float:
    r = rmsse_per_series(y, f, y_train)
    m = ~np.isnan(r)
    if weights is None:
        return float(np.mean(r[m]))
    w = weights[m] / weights[m].sum()
    return float(np.sum(w * r[m]))


def pinball(y, q_pred, qs) -> np.ndarray:
    """Mean pinball loss per quantile level (raw units)."""
    qs = np.asarray(qs)
    diff = y[:, :, None] - q_pred
    return np.maximum(qs * diff, (qs - 1) * diff).mean(axis=(0, 1))


def scaled_pinball(y, q_pred, qs, y_train) -> float:
    """Pinball averaged over levels, each series scaled by naive one-step MAE (M5 SPL style)."""
    scale = np.mean(np.abs(np.diff(y_train, axis=1)), axis=1)
    ok = scale > EPS
    qs = np.asarray(qs)
    diff = y[ok][:, :, None] - q_pred[ok]
    loss = np.maximum(qs * diff, (qs - 1) * diff).mean(axis=(1, 2))
    return float(np.mean(loss / scale[ok]))


def coverage(y, lo, hi) -> float:
    return float(np.mean((y >= lo) & (y <= hi)))


def quantile_calibration(y, q_pred, qs) -> np.ndarray:
    """Observed share of actuals <= predicted quantile (ideal: equals nominal level)."""
    return (y[:, :, None] <= q_pred).mean(axis=(0, 1))
