# Architecture

```mermaid
flowchart LR
  A[M5-format CSVs<br/>calendar · sell_prices · sales] --> B[DuckDB + SQL<br/>sql/01-05]
  B --> C[(features table<br/>lags ≥28 · rolling · price · calendar)]
  B --> H[(agg_daily<br/>hierarchy levels)]
  C --> D1[Seasonal naive / avg]
  C --> D2[ETS Holt-Winters]
  C --> D3[LightGBM Tweedie + 8 quantile models]
  H --> R[WLS reconciliation]
  D2 --> R
  D3 --> R
  D1 & D2 & D3 & R --> E[Rolling-origin backtest<br/>3 x 28 days]
  E --> F[Accuracy · pinball · coverage<br/>evaluate.py]
  E --> G[Inventory simulator<br/>order-up-to, lost sales, costs]
  G --> S[Scenario grid<br/>model x SL x lead time x stress]
  G --> K[Stockout-risk ranking]
  D3 --> P[Production forecast<br/>next 28 days]
  P --> K
  S & F & K & P --> J[(static JSON<br/>dashboard/public/data)]
  S & F & K & P --> API[FastAPI<br/>api/main.py]
  J --> W[React dashboard<br/>GitHub Pages]
  S & F --> M[Auto-generated reports<br/>docs/*_report.md]
```

## Design decisions
* **DuckDB for the SQL layer.** Window functions build the lag/rolling features reproducibly (`sql/04_features.sql`); the file DB is
  rebuilt from CSVs on every run.
* **Direct, lag-≥28 features instead of recursive forecasting.** One model scores any day in a 28-day window using only data known at
  the origin. No error accumulation, no leakage (tested in `tests/test_data_and_features.py`).
* **Quantile models per level** rather than a parametric assumption, with sorted outputs to remove crossing.
* **Simulator is separate from forecasting** and takes only `(mu, sigma)` per day, so any forecaster can be plugged in and compared on cost.
* **Static dashboard.** Results export to JSON; the simulator is ported to JavaScript (parity-tested) so the GitHub Pages site needs no server.
* **Honest by construction.** Reports are generated from output CSVs, so published numbers cannot drift from the code that produced them.

## Backtest ↔ simulation timeline
```
 history ..................| fold1 (28d) | fold2 (28d) | fold3 (28d) | next 28 days
 models refit at each fold origin | out-of-sample forecasts concatenated = 84 d panel | production forecast
 simulator replays the 84-day panel; end-of-panel stock position feeds the forward risk estimate
```
