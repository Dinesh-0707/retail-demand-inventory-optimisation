import numpy as np
import pandas as pd
import pytest

from rdie import data_gen, sqlrun
from rdie.forecasting.data import Dataset
from rdie.forecasting.hierarchy import build_summing_matrix, reconcile


@pytest.fixture(scope="module")
def ds(tmp_path_factory):
    raw = tmp_path_factory.mktemp("raw")
    data_gen.generate(raw, n_items=10, n_days=500, seed=1)
    con = sqlrun.build_database(raw, tmp_path_factory.mktemp("db") / "t.duckdb")
    return Dataset(con)


def test_m5_schema(tmp_path):
    data_gen.generate(tmp_path, n_items=5, n_days=60, seed=0)
    sales = pd.read_csv(tmp_path / "sales_train_evaluation.csv")
    assert list(sales.columns[:6]) == ["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"]
    assert sales.columns[6] == "d_1" and (sales.iloc[:, 6:] >= 0).all().all()
    cal = pd.read_csv(tmp_path / "calendar.csv"); assert len(cal) == 60 + 28
    assert {"wm_yr_wk", "event_name_1", "snap_CA"} <= set(cal.columns)
    assert {"store_id", "item_id", "wm_yr_wk", "sell_price"} == set(pd.read_csv(tmp_path / "sell_prices.csv").columns)


def test_generator_is_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    data_gen.generate(a, n_items=5, n_days=40, seed=3); data_gen.generate(b, n_items=5, n_days=40, seed=3)
    assert (a / "sales_train_evaluation.csv").read_text() == (b / "sales_train_evaluation.csv").read_text()


def test_features_have_no_leakage(ds):
    """Every sales-derived feature must equal a value computed ONLY from days <= d-28."""
    f = ds.features
    s = f[f.series_id == ds.series_ids[0]].set_index("d_idx")
    d = 300
    y = s.sales
    assert s.loc[d, "lag_28"] == y.loc[d - 28]
    assert np.isclose(s.loc[d, "rmean_7"], y.loc[d - 34:d - 28].mean())
    assert np.isclose(s.loc[d, "rmean_28"], y.loc[d - 55:d - 28].mean())
    assert np.isclose(s.loc[d, "dow_mean_4"], np.mean([y.loc[d - k] for k in (28, 35, 42, 49)]))


def test_future_rows_exist_without_sales(ds):
    f = ds.features
    fut = f[f.d_idx > ds.n_days]
    assert fut.sales.isna().all() and len(fut) == 28 * ds.S
    assert fut.lag_28.notna().all()                    # production forecast is computable from history
    assert fut.sell_price.notna().all()


def test_hierarchy_summing_and_reconciliation_is_coherent(ds):
    S, levels, names = build_summing_matrix(ds.dim)
    assert S.shape[1] == ds.S and levels[0] == "total" and S[0].sum() == ds.S
    Y = ds.Y[:, -10:]
    base = S @ Y + np.random.default_rng(0).normal(0, 1, (S.shape[0], 10))
    for m in ("ols", "wls"):
        b = reconcile(S, base, m)
        coherent = S @ b
        assert np.allclose(coherent[0], b.sum(axis=0))      # total equals sum of bottom
    # perfect base forecasts are unchanged by reconciliation
    assert np.allclose(reconcile(S, S @ Y, "wls"), Y)
