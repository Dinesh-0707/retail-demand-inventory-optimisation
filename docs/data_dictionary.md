# Data dictionary

## Raw files (M5 schema, `data/raw/`)
| File | Columns |
|---|---|
| `calendar.csv` | `date, wm_yr_wk, weekday, wday, month, year, d, event_name_1/2, event_type_1/2, snap_CA, snap_TX, snap_WI` (covers history + 28 future days) |
| `sell_prices.csv` | `store_id, item_id, wm_yr_wk, sell_price` (weekly) |
| `sales_train_evaluation.csv` | `id, item_id, dept_id, cat_id, store_id, state_id, d_1 … d_N` (units sold per day) |

## DuckDB tables (`data/processed/rdie.duckdb`, built by `sql/*.sql`)
| Table | Grain | Purpose |
|---|---|---|
| `stg_*` | raw | staged CSVs |
| `dim_calendar` | day | `d_idx` (1-based day number), date, events, SNAP flags |
| `dim_series` | item × store | hierarchy: item → dept → cat; store → state |
| `fact_sales` | series × day | long-format units (wide → long via UNPIVOT) |
| `mart_all` | series × day (+28 future days) | sales, price (forward-filled), calendar, SNAP for the series' state |
| `features` | series × day | model input table (below) |
| `agg_daily` | node × day | totals at 7 hierarchy levels |
| `meta` | 1 row | `n_days`, `n_cal_days` |

## Feature table
| Feature | Definition | Leakage note |
|---|---|---|
| `lag_28/35/42/49/56/364` | sales k days earlier | all ≥ 28 days |
| `dow_mean_4` | mean of lags 28,35,42,49 (same weekday) | ≥ 28 days |
| `rmean_7/28/91` | mean over windows ending at lag 28 | ≥ 28 days |
| `rstd_28`, `rzero_28` | std / share of zero-sales days, window ending at lag 28 | ≥ 28 days |
| `sell_price` | weekly price | known in advance |
| `price_ratio_91` | price ÷ mean price of previous 91 days | backward-looking |
| `price_chg_7` | price ÷ price 7 days ago | backward-looking |
| `price_vs_max_365` | price ÷ trailing-365-day max | backward-looking |
| `wday, month, dom, woy, is_event, event_code, snap` | calendar | known in advance |
| `*_code` | category/dept/store/state/item as integer codes (LightGBM categorical) | – |

## Output files (`data/outputs/`)
| File | Content |
|---|---|
| `accuracy.csv` | WAPE, MAE, bias, RMSSE, WRMSSE, pinball, SPL, 80/90% coverage by model × (overall, fold, category) |
| `calibration.csv` | observed vs nominal quantile level per model |
| `hierarchy.csv` | WAPE by hierarchy level and method |
| `sim_grid.csv` | simulator KPIs: model × scenario × lead time × service level × scope |
| `risk.csv` | per-series stockout-risk score and drivers |
| `forecast_next28.csv` | production forecast mean + quantiles per series-day |
| `backtest_panel.npz` | out-of-sample forecast panels (git-ignored; regenerated) |

## Simulator inputs
`mu[s,t]` daily expected demand, `sigma[s,t]` daily σ (from the 5–95% quantile spread ÷ 3.29, floored at 0.5·√μ), realised demand, price, unit cost = category cost ratio × mean price, holding rate (annual, category), goodwill fraction, order cost. **Cost parameters are assumptions** (`src/rdie/config.py`).
