-- Product/store hierarchy aggregates used for hierarchical forecast evaluation & reconciliation.
CREATE OR REPLACE TABLE agg_daily AS
SELECT 'total'      AS level, 'total' AS node, d_idx, SUM(sales) AS sales FROM mart_all WHERE sales IS NOT NULL GROUP BY d_idx
UNION ALL SELECT 'state',      state_id,                    d_idx, SUM(sales) FROM mart_all WHERE sales IS NOT NULL GROUP BY state_id, d_idx
UNION ALL SELECT 'store',      store_id,                    d_idx, SUM(sales) FROM mart_all WHERE sales IS NOT NULL GROUP BY store_id, d_idx
UNION ALL SELECT 'category',   cat_id,                      d_idx, SUM(sales) FROM mart_all WHERE sales IS NOT NULL GROUP BY cat_id, d_idx
UNION ALL SELECT 'department', dept_id,                     d_idx, SUM(sales) FROM mart_all WHERE sales IS NOT NULL GROUP BY dept_id, d_idx
UNION ALL SELECT 'store_cat',  store_id || '|' || cat_id,   d_idx, SUM(sales) FROM mart_all WHERE sales IS NOT NULL GROUP BY store_id, cat_id, d_idx
UNION ALL SELECT 'store_dept', store_id || '|' || dept_id,  d_idx, SUM(sales) FROM mart_all WHERE sales IS NOT NULL GROUP BY store_id, dept_id, d_idx;

-- Business-facing summary: revenue and volume by category x store (also used in the data dictionary examples).
CREATE OR REPLACE VIEW v_category_store_summary AS
SELECT cat_id, store_id, SUM(sales) AS units, ROUND(SUM(sales * sell_price), 2) AS revenue,
       ROUND(AVG(CASE WHEN sales = 0 THEN 1.0 ELSE 0.0 END), 3) AS zero_sales_share
FROM mart_all WHERE sales IS NOT NULL GROUP BY cat_id, store_id;
