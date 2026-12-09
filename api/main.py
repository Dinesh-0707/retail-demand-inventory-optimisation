"""FastAPI service for forecasts, replenishment policy and what-if simulation.

Run:  uvicorn api.main:app --reload      (after `python -m rdie.pipeline`)
"""
from __future__ import annotations

import functools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rdie.config import OUT, QUANTILES  # noqa: E402
from rdie.forecasting import backtest  # noqa: E402
from rdie.inventory.scenarios import SIM_MODELS, build_cost_params, model_inputs  # noqa: E402
from rdie.inventory.simulator import SimConfig, policy_levels, sigma_from_quantiles, simulate, summarise  # noqa: E402

app = FastAPI(title="Retail Demand & Inventory Engine", version="0.1.0",
              description="Synthetic M5-format data - see docs/model_card.md before using outputs for real decisions.")


@functools.lru_cache(maxsize=1)
def store():
    fwd = np.load(OUT / "forward.npz")
    res = backtest.load()
    risk = pd.read_csv(OUT / "risk.csv")
    ids = pd.read_csv(OUT / "forecast_next28.csv", usecols=["series_id"]).series_id.drop_duplicates().tolist()
    dim = pd.DataFrame({"series_id": ids})
    parts = dim.series_id.str.replace("_evaluation", "").str.rsplit("_", n=2, expand=True)
    dim["store_id"] = parts[1] + "_" + parts[2]; dim["item_id"] = parts[0]; dim["cat_id"] = dim.item_id.str.split("_").str[0]
    return dict(fwd=fwd, res=res, risk=risk, dim=dim, idx={s: i for i, s in enumerate(ids)},
                cp=build_cost_params(res, dim))


def _i(series_id):
    st = store()
    if series_id not in st["idx"]:
        raise HTTPException(404, f"unknown series_id {series_id}")
    return st["idx"][series_id]


@app.get("/health")
def health():
    st = store()
    return {"status": "ok", "series": len(st["idx"]), "backtest_days": int(st["res"]["actual"].shape[1])}


@app.get("/series")
def list_series(cat: str | None = None, store_id: str | None = None, limit: int = Query(50, le=500)):
    d = store()["dim"]
    if cat: d = d[d.cat_id == cat]
    if store_id: d = d[d.store_id == store_id]
    return d.head(limit).to_dict("records")


@app.get("/forecast/{series_id}")
def forecast(series_id: str):
    st = store(); i = _i(series_id); f = st["fwd"]
    return {"series_id": series_id, "horizon_days": f["mu"].shape[1], "mean": f["mu"][i].round(3).tolist(),
            "quantiles": {str(q): f["q"][i, :, k].round(3).tolist() for k, q in enumerate(QUANTILES)}}


@app.get("/policy/{series_id}")
def policy(series_id: str, service_level: float = Query(0.95, gt=0.5, lt=0.9999), lead_time: int = Query(7, ge=1, le=21),
           review_period: int = Query(7, ge=1, le=14)):
    st = store(); i = _i(series_id); f = st["fwd"]
    if lead_time + review_period > f["mu"].shape[1]:
        raise HTTPException(422, "lead_time + review_period exceeds forecast horizon (28)")
    mu = f["mu"][i:i + 1]; sg = sigma_from_quantiles(f["q"][i:i + 1], QUANTILES, mu)
    p = policy_levels(mu, sg, service_level, lead_time, review_period)
    return {"series_id": series_id, "service_level": service_level, "lead_time": lead_time, "review_period": review_period,
            **{k: round(float(v[0]), 2) for k, v in p.items() if k != "z"}, "z": round(p["z"], 3)}


@app.get("/risk")
def risk(top: int = Query(20, le=400), cat: str | None = None):
    r = store()["risk"]
    if cat: r = r[r.cat_id == cat]
    return r.head(top).round(4).to_dict("records")


class SimRequest(BaseModel):
    model: str = "lgbm"
    series_id: str | None = None
    service_level: float = Field(0.95, gt=0.5, lt=0.9999)
    lead_time: int = Field(7, ge=1, le=21)
    review_period: int = Field(7, ge=1, le=14)
    demand_shock: float = Field(1.0, gt=0.0, le=3.0)
    lt_cv: float = Field(0.0, ge=0.0, le=1.0)


@app.post("/simulate")
def run_sim(req: SimRequest):
    st = store(); res = st["res"]
    if req.model not in SIM_MODELS:
        raise HTTPException(422, f"model must be one of {SIM_MODELS}")
    mu, sg = model_inputs(res, req.model)
    cp, actual = st["cp"], res["actual"]
    mask = None
    if req.series_id:
        i = _i(req.series_id)
        sl = slice(i, i + 1)
        from rdie.inventory.simulator import CostParams
        cp = CostParams(cp.unit_cost[sl], cp.price[sl], cp.hold_rate[sl]); mu, sg, actual = mu[sl], sg[sl], actual[sl]
    out = simulate(actual, mu, sg, cp, SimConfig(req.service_level, req.lead_time, req.review_period, req.lt_cv, req.demand_shock))
    return {k: round(v, 4) for k, v in summarise(out, mask).items()}
