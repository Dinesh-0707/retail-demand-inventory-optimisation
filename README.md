# Retail Demand, Pricing & Inventory Optimisation Engine

Forecast demand per product × store, quantify the uncertainty, turn it into replenishment decisions, and **measure the financial consequences** of those decisions in a simulator. Includes a React dashboard deployable on GitHub Pages.

> **Data caveat.** The M5 (Walmart) files sit behind Kaggle's licence, so this repo ships a generator that emits data in the *exact M5 format* (`src/rdie/data_gen.py`). All reported numbers are from that synthetic data and show the **method**, not real-retailer performance. Put real M5 CSVs in `data/raw/` and re-run to reproduce on real data. See [docs/dataset.md](docs/dataset.md).

## Business problem and users
A retailer with thousands of SKUs must decide how much to hold and when to replenish. Poor forecasts cause excess stock, stockouts and lost revenue. **Users:** demand/inventory planners (what to order, how risky is each SKU), category managers (service-level vs cost trade-off), analytics leads (which forecasting investment pays off).

| Question | Where answered |
|---|---|
| 1. Expected demand per product/store | `forecast_next28.csv`, dashboard *Forecast explorer*, `GET /forecast/{id}` |
| 2. How uncertain? | 8 quantile levels, pinball loss, coverage, calibration ([backtest report](docs/backtest_report.md)) |
| 3. Highest stockout risk | `risk.csv`, dashboard *Stockout risk*, `GET /risk` |
| 4. Replenishment under service-level targets | simulator + closed-form ROP/safety stock, `GET /policy/{id}` |
| 5. Excess vs shortage cost | cost split (holding vs lost sales vs orders) in [business report](docs/business_report.md) and *Scenarios* tab |

## Repository layout
```
sql/         DuckDB staging, dimensions, mart, feature and hierarchy SQL (01–05)
src/rdie/    data_gen · sqlrun · forecasting/ (baselines, lgbm, hierarchy, backtest) · inventory/ (simulator, scenarios)
             metrics · evaluate · risk · report · export_web · pipeline (CLI)
models/      saved LightGBM point + quantile models (production fit)
api/         FastAPI service
dashboard/   React + Vite app (GitHub Pages)
notebooks/   EDA, leakage checks, model-vs-decision comparison
tests/       metrics, leakage, hierarchy, simulator invariants, API
docs/        architecture, data dictionary, dataset notes, model card, generated reports
data/        raw/ processed/ (git-ignored) · outputs/ (result CSVs)
```
Architecture diagram: [docs/architecture.md](docs/architecture.md). Data dictionary and SQL: [docs/data_dictionary.md](docs/data_dictionary.md), [sql/](sql/).

## Run it
Requires Python 3.10+ and Node 20+ (for the dashboard).
```powershell
pip install -r requirements.txt pytest
$env:PYTHONPATH = "src"                 # bash: export PYTHONPATH=src
python -m rdie.pipeline                 # generate → sql → backtest → simulate → forward → export → report  (~4-5 min)
python -m rdie.pipeline --fast          # smoke run with fewer trees (~2 min)
python -m rdie.pipeline --stages simulate report   # re-run selected stages (e.g. after editing cost assumptions)
python -m pytest -q                     # 18 Python tests
uvicorn api.main:app --reload           # API docs at http://127.0.0.1:8000/docs
cd dashboard; npm ci; npm test; npm run dev   # React dashboard at http://localhost:5173
```
`run_all.ps1` / `run_all.sh` do everything. Seeds are fixed, so results reproduce. Notebooks need `pip install matplotlib jupyter` and are provided un-executed.

### Publish the dashboard on GitHub Pages
1. Push this repo to GitHub (default branch `main`).
2. Settings → Pages → Source: **GitHub Actions**.
3. `.github/workflows/pages.yml` builds `dashboard/` (runs the JS/Python parity test first) and deploys. The site is fully static (data are JSON in `dashboard/public/data`), and uses a relative base so it works at `https://<user>.github.io/<repo>/`.

## Methods
Seasonal naive · 4-week seasonal average · ETS · LightGBM (Tweedie point + quantile models; lags ≥ 28 d, rolling windows, calendar/events/SNAP, price features) · WLS hierarchical reconciliation · order-up-to (R, S) simulator with lost sales and a cost model · scenario grid (service level × lead time × demand shock × lead-time variability).

## Results (synthetic data; 400 item-store series; 3 rolling-origin folds = 84 out-of-sample days)
| Model | WAPE | RMSSE | Pinball | Cov 80% | Cov 90% | Sim. total cost @ 95% SL, L=7d | Fill rate |
|---|---|---|---|---|---|---|---|
| Seasonal naive | 0.864 | 1.070 | 0.539 | 0.838 | 0.902 | $23,855 | 95.8% |
| Seasonal avg (4 wk) | 0.694 | 0.841 | 0.431 | 0.804 | 0.881 | $23,979 | 96.2% |
| ETS | 0.652 | 0.778 | 0.404 | 0.826 | 0.901 | $25,507 | 95.6% |
| **LightGBM** | **0.620** | **0.747** | **0.373** | 0.838 | 0.923 | **$19,986** | **97.8%** |
| LightGBM + WLS recon. | 0.634 | 0.770 | 0.390 | 0.665 | 0.723 | $20,154 | 97.6% |
| Oracle (perfect foresight, bound) | – | – | – | – | – | $13,339 | 100% |

Findings (details and caveats in the reports):
* LightGBM improves WAPE by 28% over seasonal naive and gives 16% lower simulated cost at the same nominal service target.
* **Lowest error ≠ best decisions.** ETS beats the seasonal baselines on WAPE but is the *most expensive* policy at a 95% target; seasonal naive is cheaper than ETS. At equal *realised* fill rate (98%) the models' costs are within a few percent; most of LightGBM's headline saving comes from a better-calibrated safety-stock buffer.
* An unforecast +20% demand shock raises LightGBM's cost by ~64%, far more than lead-time variability (+15%).
* Hierarchical reconciliation did not help in this setup; reported anyway.
* Under the assumed costs a lost sale is ~40-50% of price versus ~0.5% of cost per week of holding, so the newsvendor optimum is ~99% service; change the assumptions in `config.py` / the dashboard and the optimum moves.

Full tables: [backtest report](docs/backtest_report.md), [business report](docs/business_report.md), [model card](docs/model_card.md).

## Limitations
Synthetic data; sales used as demand; assumed cost parameters; independence assumption in safety stock; no causal price claims; no tuning. See the model card.
