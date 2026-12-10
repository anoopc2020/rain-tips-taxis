-- Load the gold star schema into Redshift Serverless.
-- Run in Query editor v2, connected to your workgroup, database dev.
-- Replace rain-tips-taxis-yourname with your bucket.
-- COPY maps Parquet columns by position, so the column order must match the files.
-- fact_trip has no year/month columns: those live in the folder names, not inside the files.

CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE gold.fact_trip (
  date_key         INTEGER,
  pickup_hour      TIMESTAMP,
  pu_zone_key      INTEGER,
  do_zone_key      INTEGER,
  payment_type_key INTEGER,
  is_card          BOOLEAN,
  fare_amount      DECIMAL(10,2),
  tip_amount       DECIMAL(10,2),
  tip_pct          DOUBLE PRECISION,
  trip_miles       DOUBLE PRECISION,
  trip_minutes     DOUBLE PRECISION,
  total_amount     DECIMAL(10,2),
  passenger_count  INTEGER
) SORTKEY (pickup_hour);

CREATE TABLE gold.dim_weather_hour (
  pickup_hour TIMESTAMP, temp_c DOUBLE PRECISION, precip_mm DOUBLE PRECISION,
  snowfall_cm DOUBLE PRECISION, is_raining BOOLEAN, is_snowing BOOLEAN,
  temp_band VARCHAR(16), condition VARCHAR(16)
);

CREATE TABLE gold.dim_zone (
  zone_key INTEGER, borough VARCHAR(32), zone VARCHAR(64),
  service_zone VARCHAR(32), is_airport BOOLEAN
);

CREATE TABLE gold.dim_date (
  date_key INTEGER, calendar_date DATE, day_name VARCHAR(16),
  is_weekend BOOLEAN, month INTEGER
);

CREATE TABLE gold.dim_payment_type (payment_type_key INTEGER, payment_name VARCHAR(32));

CREATE TABLE gold.agg_hourly_borough_weather (
  pickup_hour TIMESTAMP, borough VARCHAR(32), condition VARCHAR(16), is_raining BOOLEAN,
  trips BIGINT, card_trips BIGINT, avg_fare DOUBLE PRECISION,
  avg_tip_pct_card DOUBLE PRECISION, avg_trip_minutes DOUBLE PRECISION
);

COPY gold.fact_trip FROM 's3://rain-tips-taxis-yourname/gold/fact_trip/' IAM_ROLE default FORMAT AS PARQUET;
COPY gold.dim_weather_hour FROM 's3://rain-tips-taxis-yourname/gold/dim_weather_hour/' IAM_ROLE default FORMAT AS PARQUET;
COPY gold.dim_zone FROM 's3://rain-tips-taxis-yourname/gold/dim_zone/' IAM_ROLE default FORMAT AS PARQUET;
COPY gold.dim_date FROM 's3://rain-tips-taxis-yourname/gold/dim_date/' IAM_ROLE default FORMAT AS PARQUET;
COPY gold.dim_payment_type FROM 's3://rain-tips-taxis-yourname/gold/dim_payment_type/' IAM_ROLE default FORMAT AS PARQUET;
COPY gold.agg_hourly_borough_weather FROM 's3://rain-tips-taxis-yourname/gold/agg_hourly_borough_weather/' IAM_ROLE default FORMAT AS PARQUET;

-- Check: the counts should match Athena exactly.
SELECT 'fact_trip' AS tbl, COUNT(*) AS row_count FROM gold.fact_trip
UNION ALL SELECT 'dim_weather_hour', COUNT(*) FROM gold.dim_weather_hour
UNION ALL SELECT 'dim_zone', COUNT(*) FROM gold.dim_zone
UNION ALL SELECT 'dim_date', COUNT(*) FROM gold.dim_date
UNION ALL SELECT 'dim_payment_type', COUNT(*) FROM gold.dim_payment_type
UNION ALL SELECT 'agg_hourly_borough_weather', COUNT(*) FROM gold.agg_hourly_borough_weather
ORDER BY 1;

-- A first taste of the star schema: busiest pickup boroughs by weather.
SELECT z.borough, w.condition, COUNT(*) AS trips
FROM gold.fact_trip f
JOIN gold.dim_zone z ON f.pu_zone_key = z.zone_key
JOIN gold.dim_weather_hour w ON f.pickup_hour = w.pickup_hour
GROUP BY 1, 2
ORDER BY trips DESC
LIMIT 10;
