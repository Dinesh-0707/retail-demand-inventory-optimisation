"""Synthetic generator that emits files in the exact M5 Forecasting (Walmart) schema.

Why this exists: the real M5 data sits behind a Kaggle login/licence and cannot be redistributed.
The generator produces ``calendar.csv``, ``sell_prices.csv`` and ``sales_train_evaluation.csv`` with the
same columns, so every downstream stage runs unchanged on the real files (just drop them in
``data/raw/``). Synthetic data is NOT a substitute for validating on real M5 - see docs/model_card.md.

Demand is negative-binomial (overdispersed counts) with weekly + yearly seasonality, holiday effects,
SNAP-day uplift for FOODS, promotions, trend and category-specific intermittency.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

STORES = [("CA_1", "CA", 1.30), ("CA_2", "CA", 1.00), ("TX_1", "TX", 0.90), ("WI_1", "WI", 0.70)]
CATS = {
    "FOODS": dict(depts=["FOODS_1", "FOODS_2", "FOODS_3"], share=0.40, log_rate=(0.9, 0.9), price=(3.0, 0.6),
                  dow=[0.90, 0.85, 0.85, 0.90, 1.05, 1.25, 1.20], season=0.10),
    "HOBBIES": dict(depts=["HOBBIES_1", "HOBBIES_2"], share=0.25, log_rate=(-0.6, 0.9), price=(6.0, 0.7),
                    dow=[0.90, 0.90, 0.90, 0.95, 1.05, 1.25, 1.15], season=0.25),
    "HOUSEHOLD": dict(depts=["HOUSEHOLD_1", "HOUSEHOLD_2"], share=0.35, log_rate=(0.1, 0.9), price=(8.0, 0.7),
                      dow=[0.92, 0.90, 0.90, 0.95, 1.05, 1.20, 1.15], season=0.15),
}


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> pd.Timestamp:
    d = pd.Timestamp(year, month, 1)
    d += pd.Timedelta(days=(weekday - d.day_of_week) % 7)
    return d + pd.Timedelta(weeks=n - 1)


def build_calendar(n_total: int, start: str = "2011-01-29") -> pd.DataFrame:
    dates = pd.date_range(start, periods=n_total, freq="D")
    cal = pd.DataFrame({"date": dates})
    cal["wm_yr_wk"] = 11101 + np.arange(n_total) // 7
    cal["weekday"] = dates.day_name()
    cal["wday"] = ((dates.day_of_week + 2) % 7) + 1          # M5: Saturday = 1
    cal["month"] = dates.month
    cal["year"] = dates.year
    cal["d"] = [f"d_{i + 1}" for i in range(n_total)]
    ev = {}
    for y in range(dates.year.min(), dates.year.max() + 1):
        ev[pd.Timestamp(y, 1, 1)] = ("NewYear", "National")
        ev[pd.Timestamp(y, 2, 14)] = ("ValentinesDay", "Cultural")
        ev[_nth_weekday(y, 2, 6, 1)] = ("SuperBowl", "Sporting")
        ev[pd.Timestamp(y, 7, 4)] = ("IndependenceDay", "National")
        ev[pd.Timestamp(y, 10, 31)] = ("Halloween", "Cultural")
        ev[_nth_weekday(y, 11, 3, 4)] = ("Thanksgiving", "National")
        ev[pd.Timestamp(y, 12, 25)] = ("Christmas", "National")
    cal["event_name_1"] = cal["date"].map(lambda d: ev.get(d, (None, None))[0])
    cal["event_type_1"] = cal["date"].map(lambda d: ev.get(d, (None, None))[1])
    cal["event_name_2"] = None
    cal["event_type_2"] = None
    dom = dates.day
    cal["snap_CA"] = (dom <= 10).astype(int)
    cal["snap_TX"] = np.isin(dom, [1, 3, 5, 6, 7, 9, 11, 12, 13, 15]).astype(int)
    cal["snap_WI"] = np.isin(dom, [2, 3, 5, 6, 8, 9, 11, 12, 14, 15]).astype(int)
    return cal


def generate(out_dir: str | Path, n_items: int = 100, n_days: int = 1100, horizon: int = 28,
             seed: int = 42) -> dict:
    """Write M5-format CSVs to ``out_dir``. Calendar/prices cover ``n_days + horizon`` days."""
    rng = np.random.default_rng(seed)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    n_total = n_days + horizon
    cal = build_calendar(n_total)
    n_weeks = int(cal["wm_yr_wk"].nunique())

    # ---- items ----
    items = []
    for cat, cfg in CATS.items():
        k = max(1, round(n_items * cfg["share"]))
        for j in range(k):
            dept = cfg["depts"][j % len(cfg["depts"])]
            items.append(dict(item_id=f"{dept}_{j // len(cfg['depts']) + 1:03d}", dept_id=dept, cat_id=cat))
    items = pd.DataFrame(items)

    rows = []
    for _, it in items.iterrows():
        for store, state, mult in STORES:
            rows.append(dict(item_id=it.item_id, dept_id=it.dept_id, cat_id=it.cat_id,
                             store_id=store, state_id=state, store_mult=mult))
    meta = pd.DataFrame(rows)
    S = len(meta)

    # ---- per-series parameters ----
    base_rate = np.empty(S); base_price = np.empty(S); elast = np.empty(S)
    season_amp = np.empty(S); phase = rng.uniform(0, 365, S); disp = rng.uniform(1.5, 8.0, S)
    trend = rng.normal(0.04, 0.10, S)
    item_rate = {}; item_price = {}
    for i, r in meta.iterrows():
        cfg = CATS[r.cat_id]
        if r.item_id not in item_rate:
            item_rate[r.item_id] = rng.lognormal(*cfg["log_rate"])
            item_price[r.item_id] = rng.lognormal(np.log(cfg["price"][0]), cfg["price"][1] * 0.6)
        base_rate[i] = item_rate[r.item_id] * r.store_mult * rng.lognormal(0, 0.25)
        base_price[i] = round(float(item_price[r.item_id]) * rng.uniform(0.97, 1.03), 2)
        elast[i] = rng.uniform(-2.2, -0.6)
        season_amp[i] = CATS[r.cat_id]["season"] * rng.uniform(0.5, 1.5)

    # ---- weekly price paths with promotions ----
    price_idx = np.ones((S, n_weeks))
    for s in range(S):
        w = 0
        while w < n_weeks:
            if rng.random() < 0.06:
                dur = rng.integers(1, 4); disc = rng.uniform(0.10, 0.30)
                price_idx[s, w:w + dur] = 1 - disc
                w += dur
            w += 1
        price_idx[s] *= np.where(np.arange(n_weeks) > n_weeks * 0.6, rng.choice([1.0, 1.04]), 1.0)
    weekly_price = np.round(base_price[:, None] * price_idx, 2)
    wk_of_day = (cal["wm_yr_wk"].to_numpy() - 11101)
    price_daily = weekly_price[:, wk_of_day]                                  # S x n_total

    # ---- demand multipliers ----
    t = np.arange(n_total)
    doy = cal["date"].dt.dayofyear.to_numpy()
    wd = cal["date"].dt.day_of_week.to_numpy()
    dow = np.array([CATS[c]["dow"] for c in meta.cat_id])[:, wd]                 # S x n_total
    seas = 1 + season_amp[:, None] * np.sin(2 * np.pi * (doy[None, :] - phase[:, None]) / 365.25)
    tr = 1 + trend[:, None] * t[None, :] / 365.0
    ev_mult = np.ones((S, n_total))
    names = cal["event_name_1"].to_numpy()
    for e, (f_food, f_other) in {"Thanksgiving": (1.40, 1.10), "Christmas": (0.25, 0.25), "SuperBowl": (1.35, 1.05),
                                 "Halloween": (1.25, 1.10), "ValentinesDay": (1.10, 1.15), "NewYear": (0.80, 0.80),
                                 "IndependenceDay": (1.20, 1.05)}.items():
        m = names == e
        ev_mult[np.ix_(meta.cat_id.to_numpy() == "FOODS", m)] = f_food
        ev_mult[np.ix_(meta.cat_id.to_numpy() != "FOODS", m)] = f_other
    # pre-Christmas ramp for HOBBIES/HOUSEHOLD
    ramp = ((cal["month"].to_numpy() == 12) & (cal["date"].dt.day.to_numpy() < 24)).astype(float)
    non_food = meta.cat_id.to_numpy() != "FOODS"
    ev_mult[non_food] *= (1 + 0.5 * ramp)[None, :]
    snap_cols = {"CA": cal.snap_CA.to_numpy(), "TX": cal.snap_TX.to_numpy(), "WI": cal.snap_WI.to_numpy()}
    snap = np.stack([snap_cols[s] for s in meta.state_id])
    snap_mult = np.where((meta.cat_id.to_numpy() == "FOODS")[:, None], 1 + 0.12 * snap, 1.0)
    price_mult = (price_daily / base_price[:, None]) ** elast[:, None]

    mu = base_rate[:, None] * dow * seas * tr * ev_mult * snap_mult * price_mult
    mu = np.clip(mu, 1e-3, None)
    p = disp[:, None] / (disp[:, None] + mu)
    sales = rng.negative_binomial(disp[:, None] * np.ones_like(mu), p).astype(int)[:, :n_days]

    # ---- write M5-format files ----
    cal.to_csv(out / "calendar.csv", index=False)
    pr = []
    for s in range(S):
        pr.append(pd.DataFrame({"store_id": meta.store_id[s], "item_id": meta.item_id[s],
                                "wm_yr_wk": np.arange(11101, 11101 + n_weeks), "sell_price": weekly_price[s]}))
    pd.concat(pr).to_csv(out / "sell_prices.csv", index=False)
    wide = meta[["item_id", "dept_id", "cat_id", "store_id", "state_id"]].copy()
    wide.insert(0, "id", wide.item_id + "_" + wide.store_id + "_evaluation")
    wide = pd.concat([wide, pd.DataFrame(sales, columns=[f"d_{i + 1}" for i in range(n_days)])], axis=1)
    wide.to_csv(out / "sales_train_evaluation.csv", index=False)
    return dict(series=S, days=n_days, items=len(items), out=str(out))


if __name__ == "__main__":
    from .config import DATA_RAW
    print(generate(DATA_RAW))
