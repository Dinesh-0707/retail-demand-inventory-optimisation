"""Periodic-review order-up-to (R, S) inventory simulator, vectorised over series.

Policy (re-evaluated every ``review_period`` days):
    S_t = sum_{k in protection interval} mu_k  +  z * sqrt(sum sigma_k^2),   z = Phi^-1(service_level)
    protection interval = lead_time + review_period days;  order = max(0, S_t - inventory_position)
Lost sales (no backorders). Forecast inputs (mu, sigma) come from any model; ``oracle`` uses realised demand.
Realised lead time can differ from the planned one (``lt_cv``) and demand can be shocked (``demand_shock``)
to stress-test decisions. Costs: holding, lost-sales (margin + goodwill), fixed order cost.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.stats import norm

from ..config import CATEGORY_COSTS, GOODWILL_FRAC, ORDER_COST, QUANTILES


@dataclass
class SimConfig:
    service_level: float = 0.95
    lead_time: int = 7
    review_period: int = 7
    lt_cv: float = 0.0            # coefficient of variation of realised lead time
    demand_shock: float = 1.0     # multiplies realised demand (unforecast uplift/drop)
    seed: int = 0


@dataclass
class CostParams:
    unit_cost: np.ndarray         # [S] cost per unit
    price: np.ndarray             # [S] mean selling price
    hold_rate: np.ndarray         # [S] annual holding rate on unit cost
    goodwill: float = GOODWILL_FRAC
    order_cost: float = ORDER_COST

    @property
    def lost_unit_cost(self):
        return (self.price - self.unit_cost) + self.goodwill * self.price


def cost_params(cat_ids, price_mean) -> CostParams:
    cr = np.array([CATEGORY_COSTS[c]["cost_ratio"] for c in cat_ids])
    hr = np.array([CATEGORY_COSTS[c]["hold_rate"] for c in cat_ids])
    return CostParams(unit_cost=cr * price_mean, price=np.asarray(price_mean), hold_rate=hr)


def sigma_from_quantiles(q, quantiles=QUANTILES, mu=None):
    """Daily sigma from the 5-95% spread of a model's quantile forecast, floored at a Poisson-like minimum."""
    qs = list(quantiles)
    sig = (q[:, :, qs.index(0.95)] - q[:, :, qs.index(0.05)]) / (2 * 1.6449)
    if mu is not None:
        sig = np.maximum(sig, 0.5 * np.sqrt(np.maximum(mu, 0.05)))
    return sig


def _extend(a, extra):
    """Pad forecasts beyond the window by repeating the last week (policies look ahead L+R days)."""
    idx = a.shape[1] - 7 + (np.arange(extra) % 7)
    return np.concatenate([a, a[:, idx]], axis=1)


def simulate(actual, mu, sigma, cp: CostParams, cfg: SimConfig):
    """actual/mu/sigma: [S, T]. Returns dict of per-series arrays plus end-state."""
    S, T = actual.shape
    L, R = cfg.lead_time, cfg.review_period
    P = L + R
    mu_e, sg_e = _extend(mu, P + 1), _extend(sigma, P + 1)
    cmu = np.concatenate([np.zeros((S, 1)), np.cumsum(mu_e, axis=1)], axis=1)
    cvar = np.concatenate([np.zeros((S, 1)), np.cumsum(sg_e ** 2, axis=1)], axis=1)
    z = norm.ppf(min(max(cfg.service_level, 1e-6), 1 - 1e-6))
    rng = np.random.default_rng(cfg.seed)
    demand = actual * cfg.demand_shock

    def order_up_to(t):
        return (cmu[:, t + P] - cmu[:, t]) + z * np.sqrt(cvar[:, t + P] - cvar[:, t])

    arrivals = np.zeros((S, T + 4 * max(L, 1) + 8))
    on_hand = order_up_to(0).copy()                    # start the horizon fully stocked at policy level
    on_order = np.zeros(S)
    sold = np.zeros(S); lost = np.zeros(S); stock_days = np.zeros(S); inv_sum = np.zeros(S)
    n_orders = np.zeros(S); units_ordered = np.zeros(S)
    cyc_flag = np.zeros(S, bool); cyc_out = np.zeros(S); n_cyc = 0
    for t in range(T):
        rec = arrivals[:, t]
        on_hand += rec; on_order -= rec
        if t % R == 0:
            if t > 0:
                cyc_out += cyc_flag; n_cyc += 1; cyc_flag[:] = False
            q = np.maximum(order_up_to(t) - (on_hand + on_order), 0.0)
            if cfg.lt_cv > 0:
                lt = np.clip(np.rint(L * (1 + cfg.lt_cv * rng.standard_normal(S))), 1, 3 * L).astype(int)
            else:
                lt = np.full(S, L)
            m = q > 1e-9
            arrivals[np.where(m)[0], t + lt[m]] += q[m]
            on_order += q; n_orders += m; units_ordered += q
        s = np.minimum(on_hand, demand[:, t])
        l = demand[:, t] - s
        on_hand = on_hand - s
        sold += s; lost += l; stock_days += (l > 1e-9); cyc_flag |= (l > 1e-9); inv_sum += on_hand
    cyc_out += cyc_flag; n_cyc += 1
    tot_demand = demand.sum(axis=1)
    hold = inv_sum * cp.unit_cost * cp.hold_rate / 365.0
    lostc = lost * cp.lost_unit_cost
    ordc = n_orders * cp.order_cost
    return dict(demand=tot_demand, sold=sold, lost=lost, stockout_days=stock_days, avg_inventory=inv_sum / T,
                hold_cost=hold, lost_cost=lostc, order_cost=ordc, total_cost=hold + lostc + ordc,
                n_orders=n_orders, units_ordered=units_ordered, cycle_stockout=cyc_out / n_cyc,
                end_on_hand=on_hand, end_on_order=on_order, T=T)


def summarise(res, mask=None):
    """Aggregate per-series results into portfolio KPIs (optionally for a boolean series mask)."""
    m = np.ones_like(res["demand"], bool) if mask is None else mask
    g = lambda k: float(res[k][m].sum())
    T = res["T"]
    return dict(
        fill_rate=g("sold") / max(g("demand"), 1e-9),
        stockout_day_rate=g("stockout_days") / (m.sum() * T),
        cycle_service_level=1 - float(res["cycle_stockout"][m].mean()),
        avg_inventory_units=float(res["avg_inventory"][m].sum()),
        lost_units=g("lost"), hold_cost=g("hold_cost"), lost_cost=g("lost_cost"),
        order_cost=g("order_cost"), total_cost=g("total_cost"),
    )


def newsvendor_service_level(cp: CostParams, review_period=7):
    """Cost-optimal cycle service level per series: Cu / (Cu + Co) with Co = holding cost over one cycle."""
    cu = cp.lost_unit_cost
    co = cp.unit_cost * cp.hold_rate * review_period / 365.0
    return cu / (cu + co)


def policy_levels(mu, sigma, service_level, lead_time, review_period=7):
    """Closed-form policy for one forecast window (per series): reorder point, safety stock, order-up-to."""
    P = lead_time + review_period
    z = norm.ppf(service_level)
    mu_l, var_l = mu[:, :lead_time].sum(axis=1), (sigma[:, :lead_time] ** 2).sum(axis=1)
    mu_p, var_p = mu[:, :P].sum(axis=1), (sigma[:, :P] ** 2).sum(axis=1)
    return dict(reorder_point=mu_l + z * np.sqrt(var_l), safety_stock=z * np.sqrt(var_l),
                order_up_to=mu_p + z * np.sqrt(var_p), lead_time_demand=mu_l, z=float(z))
