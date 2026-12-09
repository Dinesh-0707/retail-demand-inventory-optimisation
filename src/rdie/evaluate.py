"""Accuracy/uncertainty tables from a backtest result."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import metrics as M
from .forecasting.backtest import MODEL_LABELS
from .forecasting.hierarchy import build_summing_matrix, wape_by_level


def _row(model, scope, y, p, y_train, qs, w):
    mu, q = p["mu"], p["q"]
    lo90, hi90 = q[:, :, list(qs).index(0.05)], q[:, :, list(qs).index(0.95)]
    lo80, hi80 = q[:, :, list(qs).index(0.10)], q[:, :, list(qs).index(0.90)]
    return dict(model=model, label=MODEL_LABELS[model], scope=scope, wape=M.wape(y, mu), mae=M.mae(y, mu),
                bias=M.bias(y, mu), rmsse=M.rmsse(y, mu, y_train), wrmsse=M.rmsse(y, mu, y_train, w),
                pinball=float(M.pinball(y, q, qs).mean()), spl=M.scaled_pinball(y, q, qs, y_train),
                cov80=M.coverage(y, lo80, hi80), cov90=M.coverage(y, lo90, hi90))


def accuracy_tables(res, ds):
    qs, h, first = list(res["quantiles"]), res["h"], res["first"]
    Y = res["actual"]
    cat = ds.dim.cat_id.to_numpy()
    rows = []
    for m, p in res["P"].items():
        for scope in ["overall"] + [f"fold{k + 1}" for k in range(res["n_folds"])] + sorted(set(cat)):
            if scope == "overall":
                idx, tsl, a = np.arange(ds.S), slice(None), first
            elif scope.startswith("fold"):
                k = int(scope[-1]) - 1
                idx, tsl, a = np.arange(ds.S), slice(k * h, (k + 1) * h), first + k * h
            else:
                idx, tsl, a = np.where(cat == scope)[0], slice(None), first
            w = (ds.P[idx, a - 28:a] * ds.Y[idx, a - 28:a]).sum(axis=1)       # revenue weights, last 28 train days
            sub = dict(mu=p["mu"][idx][:, tsl], q=p["q"][idx][:, tsl])
            rows.append(_row(m, scope, Y[idx][:, tsl], sub, ds.Y[idx, :a], qs, w))
    acc = pd.DataFrame(rows)
    calib = pd.DataFrame({m: M.quantile_calibration(Y, p["q"], qs) for m, p in res["P"].items()},
                         index=qs).rename_axis("nominal").reset_index()
    return acc, calib


def hierarchy_table(res, ds):
    Smat, levels, _ = build_summing_matrix(ds.dim)
    Y = res["actual"]
    out = {}
    for m in ["snaive", "savg4", "ets", "lgbm", "lgbm_recon"]:
        out[f"{m} (bottom-up)"] = wape_by_level(Smat, levels, Y, res["P"][m]["mu"])
    out["lgbm_recon_ols (bottom-up)"] = wape_by_level(Smat, levels, Y, res["recon_ols"])
    # direct ETS on aggregate nodes (not coherent with bottom) - upper levels only
    n_up = Smat.shape[0] - ds.S
    Ya = (Smat @ Y)[:n_up]
    d = {}
    for lv in dict.fromkeys(levels[:n_up]):
        idx = [i for i, l in enumerate(levels[:n_up]) if l == lv]
        d[lv] = float(np.abs(Ya[idx] - res["agg_ets"][idx]).sum() / Ya[idx].sum())
    out["ets (direct on aggregate)"] = d
    return pd.DataFrame(out).T.rename_axis("method").reset_index()
