"""Scenario grid: model x service level x lead time x demand/lead-time stress."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .simulator import SimConfig, cost_params, sigma_from_quantiles, simulate, summarise

SERVICE_LEVELS = [0.50, 0.80, 0.90, 0.95, 0.98, 0.99, 0.995, 0.999]
LEAD_TIMES = [2, 7, 14]
STRESS = {
    "base": dict(demand_shock=1.0, lt_cv=0.0),
    "demand +20%": dict(demand_shock=1.2, lt_cv=0.0),
    "demand -20%": dict(demand_shock=0.8, lt_cv=0.0),
    "lead time variability (CV 0.4)": dict(demand_shock=1.0, lt_cv=0.4),
    "combined stress": dict(demand_shock=1.2, lt_cv=0.4),
}
SIM_MODELS = ["snaive", "savg4", "ets", "lgbm", "lgbm_recon", "oracle"]


def model_inputs(res, model):
    """(mu, sigma) panels [S,T] for the simulator. Oracle = perfect foresight, zero uncertainty."""
    if model == "oracle":
        return res["actual"].astype(float), np.zeros_like(res["actual"], dtype=float)
    p = res["P"][model]
    return p["mu"], sigma_from_quantiles(p["q"], res["quantiles"], p["mu"])


def build_cost_params(res, dim):
    return cost_params(dim.cat_id.to_numpy(), res["price"].mean(axis=1))


def run_grid(res, dim, models=SIM_MODELS, service_levels=SERVICE_LEVELS, lead_times=LEAD_TIMES, stress=STRESS):
    cp = build_cost_params(res, dim)
    cats = dim.cat_id.to_numpy()
    rows = []
    for model in models:
        mu, sg = model_inputs(res, model)
        for sname, sp in stress.items():
            for L in lead_times:
                for sl in service_levels:
                    cfg = SimConfig(service_level=sl, lead_time=L, **sp)
                    out = simulate(res["actual"], mu, sg, cp, cfg)
                    for scope, mask in [("ALL", None)] + [(c, cats == c) for c in sorted(set(cats))]:
                        rows.append(dict(model=model, scenario=sname, lead_time=L, service_level=sl, scope=scope,
                                         **summarise(out, mask)))
    return pd.DataFrame(rows)
