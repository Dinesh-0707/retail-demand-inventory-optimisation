"""Loads the feature table and wide arrays from DuckDB."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import MIN_TRAIN_IDX

FEATURES = [
    "cat_code", "dept_code", "store_code", "state_code", "item_code",
    "wday", "month", "dom", "woy", "is_event", "event_code", "snap", "sell_price",
    "lag_28", "lag_35", "lag_42", "lag_49", "lag_56", "lag_364", "dow_mean_4",
    "rmean_7", "rmean_28", "rmean_91", "rstd_28", "rzero_28",
    "price_ratio_91", "price_chg_7", "price_vs_max_365",
]
CATEGORICAL = ["cat_code", "dept_code", "store_code", "state_code", "item_code"]


class Dataset:
    def __init__(self, con):
        self.dim = con.sql("SELECT * FROM dim_series ORDER BY series_id").df()
        self.series_ids = self.dim.series_id.tolist()
        self.n_days = int(con.execute("SELECT n_days FROM meta").fetchall()[0][0])
        self.n_cal = int(con.execute("SELECT n_cal_days FROM meta").fetchall()[0][0])
        f = con.sql("SELECT * FROM features ORDER BY series_id, d_idx").df()
        for col, name in [("cat_id", "cat_code"), ("dept_id", "dept_code"), ("store_id", "store_code"),
                          ("state_id", "state_code"), ("item_id", "item_code")]:
            f[name] = f[col].astype("category").cat.codes.astype("int32")
        f["event_code"] = f["event_type_1"].astype("category").cat.codes.astype("int32")
        self.features = f
        S = len(self.series_ids)
        self.Y = f.loc[f.d_idx <= self.n_days, "sales"].to_numpy().reshape(S, self.n_days)
        self.P = f["sell_price"].to_numpy().reshape(S, self.n_cal)     # price incl. future days
        self.S = S

    def rows(self, d_lo: int, d_hi: int) -> pd.DataFrame:
        """Feature rows for days d_lo..d_hi inclusive (1-based d_idx), ordered series-major."""
        f = self.features
        return f[(f.d_idx >= d_lo) & (f.d_idx <= d_hi)]

    def train_rows(self, last_day: int) -> pd.DataFrame:
        r = self.rows(MIN_TRAIN_IDX, last_day)
        return r[r.sales.notna()]
