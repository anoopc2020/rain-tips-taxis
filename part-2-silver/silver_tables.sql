-- Register the silver output as Athena tables.
-- Run each statement separately in the Athena query editor (workgroup rain-tips-taxis).
-- Replace rain-tips-taxis-yourname with your bucket.

-- 1. A database for the clean layer.
CREATE DATABASE IF NOT EXISTS nyc_silver;

-- 2. Clean taxi trips, partitioned the way the Glue job writes them.
CREATE EXTERNAL TABLE IF NOT EXISTS nyc_silver.taxi_trips (
  vendor_id       int,
  pickup_ts       timestamp,
  dropoff_ts      timestamp,
  passenger_count int,
  trip_miles      double,
  pu_location_id  int,
  do_location_id  int,
  payment_type    int,
  fare_amount     decimal(10,2),
  tip_amount      decimal(10,2),
  tolls_amount    decimal(10,2),
  total_amount    decimal(10,2),
  trip_minutes    double,
  pickup_hour     timestamp
)
PARTITIONED BY (year int, month int)
STORED AS PARQUET
LOCATION 's3://rain-tips-taxis-yourname/silver/taxi_trips/';

MSCK REPAIR TABLE nyc_silver.taxi_trips;

-- 3. Hourly weather in New York time.
CREATE EXTERNAL TABLE IF NOT EXISTS nyc_silver.weather_hourly (
  weather_hour timestamp,
  temp_c       double,
  precip_mm    double,
  rain_mm      double,
  snowfall_cm  double,
  weather_code int,
  wind_kmh     double
)
PARTITIONED BY (year int, month int)
STORED AS PARQUET
LOCATION 's3://rain-tips-taxis-yourname/silver/weather_hourly/';

MSCK REPAIR TABLE nyc_silver.weather_hourly;

-- 4. The data-quality report: rows dropped per rule, per month.
CREATE EXTERNAL TABLE IF NOT EXISTS nyc_silver.taxi_quality (
  rule      string,
  row_count bigint
)
PARTITIONED BY (year int, month int)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
LOCATION 's3://rain-tips-taxis-yourname/silver/_quality/taxi_trips/'
TBLPROPERTIES ('skip.header.line.count' = '1');

MSCK REPAIR TABLE nyc_silver.taxi_quality;

-- 5. Where every row went, for the whole year.
SELECT rule, SUM(row_count) AS total_rows
FROM nyc_silver.taxi_quality
GROUP BY rule
ORDER BY total_rows DESC;

-- 6. Rows kept: should be 43,895,384.
SELECT COUNT(*) AS trips_kept FROM nyc_silver.taxi_trips;

-- 7. Daylight-saving check: only March 9 (23 hours) and November 2 (25) should appear.
SELECT date(weather_hour) AS day, COUNT(*) AS hours
FROM nyc_silver.weather_hourly
GROUP BY 1 HAVING COUNT(*) <> 24
ORDER BY 1;
