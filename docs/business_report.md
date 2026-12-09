# Business report: replenishment decision scenarios (auto-generated)

> Numbers come from a simulation on **synthetic M5-format data** with **assumed** cost parameters
> (unit cost = 60-72% of price, holding 22-40%/yr,
> goodwill penalty 10% of price, $3 per order). Re-run with your own costs before acting on any figure.

## The decision problem
Stock 400 item-store combinations. Every 7 days, order up to *expected demand over the lead-time + review window + z x uncertainty*,
where z is set by the service-level target. Unmet demand is lost. We replay 84 out-of-sample days with each forecasting model driving the policy.

## 1. Forecast accuracy does not rank decisions the way you expect
Policy: 95% target service level, 7-day lead time, weekly review.

| Forecast model | Holding $ | Lost-sales $ | Order $ | Total $ | Fill rate | Cycle SL | WAPE | Pinball |
|---|---|---|---|---|---|---|---|---|
| Seasonal naive | 2,160 | 10,096 | 11,598 | 23,855 | 0.958 | 0.879 | 0.864 | 0.539 |
| Seasonal avg (4 wk) | 1,849 | 9,647 | 12,483 | 23,979 | 0.962 | 0.882 | 0.694 | 0.431 |
| ETS (Holt-Winters) | 1,740 | 11,161 | 12,606 | 25,507 | 0.956 | 0.861 | 0.652 | 0.404 |
| LightGBM | 1,764 | 5,457 | 12,765 | 19,986 | 0.978 | 0.916 | 0.620 | 0.373 |
| LightGBM + WLS reconciliation | 1,838 | 6,133 | 12,183 | 20,154 | 0.976 | 0.911 | 0.634 | 0.390 |
| Oracle (perfect foresight) | 772 | 0 | 12,567 | 13,339 | 1.000 | 1.000 | nan | nan |

| Model | Rank by WAPE | Rank by total cost @95% |
|---|---|---|
| LightGBM | 1 | 1 |
| LightGBM + WLS reconciliation | 2 | 2 |
| ETS (Holt-Winters) | 3 | 5 |
| Seasonal avg (4 wk) | 4 | 4 |
| Seasonal naive | 5 | 3 |

* LightGBM total cost is **$19,986** vs **$23,855** for seasonal naive (16% lower) and $13,339 for the unattainable perfect-foresight bound.
* The error ranking and the cost ranking are **not the same** (see the rank table): ETS beats the seasonal baselines on WAPE yet is the
  most expensive policy at this target, while plain seasonal naive is cheaper than ETS and the 4-week average. Decisions depend on the
  *upper tail* of demand and on calibration, not on mean error alone.
* Honest caveat: this is a comparison at the same *nominal* service level. The table below compares at equal *realised* fill rate.

### Cost to reach a fixed fill rate (interpolated on the service-level grid, L=7d)
Models are calibrated differently, so the same nominal SL gives different realised fill rates. Comparing cost **at equal realised fill rate** is the fairer test:

| Model | Cost @ 97% fill | Cost @ 98% fill |
|---|---|---|
| Seasonal naive | 21,448 | 19,477 |
| Seasonal avg (4 wk) | 22,404 | 20,298 |
| ETS (Holt-Winters) | 22,600 | 20,532 |
| LightGBM | 21,757 | 19,621 |
| LightGBM + WLS reconciliation | 21,374 | 19,230 |

At 98% realised fill rate the cheapest and dearest models are only **7%** apart (LightGBM + WLS reconciliation cheapest, ETS (Holt-Winters) dearest).
So most of LightGBM's headline saving at a fixed 95% target comes from its safety-stock buffer being *better calibrated* (it reaches a higher
fill rate with less stock), not from a large cost advantage at an equalised service outcome. In practice the useful lesson is that you must
tune/calibrate the service-level parameter per forecasting model, then compare on the cost-vs-fill frontier.

## 2. Service-level targets: how replenishment changes (LightGBM, L=7d)
| Target SL | Fill rate | Cycle SL | Avg units on hand | Holding $ | Lost-sales $ | Total $ |
|---|---|---|---|---|---|---|
| 0.500 | 0.889 | 0.651 | 4,332 | 969 | 23,698 | 37,447 |
| 0.800 | 0.950 | 0.811 | 6,039 | 1,350 | 11,702 | 25,838 |
| 0.900 | 0.968 | 0.875 | 7,036 | 1,572 | 7,769 | 22,124 |
| 0.950 | 0.978 | 0.916 | 7,901 | 1,764 | 5,457 | 19,986 |
| 0.980 | 0.986 | 0.946 | 8,905 | 1,988 | 3,617 | 18,358 |
| 0.990 | 0.989 | 0.958 | 9,586 | 2,139 | 2,738 | 17,624 |
| 0.995 | 0.992 | 0.969 | 10,216 | 2,280 | 2,097 | 17,105 |
| 0.999 | 0.995 | 0.981 | 11,525 | 2,572 | 1,211 | 16,492 |

Raising the target adds safety stock (more units on hand, more holding cost) and removes lost sales. With these assumed margins a lost sale
costs far more than holding a unit for a week, so total cost keeps falling to the top of the grid. The analytic newsvendor critical ratio
Cu / (Cu + Co) (Cu = margin + goodwill, Co = holding cost over one 7-day cycle) says the same:

| Category | Newsvendor critical ratio | Holding rate/yr | Cost/price | Lost-sale cost per unit / price |
|---|---|---|---|---|
| FOODS | 0.986 | 0.400 | 0.720 | 0.380 |
| HOBBIES | 0.994 | 0.250 | 0.600 | 0.500 |
| HOUSEHOLD | 0.995 | 0.220 | 0.620 | 0.480 |

## 3. Lead-time and demand-shock scenarios (LightGBM, 95% target)
| Scenario | Fill rate | Stockout-day rate | Holding $ | Lost-sales $ | Total $ |
|---|---|---|---|---|---|
| base | 0.978 | 0.020 | 1,764 | 5,457 | 19,986 |
| demand +20% | 0.929 | 0.055 | 1,434 | 18,571 | 32,815 |
| demand -20% | 0.996 | 0.005 | 2,173 | 846 | 15,712 |
| lead time variability (CV 0.4) | 0.962 | 0.030 | 1,843 | 8,343 | 22,924 |
| combined stress | 0.905 | 0.070 | 1,574 | 23,105 | 37,439 |

Total cost by lead time and service level:

| Service level | L=2d $ | L=7d $ | L=14d $ |
|---|---|---|---|
| 0.900 | 21,577 | 22,124 | 22,563 |
| 0.950 | 19,475 | 19,986 | 20,612 |
| 0.980 | 17,765 | 18,358 | 18,878 |
| 0.990 | 16,989 | 17,624 | 18,095 |

Longer lead times need more safety stock for the same service and expose the policy to forecast error over a longer period; an unforecast
+20% demand shock is the costliest single stress because the policy has no signal to react before stock runs out.

## 4. Highest stockout-risk items (status-quo policy: seasonal naive, 90%, L=7d)
| series_id | risk_score | p_stockout_next_14d | stockout_day_rate | lost_sales_cost | days_of_cover |
|---|---|---|---|---|---|
| HOUSEHOLD_2_007_WI_1_evaluation | 96.000 | 0.999 | 0.131 | 497.762 | 5.087 |
| FOODS_2_011_CA_1_evaluation | 92.900 | 1.000 | 0.083 | 386.326 | 4.622 |
| HOUSEHOLD_1_016_CA_2_evaluation | 92.800 | 1.000 | 0.107 | 113.593 | 5.739 |
| HOUSEHOLD_1_013_CA_2_evaluation | 91.200 | 0.997 | 0.119 | 137.111 | 5.134 |
| HOUSEHOLD_1_002_CA_1_evaluation | 90.600 | 1.000 | 0.071 | 314.817 | 5.809 |
| HOUSEHOLD_2_017_WI_1_evaluation | 90.300 | 0.997 | 0.095 | 186.658 | 5.808 |
| HOBBIES_2_011_CA_2_evaluation | 90.100 | 0.997 | 0.143 | 60.185 | 1.792 |
| FOODS_1_010_CA_1_evaluation | 90.000 | 0.997 | 0.143 | 59.593 | 7.081 |
| HOUSEHOLD_1_002_WI_1_evaluation | 89.800 | 1.000 | 0.071 | 143.071 | 4.987 |
| HOUSEHOLD_1_002_CA_2_evaluation | 88.800 | 0.959 | 0.167 | 494.773 | 9.555 |

`risk_score` blends the forward probability of stockout over 14 days (given end-of-backtest inventory position), simulated lost-sales $, and stockout-day rate.

## What this does and does not show
* Demand in M5 is *sales*, which understates demand when stock ran out; the simulator treats sales as demand (a documented limitation).
* No causal claims about price are made. Prices are used only as known-in-advance forecast features.
* Cost assumptions are placeholders. The ranking of *policies* is more robust than the absolute dollars.
