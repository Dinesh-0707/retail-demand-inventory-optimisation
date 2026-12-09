# Datasets: source, licence, limitations

## Primary: M5 Forecasting – Accuracy / Uncertainty (Walmart)
* Source: Kaggle competition "M5 Forecasting" (daily unit sales for 3,049 items in 10 stores across CA/TX/WI, 2011-2016, with calendar events, SNAP days and weekly sell prices).
* Licence/terms: governed by the Kaggle competition rules (use for the competition and non-commercial research/education; **do not redistribute**). This repository therefore does not contain the M5 files; download them with a Kaggle account and place `calendar.csv`, `sell_prices.csv`, `sales_train_evaluation.csv` in `data/raw/`. Check the current terms yourself before use.
* Known limitations: unit *sales*, not demand (stockout-censored); anonymised store/item ids; one retailer, one country; no costs, no inventory, no lead times, no supplier information; heavy intermittency (most item-store series have many zero days).

## What this repo actually ships: synthetic M5-format data
`src/rdie/data_gen.py` generates a statistically plausible dataset in the **same file formats**: negative-binomial demand with weekly/yearly seasonality, holidays, SNAP uplift for FOODS, promotions, trend, and category-specific intermittency (100 items × 4 stores × 1,100 days).
* Purpose: reproducible, redistributable, runs in minutes.
* **Not** a substitute for validating on real M5. Absolute accuracy and cost numbers in this repo describe the synthetic world only. The generator embeds a ground-truth price effect; the forecasting models do not claim to estimate it.
* To use real M5, copy the CSVs into `data/raw/` and run `python -m rdie.pipeline` (the generator will not overwrite existing files). Full 30k-series M5 needs more memory/time than the demo; subset stores/items in `sql/03_mart.sql` if needed.

## Optional second dataset: Olist Brazilian E-commerce
Not integrated in this version. Intended extension: join delivery delays and review scores to order lines to estimate the customer cost of stockouts/late fulfilment, replacing the assumed goodwill penalty with an empirical one. Olist is released on Kaggle under CC BY-NC-SA 4.0 (verify before use).

## Price-response extension
Not claimed. Historical price/sales correlation is confounded (promotions coincide with events and seasonality). Estimating elasticity needs a credible causal design or a controlled price experiment.
