-- Time-series features. LEAKAGE RULE: every sales-derived feature is anchored at lag >= 28 days, so the
-- same row can be scored for any day inside a 28-day forecast window using only data available at origin.
-- Prices and calendar are known in advance and may be used contemporaneously.
CREATE OR REPLACE TABLE features AS
SELECT
  m.series_id, m.item_id, m.dept_id, m.cat_id, m.store_id, m.state_id, m.d_idx, m.date, m.sales,
  m.wday, m.month, EXTRACT(day FROM m.date) AS dom, EXTRACT(week FROM m.date) AS woy,
  CASE WHEN m.event_name_1 IS NULL THEN 0 ELSE 1 END AS is_event, m.event_type_1, m.snap, m.sell_price,
  -- lags
  LAG(m.sales, 28)  OVER w AS lag_28,  LAG(m.sales, 35)  OVER w AS lag_35,
  LAG(m.sales, 42)  OVER w AS lag_42,  LAG(m.sales, 49)  OVER w AS lag_49,
  LAG(m.sales, 56)  OVER w AS lag_56,  LAG(m.sales, 364) OVER w AS lag_364,
  -- same-weekday mean of last 4 observable weeks
  (LAG(m.sales, 28) OVER w + LAG(m.sales, 35) OVER w + LAG(m.sales, 42) OVER w + LAG(m.sales, 49) OVER w) / 4.0 AS dow_mean_4,
  -- rolling windows ending at lag 28
  AVG(m.sales)  OVER (PARTITION BY m.series_id ORDER BY m.d_idx ROWS BETWEEN 34  PRECEDING AND 28 PRECEDING) AS rmean_7,
  AVG(m.sales)  OVER (PARTITION BY m.series_id ORDER BY m.d_idx ROWS BETWEEN 55  PRECEDING AND 28 PRECEDING) AS rmean_28,
  AVG(m.sales)  OVER (PARTITION BY m.series_id ORDER BY m.d_idx ROWS BETWEEN 118 PRECEDING AND 28 PRECEDING) AS rmean_91,
  STDDEV(m.sales) OVER (PARTITION BY m.series_id ORDER BY m.d_idx ROWS BETWEEN 55 PRECEDING AND 28 PRECEDING) AS rstd_28,
  AVG(CASE WHEN m.sales = 0 THEN 1.0 ELSE 0.0 END)
        OVER (PARTITION BY m.series_id ORDER BY m.d_idx ROWS BETWEEN 55 PRECEDING AND 28 PRECEDING) AS rzero_28,
  -- price features (price is known in advance; windows only look backwards)
  m.sell_price / NULLIF(AVG(m.sell_price) OVER (PARTITION BY m.series_id ORDER BY m.d_idx
        ROWS BETWEEN 91 PRECEDING AND 1 PRECEDING), 0) AS price_ratio_91,
  m.sell_price / NULLIF(LAG(m.sell_price, 7) OVER w, 0) AS price_chg_7,
  m.sell_price / NULLIF(MAX(m.sell_price) OVER (PARTITION BY m.series_id ORDER BY m.d_idx
        ROWS BETWEEN 364 PRECEDING AND CURRENT ROW), 0) AS price_vs_max_365
FROM mart_all m
WINDOW w AS (PARTITION BY m.series_id ORDER BY m.d_idx);
