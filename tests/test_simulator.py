import numpy as np

from rdie.inventory.simulator import CostParams, SimConfig, newsvendor_service_level, policy_levels, simulate, summarise

S, T = 50, 84
rng = np.random.default_rng(0)
LAM = rng.uniform(1, 6, S)
ACTUAL = rng.poisson(LAM[:, None], (S, T)).astype(float)
MU = np.repeat(LAM[:, None], T, axis=1)
SIG = np.sqrt(MU)
CP = CostParams(unit_cost=np.full(S, 6.0), price=np.full(S, 10.0), hold_rate=np.full(S, 0.3))


def run(**kw):
    return simulate(ACTUAL, MU, SIG, CP, SimConfig(**kw))


def test_conservation_and_nonnegative():
    r = run(service_level=0.9)
    assert np.allclose(r["sold"] + r["lost"], r["demand"])
    assert (r["sold"] <= r["demand"] + 1e-9).all() and (r["avg_inventory"] >= 0).all()
    assert np.allclose(r["total_cost"], r["hold_cost"] + r["lost_cost"] + r["order_cost"])


def test_higher_service_level_means_more_stock_and_fewer_lost_sales():
    lo, hi = summarise(run(service_level=0.80)), summarise(run(service_level=0.99))
    assert hi["avg_inventory_units"] > lo["avg_inventory_units"]
    assert hi["fill_rate"] > lo["fill_rate"] and hi["lost_units"] < lo["lost_units"]
    assert hi["hold_cost"] > lo["hold_cost"]


def test_longer_lead_time_hurts_service_for_same_policy_when_demand_shocked():
    short = summarise(run(service_level=0.95, lead_time=2, demand_shock=1.3))
    long = summarise(run(service_level=0.95, lead_time=14, demand_shock=1.3))
    assert long["fill_rate"] <= short["fill_rate"] + 1e-9


def test_oracle_never_stocks_out():
    r = simulate(ACTUAL, ACTUAL, np.zeros_like(ACTUAL), CP, SimConfig(service_level=0.95, lead_time=7))
    assert r["lost"].sum() == 0


def test_demand_shock_increases_lost_sales_and_is_reproducible():
    a, b = run(demand_shock=1.0), run(demand_shock=1.3)
    assert b["lost"].sum() > a["lost"].sum()
    assert np.allclose(run(lt_cv=0.4, seed=3)["total_cost"], run(lt_cv=0.4, seed=3)["total_cost"])


def test_policy_levels_formula_and_newsvendor():
    p = policy_levels(MU[:1], SIG[:1], 0.975, 7, 7)
    z = 1.959964
    assert np.isclose(p["safety_stock"][0], z * np.sqrt((SIG[0, :7] ** 2).sum()), rtol=1e-4)
    assert np.isclose(p["reorder_point"][0], MU[0, :7].sum() + p["safety_stock"][0])
    cr = newsvendor_service_level(CP)
    assert ((cr > 0.5) & (cr < 1)).all()
