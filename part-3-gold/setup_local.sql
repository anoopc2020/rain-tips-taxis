-- Registers the bronze and silver files as tables, like the Glue crawler does on AWS.
-- Only needed on a laptop.
CREATE SCHEMA IF NOT EXISTS nyc_bronze;
CREATE SCHEMA IF NOT EXISTS nyc_silver;

CREATE TABLE IF NOT EXISTS nyc_bronze.taxi_zones (
  locationid VARCHAR, borough VARCHAR, zone VARCHAR, service_zone VARCHAR
) WITH (format = 'TEXTFILE', textfile_field_separator = ',', skip_header_line_count = 1,
        external_location = 'local:///bronze/taxi_zones');

CREATE TABLE IF NOT EXISTS nyc_silver.taxi_trips (
  vendor_id INT, pickup_ts TIMESTAMP, dropoff_ts TIMESTAMP, passenger_count INT,
  trip_miles DOUBLE, pu_location_id INT, do_location_id INT, payment_type INT,
  fare_amount DECIMAL(10,2), tip_amount DECIMAL(10,2), tolls_amount DECIMAL(10,2),
  total_amount DECIMAL(10,2), trip_minutes DOUBLE, pickup_hour TIMESTAMP,
  year VARCHAR, month VARCHAR
) WITH (format = 'PARQUET', partitioned_by = ARRAY['year', 'month'],
        external_location = 'local:///silver/taxi_trips');

CREATE TABLE IF NOT EXISTS nyc_silver.weather_hourly (
  weather_hour TIMESTAMP, temp_c DOUBLE, precip_mm DOUBLE, rain_mm DOUBLE,
  snowfall_cm DOUBLE, weather_code INT, wind_kmh DOUBLE,
  year VARCHAR, month VARCHAR
) WITH (format = 'PARQUET', partitioned_by = ARRAY['year', 'month'],
        external_location = 'local:///silver/weather_hourly');

CALL system.sync_partition_metadata('nyc_silver', 'taxi_trips', 'FULL');
CALL system.sync_partition_metadata('nyc_silver', 'weather_hourly', 'FULL');
