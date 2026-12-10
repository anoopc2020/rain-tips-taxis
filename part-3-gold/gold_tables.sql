-- Register the gold output of the Glue job as Athena tables.
-- Run each statement separately in the Athena query editor (workgroup rain-tips-taxis).
-- Replace rain-tips-taxis-yourname with your bucket.

CREATE DATABASE IF NOT EXISTS nyc_gold;

CREATE EXTERNAL TABLE IF NOT EXISTS nyc_gold.dim_weather_hour (
  pickup_hour  timestamp,
  temp_c       double,
  precip_mm    double,
  snowfall_cm  double,
  is_raining   boolean,
  is_snowing   boolean,
  temp_band    string,
  `condition`  string
)
STORED AS PARQUET
LOCATION 's3://rain-tips-taxis-yourname/gold/dim_weather_hour/';

CREATE EXTERNAL TABLE IF NOT EXISTS nyc_gold.dim_zone (
  zone_key     int,
  borough      string,
  zone         string,
  service_zone string,
  is_airport   boolean
)
STORED AS PARQUET
LOCATION 's3://rain-tips-taxis-yourname/gold/dim_zone/';

CREATE EXTERNAL TABLE IF NOT EXISTS nyc_gold.dim_date (
  date_key      int,
  calendar_date date,
  day_name      string,
  is_weekend    boolean,
  month         int
)
STORED AS PARQUET
LOCATION 's3://rain-tips-taxis-yourname/gold/dim_date/';

CREATE EXTERNAL TABLE IF NOT EXISTS nyc_gold.dim_payment_type (
  payment_type_key int,
  payment_name     string
)
STORED AS PARQUET
LOCATION 's3://rain-tips-taxis-yourname/gold/dim_payment_type/';

CREATE EXTERNAL TABLE IF NOT EXISTS nyc_gold.fact_trip (
  date_key         int,
  pickup_hour      timestamp,
  pu_zone_key      int,
  do_zone_key      int,
  payment_type_key int,
  is_card          boolean,
  fare_amount      decimal(10,2),
  tip_amount       decimal(10,2),
  tip_pct          double,
  trip_miles       double,
  trip_minutes     double,
  total_amount     decimal(10,2),
  passenger_count  int
)
PARTITIONED BY (year int, month int)
STORED AS PARQUET
LOCATION 's3://rain-tips-taxis-yourname/gold/fact_trip/';

MSCK REPAIR TABLE nyc_gold.fact_trip;

CREATE EXTERNAL TABLE IF NOT EXISTS nyc_gold.agg_hourly_borough_weather (
  pickup_hour      timestamp,
  borough          string,
  `condition`      string,
  is_raining       boolean,
  trips            bigint,
  card_trips       bigint,
  avg_fare         double,
  avg_tip_pct_card double,
  avg_trip_minutes double
)
STORED AS PARQUET
LOCATION 's3://rain-tips-taxis-yourname/gold/agg_hourly_borough_weather/';

-- Check: every trip should find its hour of weather. Both numbers: 43,895,384.
SELECT COUNT(*) AS trips,
       COUNT(w.pickup_hour) AS trips_with_weather
FROM nyc_gold.fact_trip f
LEFT JOIN nyc_gold.dim_weather_hour w ON f.pickup_hour = w.pickup_hour;
