"""Stockout-risk ranking (Q3) from a status-quo policy simulation + forward-looking probability."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from .inventory.scenarios import build_cost_params, model_inputs
from .inventory.simulator import SimConfig, simulate

STATUS_QUO = dict(model="snaive", service_level=0.90, lead_time=7)


def rank_risk(res, ds, fwd_mu, fwd_sigma, horizon_days=14):
    """Rows per series. ``fwd_mu/fwd_sigma`` are [S, >=horizon_days] forecasts for the days after the backtest."""
    cp = build_cost_params(res, ds.dim)
    mu, sg = model_inputs(res, STATUS_QUO["model"])
    out = simulate(res["actual"], mu, sg, cp, SimConfig(service_level=STATUS_QUO["service_level"],
                                                        lead_time=STATUS_QUO["lead_time"]))
    T = out["T"]
    position = out["end_on_hand"] + out["end_on_order"]
    d_mu = fwd_mu[:, :horizon_days].sum(axis=1)
    d_sd = np.sqrt((fwd_sigma[:, :horizon_days] ** 2).sum(axis=1))
    p_out = 1 - norm.cdf((position - d_mu) / np.maximum(d_sd, 1e-6))
    hist = ds.Y[:, -90:]
    df = pd.DataFrame(dict(
        series_id=ds.series_ids, item_id=ds.dim.item_id, store_id=ds.dim.store_id, cat_id=ds.dim.cat_id,
        stockout_day_rate=out["stockout_days"] / T, cycle_stockout_rate=out["cycle_stockout"],
        lost_units=out["lost"], lost_sales_cost=out["lost_cost"], avg_daily_demand=hist.mean(axis=1),
        demand_cv=hist.std(axis=1) / np.maximum(hist.mean(axis=1), 1e-9), zero_share=(hist == 0).mean(axis=1),
        position_units=position, days_of_cover=position / np.maximum(fwd_mu[:, :14].mean(axis=1), 1e-6),
        p_stockout_next_14d=p_out))
    score = 0.4 * df.p_stockout_next_14d.rank(pct=True) + 0.3 * df.lost_sales_cost.rank(pct=True) \
        + 0.3 * df.stockout_day_rate.rank(pct=True)
    df["risk_score"] = (100 * score).round(1)
    return df.sort_values("risk_score", ascending=False).reset_index(drop=True)
