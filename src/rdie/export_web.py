"""Exports pipeline results as static JSON for the React/GitHub-Pages dashboard (no backend needed)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .config import CATEGORY_COSTS, GOODWILL_FRAC, HORIZON, ORDER_COST, OUT, QUANTILES, WEB_DATA
from .forecasting import backtest
from .forecasting.backtest import MODEL_LABELS
from .forecasting.data import Dataset
from .inventory.scenarios import build_cost_params, model_inputs
from .inventory.simulator import SimConfig, simulate
from .sqlrun import connect

SIM_MODELS = ["snaive", "savg4", "ets", "lgbm", "lgbm_recon"]


def _r(a, n=2):
    return np.round(np.asarray(a, dtype=float), n).tolist()


def _dump(obj, name):
    (WEB_DATA / name).write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False), encoding="utf-8")


def _clean(df):
    return json.loads(df.replace({np.nan: None}).to_json(orient="records"))


def export_all():
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    con = connect(); ds = Dataset(con); res = backtest.load()
    fwd = np.load(OUT / "forward.npz")
    cp = build_cost_params(res, ds.dim)
    N, first, T = ds.n_days, res["first"], res["actual"].shape[1]
    dates = con.sql("SELECT d_idx, strftime(date, '%Y-%m-%d') d FROM dim_calendar ORDER BY d_idx").df().set_index("d_idx").d
    qi = {q: i for i, q in enumerate(QUANTILES)}
    HIST = 112

    series = []
    for s, sid in enumerate(ds.series_ids):
        d = ds.dim.iloc[s]
        e = dict(id=sid, item=d.item_id, store=d.store_id, cat=d.cat_id, dept=d.dept_id,
                 price=round(float(cp.price[s]), 2), cost=round(float(cp.unit_cost[s]), 2),
                 hist=ds.Y[s, first - HIST:first].astype(int).tolist(), actual=res["actual"][s].astype(int).tolist(),
                 bt={}, fwd=dict(mu=_r(fwd["mu"][s]), **{f"q{int(q*100):02d}": _r(fwd["q"][s, :, qi[q]]) for q in (0.05, 0.1, 0.5, 0.9, 0.95)}))
        for m in SIM_MODELS:
            mu, sg = model_inputs(res, m)
            e["bt"][m] = dict(mu=_r(mu[s]), sd=_r(sg[s]))
        q = res["P"]["lgbm"]["q"][s]
        e["bt_q"] = {f"q{int(x*100):02d}": _r(q[:, qi[x]]) for x in (0.05, 0.1, 0.5, 0.9, 0.95)}
        series.append(e)
    _dump(series, "series.json")

    acc = pd.read_csv(OUT / "accuracy.csv"); cal = pd.read_csv(OUT / "calibration.csv"); hier = pd.read_csv(OUT / "hierarchy.csv")
    _dump(dict(accuracy=_clean(acc.round(4)), calibration=_clean(cal.round(4)), hierarchy=_clean(hier.round(4))), "accuracy.json")
    g = pd.read_csv(OUT / "sim_grid.csv")
    g = g[["model", "scenario", "lead_time", "service_level", "scope", "fill_rate", "stockout_day_rate", "cycle_service_level",
           "avg_inventory_units", "hold_cost", "lost_cost", "order_cost", "total_cost"]]
    _dump(_clean(g.round(4)), "sim_grid.json")
    risk = pd.read_csv(OUT / "risk.csv")
    _dump(_clean(risk.round(4)), "risk.json")
    timing = json.loads((OUT / "timing.json").read_text())

    # parity fixture: lets the JS simulator be checked against the Python one (node dashboard/scripts/parity.mjs)
    parity = []
    for model, sl, L, sp in [("lgbm", 0.95, 7, {}), ("snaive", 0.9, 14, dict(demand_shock=1.2)), ("ets", 0.98, 2, {})]:
        mu, sg = model_inputs(res, model)
        for s in (0, 57, 311):
            out = simulate(res["actual"][s:s+1], mu[s:s+1], sg[s:s+1],
                           type(cp)(cp.unit_cost[s:s+1], cp.price[s:s+1], cp.hold_rate[s:s+1]), SimConfig(service_level=sl, lead_time=L, **sp))
            parity.append(dict(series=ds.series_ids[s], model=model, sl=sl, lt=L, shock=sp.get("demand_shock", 1.0),
                               fill=float(out["sold"][0] / out["demand"][0]), total=float(out["total_cost"][0]),
                               hold=float(out["hold_cost"][0]), lost=float(out["lost_cost"][0])))
    _dump(parity, "parity.json")

    meta = dict(generated=datetime.now(timezone.utc).strftime("%Y-%m-%d"), n_series=ds.S, n_items=int(ds.dim.item_id.nunique()),
                n_stores=int(ds.dim.store_id.nunique()), horizon=HORIZON, backtest_days=T, folds=res["n_folds"],
                hist_start=dates[first - HIST + 1], bt_start=dates[first + 1], fwd_start=dates[N + 1], fwd_end=dates[N + HORIZON],
                models={m: MODEL_LABELS[m] for m in MODEL_LABELS}, sim_models=SIM_MODELS, quantiles=QUANTILES,
                costs=dict(categories=CATEGORY_COSTS, goodwill=GOODWILL_FRAC, order_cost=ORDER_COST),
                data_note="Synthetic data in the exact M5 (Walmart) schema; swap in real M5 CSVs to reproduce on real data.",
                timing_seconds=round(sum(timing.values())))
    _dump(meta, "meta.json")
    print("web data written to", WEB_DATA)
