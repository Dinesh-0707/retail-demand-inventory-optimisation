-- Analytical mart: one row per series x day, history PLUS the 28 future days (sales NULL) so the same
-- feature SQL serves backtests and the production forecast. Future prices: last known weekly price carried
-- forward if the price file does not already contain them.
CREATE OR REPLACE TABLE mart_all AS
WITH grid AS (
  SELECT s.series_id, s.item_id, s.dept_id, s.cat_id, s.store_id, s.state_id, c.d_idx, c.date, c.wm_yr_wk,
         c.wday, c.month, c.event_name_1, c.event_type_1,
         CASE s.state_id WHEN 'CA' THEN c.snap_CA WHEN 'TX' THEN c.snap_TX ELSE c.snap_WI END AS snap
  FROM dim_series s CROSS JOIN dim_calendar c
)
SELECT g.*, f.sales, p.sell_price
FROM grid g
LEFT JOIN fact_sales f ON f.series_id = g.series_id AND f.d_idx = g.d_idx
LEFT JOIN stg_prices p ON p.store_id = g.store_id AND p.item_id = g.item_id AND p.wm_yr_wk = g.wm_yr_wk;

-- Fill missing prices (pre-launch / beyond file) with the last known price for that item-store.
CREATE OR REPLACE TABLE mart_all AS
SELECT * REPLACE (COALESCE(sell_price, LAST_VALUE(sell_price IGNORE NULLS) OVER (
         PARTITION BY series_id ORDER BY d_idx ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)) AS sell_price)
FROM mart_all;
