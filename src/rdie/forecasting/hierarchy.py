"""Product/store hierarchy: summing matrix, aggregation and forecast reconciliation."""
from __future__ import annotations

import numpy as np
import pandas as pd

LEVELS = ["total", "state", "store", "category", "department", "store_cat", "store_dept", "item_store"]


def build_summing_matrix(dim: pd.DataFrame):
    """Returns (S [n_nodes, n_bottom], level_of_node list, node_names list). Bottom level is last."""
    keys = {
        "total": lambda r: "total", "state": lambda r: r.state_id, "store": lambda r: r.store_id,
        "category": lambda r: r.cat_id, "department": lambda r: r.dept_id,
        "store_cat": lambda r: f"{r.store_id}|{r.cat_id}", "store_dept": lambda r: f"{r.store_id}|{r.dept_id}",
        "item_store": lambda r: r.series_id,
    }
    rows, levels, names = [], [], []
    for lv in LEVELS:
        labels = [keys[lv](r) for r in dim.itertuples()]
        for node in dict.fromkeys(labels):
            rows.append(np.array([1.0 if l == node else 0.0 for l in labels]))
            levels.append(lv); names.append(node)
    return np.vstack(rows), levels, names


def reconcile(S, base, method="wls"):
    """Return coherent bottom-level forecasts from base forecasts of ALL nodes ([n_nodes, h])."""
    if method == "ols":
        lam_inv = np.ones(S.shape[0])
    else:                                   # structural scaling: variance ~ number of bottom series
        lam_inv = 1.0 / S.sum(axis=1)
    SW = S.T * lam_inv[None, :]
    return np.linalg.solve(SW @ S, SW @ base)


def wape_by_level(S, levels, Y_bottom, F_bottom):
    """WAPE of aggregated forecasts at each hierarchy level (bottom-up aggregation of F_bottom)."""
    Ya, Fa = S @ Y_bottom, S @ F_bottom
    out = {}
    for lv in dict.fromkeys(levels):
        idx = [i for i, l in enumerate(levels) if l == lv]
        out[lv] = float(np.abs(Ya[idx] - Fa[idx]).sum() / max(Ya[idx].sum(), 1e-9))
    return out
