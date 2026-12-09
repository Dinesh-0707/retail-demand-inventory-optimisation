"""End-to-end pipeline.  Usage:  python -m rdie.pipeline [--fast] [--stages generate sql backtest simulate forward export report]"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd

from . import config as C
from . import evaluate, risk
from .forecasting import backtest, lgbm
from .forecasting.data import Dataset
from .inventory import scenarios
from .inventory.simulator import sigma_from_quantiles

ALL = ["generate", "sql", "backtest", "simulate", "forward", "export", "report"]


def _ds():
    from .sqlrun import connect
    return Dataset(connect())


def stage_generate(a):
    from .data_gen import generate
    if (C.DATA_RAW / "sales_train_evaluation.csv").exists() and not a.force:
        print("raw data present - keeping (use --force to regenerate)"); return
    print(generate(C.DATA_RAW, seed=a.seed))


def stage_sql(a):
    from .sqlrun import build_database
    build_database().close(); print("DuckDB built:", C.DB_PATH)


def stage_backtest(a):
    ds = _ds()
    res = backtest.run(ds, n_estimators=60 if a.fast else 200)
    backtest.save(res)
    acc, calib = evaluate.accuracy_tables(res, ds)
    acc.to_csv(C.OUT / "accuracy.csv", index=False); calib.to_csv(C.OUT / "calibration.csv", index=False)
    evaluate.hierarchy_table(res, ds).to_csv(C.OUT / "hierarchy.csv", index=False)
    json.dump(res["timing"], open(C.OUT / "timing.json", "w"), indent=1)
    print(acc[acc.scope == "overall"].round(3).to_string())


def stage_simulate(a):
    ds = _ds(); res = backtest.load()
    grid = scenarios.run_grid(res, ds.dim)
    grid.to_csv(C.OUT / "sim_grid.csv", index=False)
    print("sim grid rows:", len(grid))


def stage_forward(a):
    """Production forecast: refit on ALL history, forecast the next 28 days (no actuals exist yet)."""
    ds = _ds(); S, N, h = ds.S, ds.n_days, C.HORIZON
    point, qm = lgbm.fit_models(ds.train_rows(N), 60 if a.fast else 200)
    rows = ds.rows(N + 1, N + h)
    mu, q = lgbm.predict(point, qm, rows, S, h)
    C.MODELS_DIR.mkdir(exist_ok=True)
    point.save_model(str(C.MODELS_DIR / "lgbm_point.txt"))
    for k, m in qm.items():
        m.save_model(str(C.MODELS_DIR / f"lgbm_q{int(k * 100):02d}.txt"))
    np.savez_compressed(C.OUT / "forward.npz", mu=mu, q=q, price=ds.P[:, N:N + h])
    cols = {f"q{int(x * 100):02d}": q[:, :, i] for i, x in enumerate(C.QUANTILES)}
    df = pd.DataFrame({"series_id": np.repeat(ds.series_ids, h), "d_idx": np.tile(np.arange(N + 1, N + h + 1), S),
                       "mu": mu.ravel(), **{k: v.ravel() for k, v in cols.items()}})
    df.round(3).to_csv(C.OUT / "forecast_next28.csv", index=False)
    res = backtest.load()
    r = risk.rank_risk(res, ds, mu, sigma_from_quantiles(q, C.QUANTILES, mu))
    r.round(4).to_csv(C.OUT / "risk.csv", index=False)
    print("forward forecast + risk ranking written; top risks:\n", r.head(5)[["series_id", "risk_score"]])


def stage_export(a):
    from .export_web import export_all
    export_all()


def stage_report(a):
    from .report import write_reports
    write_reports()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stages", nargs="+", default=ALL, choices=ALL)
    ap.add_argument("--fast", action="store_true", help="fewer trees (smoke run)")
    ap.add_argument("--force", action="store_true"); ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args(argv)
    C.OUT.mkdir(parents=True, exist_ok=True)
    for s in a.stages:
        t = time.time(); print(f"== {s}"); globals()[f"stage_{s}"](a); print(f"   {s} done in {time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
