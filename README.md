![Retail Demand and Inventory Optimisation: From demand forecasts to replenishment decisions and their cost](docs/assets/banner.svg)

# Retail Demand and Inventory Optimisation

**From demand forecasts to replenishment decisions and their cost**

![Python](https://img.shields.io/badge/Python-0D1B2E?style=flat-square&logo=python&logoColor=22D3EE) ![DuckDB](https://img.shields.io/badge/DuckDB-0D1B2E?style=flat-square&logo=duckdb&logoColor=22D3EE) ![LightGBM](https://img.shields.io/badge/LightGBM-0D1B2E?style=flat-square) ![FastAPI](https://img.shields.io/badge/FastAPI-0D1B2E?style=flat-square&logo=fastapi&logoColor=22D3EE) ![React](https://img.shields.io/badge/React-0D1B2E?style=flat-square&logo=react&logoColor=22D3EE)

[Backtest report](docs/backtest_report.md) · [Business report](docs/business_report.md) · [Model card](docs/model_card.md) · [Architecture](docs/architecture.md)

> **Synthetic data.** All results come from generated data in the M5 (Walmart) format with assumed costs. They show the method, not real retailer performance.

| At a glance |  |
|---|---|
| **What it is** | Forecasts demand per product and store, then simulates the stock decisions those forecasts lead to. |
| **Why it matters** | The most accurate forecast is not automatically the cheapest inventory decision. |
| **Skills shown** | Probabilistic forecasting, backtesting, inventory simulation, SQL, API and dashboard delivery. |
| **What was achieved** | On synthetic data, LightGBM had 28% lower WAPE than seasonal naive and 16% lower simulated cost at the same nominal service target. |

## Project overview

The engine forecasts daily demand for 400 item-store series, quantifies the uncertainty and turns it into replenishment decisions. A simulator then measures holding, ordering and lost-sales cost for each forecasting model, so models are compared on decisions as well as error.

## Business problem

A retailer with thousands of products must decide how much to hold and when to replenish. Too much ties up stock; too little loses sales. The project supports that decision for demand planners (what to order), category managers (service level against cost) and analytics leads (which forecasting work pays off).

| Question | Where answered |
|---|---|
| 1. Expected demand per product/store | `forecast_next28.csv`, dashboard *Forecast explorer*, `GET /forecast/{id}` |
| 2. How uncertain? | 8 quantile levels, pinball loss, coverage, calibration ([backtest report](docs/backtest_report.md)) |
| 3. Highest stockout risk | `risk.csv`, dashboard *Stockout risk*, `GET /risk` |
| 4. Replenishment under service-level targets | simulator + closed-form ROP/safety stock, `GET /policy/{id}` |
| 5. Excess vs shortage cost | cost split (holding vs lost sales vs orders) in [business report](docs/business_report.md) and *Scenarios* tab |

## Objectives

- Forecast demand with calibrated uncertainty, not only a point estimate.
- Convert forecasts into order-up-to decisions under a service-level target.
- Compare models on simulated cost and fill rate as well as forecast error.
- Rank the items most at risk of running out.

## Solution and methodology

Seasonal naive · 4-week seasonal average · ETS · LightGBM (Tweedie point + quantile models; lags ≥ 28 d, rolling windows, calendar/events/SNAP, price features) · WLS hierarchical reconciliation · order-up-to (R, S) simulator with lost sales and a cost model · scenario grid (service level × lead time × demand shock × lead-time variability).

## Analytical workflow

```mermaid
flowchart LR
  A[M5-format CSVs] --> B[DuckDB SQL<br/>features and hierarchy]
  B --> C[Forecasting models<br/>baselines · ETS · LightGBM · WLS]
  C --> D[Rolling-origin backtest<br/>3 x 28 days]
  D --> E[Inventory simulator<br/>orders · lost sales · costs]
  E --> F[Scenarios and<br/>stockout-risk ranking]
  F --> G[FastAPI · React dashboard · reports]
```

## Technology stack

| Layer | Implemented with |
|---|---|
| Data and features | DuckDB, SQL, pandas |
| Modelling | LightGBM, statsmodels (ETS), scikit-learn |
| Decisions | Order-up-to simulator in Python, ported to JavaScript |
| Delivery | FastAPI, React and Vite, GitHub Pages workflow |

## Key findings and results

![Simulated total cost by forecasting model](docs/assets/cost_by_model.svg)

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

## Business value

**Demonstrated (in simulation):** choosing and calibrating a forecast changes cost and fill rate, and an unforecast demand shock hurts far more than lead-time variability.

**Potential application:** with a retailer's own demand, cost and lead-time data, the same workflow could inform service-level targets and reorder priorities. No real saving or revenue effect has been measured.

## Repository structure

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

## Getting started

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

## Limitations and assumptions

Synthetic data; sales used as demand; assumed cost parameters; independence assumption in safety stock; no causal price claims; no tuning. See the model card.

- Demand in M5-format data is *sales*, which understates demand when stock ran out.
- Cost parameters are assumptions; the ranking of policies is more robust than the dollar values.

## Skills demonstrated

- Time-series backtesting with leakage checks and probabilistic (quantile) forecasting.
- Translating model output into operational decisions and costs.
- SQL feature engineering, testing, API and dashboard delivery.
- Reporting results that did not work, such as hierarchical reconciliation.

## Author

**Dinesh Navaneethan**<br>
MSc Artificial Intelligence with Business Strategy — Aston University

[Portfolio](https://dinesh-0707.github.io/portfolio/) · [LinkedIn](https://www.linkedin.com/in/dineshnavaneethan/)
