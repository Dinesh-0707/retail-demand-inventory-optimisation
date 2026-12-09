-- Stage raw M5-format CSVs. {RAW} is substituted by rdie.sqlrun.
CREATE OR REPLACE TABLE stg_calendar   AS SELECT * FROM read_csv_auto('{RAW}/calendar.csv');
CREATE OR REPLACE TABLE stg_prices     AS SELECT * FROM read_csv_auto('{RAW}/sell_prices.csv');
CREATE OR REPLACE TABLE stg_sales_wide AS SELECT * FROM read_csv_auto('{RAW}/sales_train_evaluation.csv');
