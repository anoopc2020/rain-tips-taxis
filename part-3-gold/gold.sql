-- The gold layer: a star schema, in Athena SQL.
-- On AWS: put your bucket name in the paths, and run one statement at a time in Athena.
CREATE SCHEMA nyc_gold;

-- Weather, one row per hour
CREATE TABLE nyc_gold.dim_weather_hour
WITH (format = 'PARQUET', external_location = 's3://rain-tips-taxis-yourname/gold/dim_weather_hour/') AS
SELECT pickup_hour, temp_c, precip_mm, snowfall_cm,
       precip_mm >= 0.1 AND snowfall_cm = 0 AS is_raining,
       snowfall_cm > 0 AS is_snowing,
       CASE WHEN temp_c < 0 THEN 'freezing' WHEN temp_c < 10 THEN 'cold'
            WHEN temp_c < 20 THEN 'mild' WHEN temp_c < 28 THEN 'warm' ELSE 'hot' END AS temp_band,
       CASE WHEN weather_code = 0 THEN 'clear'
            WHEN weather_code <= 3 THEN 'cloudy'
            WHEN weather_code IN (45, 48) THEN 'fog'
            WHEN weather_code BETWEEN 51 AND 57 THEN 'drizzle'
            WHEN weather_code BETWEEN 61 AND 67 OR weather_code BETWEEN 80 AND 82 THEN 'rain'
            WHEN weather_code BETWEEN 71 AND 77 OR weather_code IN (85, 86) THEN 'snow'
            WHEN weather_code >= 95 THEN 'thunderstorm'
            ELSE 'other' END AS condition
FROM (
  SELECT weather_hour AS pickup_hour, AVG(temp_c) AS temp_c, MAX(precip_mm) AS precip_mm,
         MAX(snowfall_cm) AS snowfall_cm, MAX(weather_code) AS weather_code
  FROM nyc_silver.weather_hourly
  GROUP BY weather_hour
);

-- Zones (the replace() calls remove quote marks the CSV reader can leave around text)
CREATE TABLE nyc_gold.dim_zone
WITH (format = 'PARQUET', external_location = 's3://rain-tips-taxis-yourname/gold/dim_zone/') AS
SELECT zone_key, borough, zone, service_zone,
       service_zone IN ('Airports', 'EWR') AS is_airport
FROM (
  SELECT CAST(locationid AS INT) AS zone_key, replace(borough, '"', '') AS borough,
         replace(zone, '"', '') AS zone, replace(service_zone, '"', '') AS service_zone
  FROM nyc_bronze.taxi_zones
);

-- Dates
CREATE TABLE nyc_gold.dim_date
WITH (format = 'PARQUET', external_location = 's3://rain-tips-taxis-yourname/gold/dim_date/') AS
SELECT CAST(date_format(d, '%Y%m%d') AS INT) AS date_key, d AS calendar_date,
       date_format(d, '%W') AS day_name, day_of_week(d) IN (6, 7) AS is_weekend, month(d) AS month
FROM UNNEST(sequence(DATE '2025-01-01', DATE '2025-12-31', INTERVAL '1' DAY)) AS t(d);

-- Payment types
CREATE TABLE nyc_gold.dim_payment_type
WITH (format = 'PARQUET', external_location = 's3://rain-tips-taxis-yourname/gold/dim_payment_type/') AS
SELECT * FROM (VALUES (0, 'Flex fare'), (1, 'Credit card'), (2, 'Cash'), (3, 'No charge'),
                      (4, 'Dispute'), (5, 'Unknown'), (6, 'Voided trip'))
  AS t(payment_type_key, payment_name);

-- The fact table, one row per trip
CREATE TABLE nyc_gold.fact_trip
WITH (format = 'PARQUET', external_location = 's3://rain-tips-taxis-yourname/gold/fact_trip/',
      partitioned_by = ARRAY['year', 'month']) AS
SELECT CAST(date_format(pickup_ts, '%Y%m%d') AS INT) AS date_key,
       pickup_hour,
       pu_location_id AS pu_zone_key,
       do_location_id AS do_zone_key,
       payment_type AS payment_type_key,
       payment_type = 1 AS is_card,
       fare_amount, tip_amount,
       CAST(tip_amount AS DOUBLE) / fare_amount AS tip_pct,
       trip_miles, trip_minutes, total_amount, passenger_count,
       year, month
FROM nyc_silver.taxi_trips;

-- The summary mart
CREATE TABLE nyc_gold.agg_hourly_borough_weather
WITH (format = 'PARQUET', external_location = 's3://rain-tips-taxis-yourname/gold/agg_hourly_borough_weather/') AS
SELECT f.pickup_hour, z.borough, w.condition, w.is_raining,
       COUNT(*) AS trips,
       COUNT_IF(f.is_card) AS card_trips,
       CAST(AVG(f.fare_amount) AS DOUBLE) AS avg_fare,
       AVG(CASE WHEN f.is_card THEN f.tip_pct END) AS avg_tip_pct_card,
       AVG(f.trip_minutes) AS avg_trip_minutes
FROM nyc_gold.fact_trip f
JOIN nyc_gold.dim_zone z ON f.pu_zone_key = z.zone_key
LEFT JOIN nyc_gold.dim_weather_hour w ON f.pickup_hour = w.pickup_hour
GROUP BY 1, 2, 3, 4;
