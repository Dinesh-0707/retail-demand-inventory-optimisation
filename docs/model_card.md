# Model card

## Models
| Model | Type | Uncertainty |
|---|---|---|
| Seasonal naive (7-day) | last same weekday | empirical quantiles of in-sample weekly differences |
| Seasonal average | mean of last 4 same weekdays | empirical residual quantiles |
| ETS (Holt-Winters, additive weekly seasonality) | per series, last 182 days | Gaussian from residual σ, truncated at 0 |
| LightGBM (**primary**) | one global model, Tweedie objective, 28 features | 8 independent quantile-objective models (5%…99%), sorted to prevent crossing |
| LightGBM + WLS reconciliation | LightGBM bottom + ETS aggregate forecasts reconciled across the hierarchy | LightGBM quantiles shifted by the reconciliation adjustment |

**Intended use:** ranking replenishment policies and demonstrating how forecast quality translates into stockout and cost outcomes; prototype for planner decision support.
**Intended users:** inventory planners, demand planners, analysts.
**Not intended for:** unattended automatic ordering, new/launching products (no history), price-setting, or any claim about causal price effects.

## Training and validation
* Training rows: days ≥ 400 (so 364-day lag exists) up to each fold origin; 3 rolling-origin folds of 28 days; models refit per fold.
* No hyper-parameter search was run: fixed, moderate settings (200 trees, lr 0.06, 63 leaves). Tuning would likely improve LightGBM and is a fair-comparison caveat in favour of the baselines.
* Reported results (synthetic data, 400 series, 84 out-of-sample days): see `docs/backtest_report.md` and the README table. LightGBM WAPE 0.620 vs 0.864 seasonal naive.

## Known limitations and risks
1. **Synthetic data.** Everything quantitative is demonstration-level. Real-data behaviour (e.g. M5's 30k series, structural breaks, long-tail intermittency) may differ.
2. **Sales ≠ demand.** Stockouts censor observed sales; models learn from, and the simulator replays, censored data, which can understate true demand and the cost of shortages.
3. **Uncertainty calibration.** LightGBM 90% intervals cover ~92% and 80% intervals ~84% (slightly conservative); the reconciled variant under-covers (72% / 66%) because quantiles are shifted rather than re-estimated. Low quantiles of zero-heavy counts sit above nominal by construction.
4. **Safety-stock σ.** Daily σ comes from the 5–95% quantile spread and is combined across days assuming independence; positively correlated errors would make true lead-time risk larger.
5. **Lead-time and cost assumptions** are inputs, not estimates. Stress scenarios (±20% demand, lead-time CV 0.4) are illustrative, not forecasts of shocks.
6. **Hierarchical reconciliation did not help** here (WLS reconciliation of ETS+LightGBM lost to plain LightGBM bottom-up); a better aggregate-level model or MinT with covariance would be needed to expect gains.
7. **Price features** are associative. No causal elasticity is estimated or claimed.
8. **Fairness/ethics:** retail demand data holds no personal data; the main risk is automation bias: planners trusting simulated savings over local knowledge.

## Monitoring suggestions (if productionised)
Track rolling WAPE and quantile coverage per category; alert when 90% coverage leaves 85–95%; track realised fill rate versus the model's nominal service target; retrain monthly.
