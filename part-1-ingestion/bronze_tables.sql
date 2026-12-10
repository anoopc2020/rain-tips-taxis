-- Register the bronze files as Athena tables (instead of a Glue crawler).
-- Run each statement separately in the Athena query editor, in the nyc_bronze database.
-- Replace rain-tips-taxis-yourname with your bucket.

-- 1. Taxi trips: one Parquet file per month, in year=/month= folders.
CREATE EXTERNAL TABLE IF NOT EXISTS nyc_bronze.taxi_yellow (
  vendorid              int,
  tpep_pickup_datetime  timestamp,
  tpep_dropoff_datetime timestamp,
  passenger_count       bigint,
  trip_distance         double,
  ratecodeid            bigint,
  store_and_fwd_flag    string,
  pulocationid          int,
  dolocationid          int,
  payment_type          bigint,
  fare_amount           double,
  extra                 double,
  mta_tax               double,
  tip_amount            double,
  tolls_amount          double,
  improvement_surcharge double,
  total_amount          double,
  congestion_surcharge  double,
  airport_fee           double,
  cbd_congestion_fee    double
)
PARTITIONED BY (year int, month int)
STORED AS PARQUET
LOCATION 's3://rain-tips-taxis-yourname/bronze/taxi_yellow/';

-- 2. Tell Athena which year=/month= folders exist.
MSCK REPAIR TABLE nyc_bronze.taxi_yellow;

-- 3. Weather: one JSON document per month, hourly values stored as parallel arrays.
CREATE EXTERNAL TABLE IF NOT EXISTS nyc_bronze.weather_hourly (
  latitude           double,
  longitude          double,
  utc_offset_seconds int,
  timezone           string,
  hourly struct<
    time:           array<string>,
    temperature_2m: array<double>,
    precipitation:  array<double>,
    rain:           array<double>,
    snowfall:       array<double>,
    weather_code:   array<int>,
    wind_speed_10m: array<double>
  >
)
PARTITIONED BY (year int, month int)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe'
LOCATION 's3://rain-tips-taxis-yourname/bronze/weather_hourly/';

MSCK REPAIR TABLE nyc_bronze.weather_hourly;

-- 4. Zone names: a small CSV with quoted values and a header row.
CREATE EXTERNAL TABLE IF NOT EXISTS nyc_bronze.taxi_zones (
  locationid   string,
  borough      string,
  zone         string,
  service_zone string
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
LOCATION 's3://rain-tips-taxis-yourname/bronze/taxi_zones/'
TBLPROPERTIES ('skip.header.line.count' = '1');

-- 5. Sanity check: trips per month.
SELECT year, month, COUNT(*) AS trips
FROM nyc_bronze.taxi_yellow
GROUP BY year, month
ORDER BY year, month;
