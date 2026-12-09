"""Rolling-origin backtest: 3 consecutive 28-day windows, models refit at each origin."""
from __future__ import annotations

import time

import numpy as np

from ..config import HORIZON, N_FOLDS, OUT, QUANTILES
from . import baselines, lgbm
from .data import Dataset
from .hierarchy import build_summing_matrix, reconcile

MODEL_LABELS = {
    "snaive": "Seasonal naive", "savg4": "Seasonal avg (4 wk)", "ets": "ETS (Holt-Winters)",
    "lgbm": "LightGBM", "lgbm_recon": "LightGBM + WLS reconciliation",
}


def run(ds: Dataset, n_estimators=200, n_folds=N_FOLDS, h=HORIZON, quantiles=QUANTILES, verbose=True):
    S, N = ds.S, ds.n_days
    T = n_folds * h
    first = N - T                                   # 0-based index of first test day
    Smat, levels, names = build_summing_matrix(ds.dim)
    n_up = Smat.shape[0] - S
    Yagg = Smat @ ds.Y
    nq = len(quantiles)
    P = {m: dict(mu=np.zeros((S, T)), q=np.zeros((S, T, nq))) for m in MODEL_LABELS}
    agg_ets = np.zeros((Smat.shape[0] - S, T))
    recon_ols = np.zeros((S, T))
    timing = {}
    for k in range(n_folds):
        a = first + k * h                           # 0-based start of window; train uses days < a
        sl = slice(k * h, (k + 1) * h)
        t0 = time.time()
        P["snaive"]["mu"][:, sl], P["snaive"]["q"][:, sl] = baselines.seasonal_naive(ds.Y, a, h)
        P["savg4"]["mu"][:, sl], P["savg4"]["q"][:, sl] = baselines.seasonal_avg4(ds.Y, a, h)
        P["ets"]["mu"][:, sl], P["ets"]["q"][:, sl] = baselines.ets(ds.Y, a, h)
        agg_ets[:, sl], _ = baselines.ets_aggregate(Yagg[:n_up], a, h)
        timing[f"baselines_fold{k}"] = time.time() - t0
        t0 = time.time()
        train = ds.train_rows(a)                    # d_idx <= a  (1-based) == array indices < a
        test = ds.rows(a + 1, a + h)
        point, qm = lgbm.fit_models(train, n_estimators, quantiles)
        mu, q = lgbm.predict(point, qm, test, S, h, quantiles)
        P["lgbm"]["mu"][:, sl], P["lgbm"]["q"][:, sl] = mu, q
        timing[f"lgbm_fold{k}"] = time.time() - t0
        # hierarchical reconciliation: ETS on upper nodes + LightGBM bottom -> coherent bottom forecasts
        base = np.vstack([agg_ets[:, sl], mu])
        rb = np.maximum(reconcile(Smat, base, "wls"), 0.0)
        ro = np.maximum(reconcile(Smat, base, "ols"), 0.0)
        recon_ols[:, sl] = ro
        P["lgbm_recon"]["mu"][:, sl] = rb
        P["lgbm_recon"]["q"][:, sl] = np.maximum(np.sort(q + (rb - mu)[:, :, None], axis=2), 0.0)
        if verbose:
            print(f"fold {k}: " + ", ".join(f"{n}={v:.0f}s" for n, v in timing.items() if n.endswith(f"fold{k}")))
    actual = ds.Y[:, first:N]
    price = ds.P[:, first:N]
    return dict(P=P, actual=actual, price=price, first=first, h=h, n_folds=n_folds, quantiles=np.array(quantiles),
                agg_ets=agg_ets, recon_ols=recon_ols, timing=timing)


def save(res, path=OUT / "backtest_panel.npz"):
    flat = {f"{m}__mu": v["mu"] for m, v in res["P"].items()}
    flat.update({f"{m}__q": v["q"] for m, v in res["P"].items()})
    flat.update(actual=res["actual"], price=res["price"], first=res["first"], h=res["h"],
                quantiles=res["quantiles"], agg_ets=res["agg_ets"], recon_ols=res["recon_ols"])
    np.savez_compressed(path, **flat)


def load(path=OUT / "backtest_panel.npz"):
    z = np.load(path)
    P = {m: dict(mu=z[f"{m}__mu"], q=z[f"{m}__q"]) for m in MODEL_LABELS}
    return dict(P=P, actual=z["actual"], price=z["price"], first=int(z["first"]), h=int(z["h"]),
                quantiles=z["quantiles"], agg_ets=z["agg_ets"], recon_ols=z["recon_ols"],
                n_folds=z["actual"].shape[1] // int(z["h"]))
