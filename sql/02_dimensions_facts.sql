-- Dimensions (calendar, product/store hierarchy) and the long-format sales fact.
CREATE OR REPLACE TABLE dim_calendar AS
SELECT CAST(substr(d, 3) AS INTEGER) AS d_idx, d, CAST(date AS DATE) AS date, wm_yr_wk,
       weekday, wday, month, year, event_name_1, event_type_1, snap_CA, snap_TX, snap_WI
FROM stg_calendar;

CREATE OR REPLACE TABLE dim_series AS
SELECT id AS series_id, item_id, dept_id, cat_id, store_id, state_id
FROM stg_sales_wide
ORDER BY id;

-- Wide -> long. Regex anchored so id columns are untouched.
CREATE OR REPLACE TABLE fact_sales AS
SELECT id AS series_id, CAST(substr(d, 3) AS INTEGER) AS d_idx, CAST(sales AS DOUBLE) AS sales
FROM (UNPIVOT stg_sales_wide ON COLUMNS('^d_[0-9]+$') INTO NAME d VALUE sales);

CREATE OR REPLACE TABLE meta AS
SELECT (SELECT max(d_idx) FROM fact_sales) AS n_days, (SELECT max(d_idx) FROM dim_calendar) AS n_cal_days;
