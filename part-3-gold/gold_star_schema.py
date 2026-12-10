"""Build the gold star schema from silver: four dimensions, one fact table, one summary.

Job parameters: --BASE (s3://your-bucket, or file:///data on a laptop)
"""
import sys

from awsglue.context import GlueContext
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext

args = getResolvedOptions(sys.argv, ["BASE"])
spark = GlueContext(SparkContext()).spark_session
spark.conf.set("spark.sql.session.timeZone", "UTC")  # keep NYC wall-clock times as-is
base = args["BASE"]

# Inputs: the silver tables from Part 2 and the zone lookup from Part 1.
spark.read.parquet(f"{base}/silver/taxi_trips/").createOrReplaceTempView("trips")
spark.read.parquet(f"{base}/silver/weather_hourly/").createOrReplaceTempView("weather")
(spark.read.option("header", True).csv(f"{base}/bronze/taxi_zones/")
      .createOrReplaceTempView("zones"))

tables = {
    # Weather, one row per hour. Grouping by hour also protects the join
    # from the repeated hour when clocks go back in November.
    "dim_weather_hour": """
        SELECT pickup_hour, temp_c, precip_mm, snowfall_cm,
               precip_mm >= 0.1 AND snowfall_cm = 0 AS is_raining,
               snowfall_cm > 0 AS is_snowing,
               CASE WHEN temp_c < 0 THEN 'freezing' WHEN temp_c < 10 THEN 'cold'
                    WHEN temp_c < 20 THEN 'mild' WHEN temp_c < 28 THEN 'warm'
                    ELSE 'hot' END AS temp_band,
               CASE WHEN weather_code = 0 THEN 'clear'
                    WHEN weather_code <= 3 THEN 'cloudy'
                    WHEN weather_code IN (45, 48) THEN 'fog'
                    WHEN weather_code BETWEEN 51 AND 57 THEN 'drizzle'
                    WHEN weather_code BETWEEN 61 AND 67
                      OR weather_code BETWEEN 80 AND 82 THEN 'rain'
                    WHEN weather_code BETWEEN 71 AND 77
                      OR weather_code IN (85, 86) THEN 'snow'
                    WHEN weather_code >= 95 THEN 'thunderstorm'
                    ELSE 'other' END AS condition
        FROM (SELECT weather_hour AS pickup_hour, AVG(temp_c) AS temp_c,
                     MAX(precip_mm) AS precip_mm, MAX(snowfall_cm) AS snowfall_cm,
                     MAX(weather_code) AS weather_code
              FROM weather GROUP BY weather_hour)""",

    # Taxi zones, with an airport flag.
    "dim_zone": """
        SELECT CAST(LocationID AS INT) AS zone_key, Borough AS borough, Zone AS zone,
               service_zone, service_zone IN ('Airports', 'EWR') AS is_airport
        FROM zones""",

    # Dates, generated rather than loaded.
    "dim_date": """
        SELECT CAST(date_format(d, 'yyyyMMdd') AS INT) AS date_key, d AS calendar_date,
               date_format(d, 'EEEE') AS day_name,
               dayofweek(d) IN (1, 7) AS is_weekend,  -- Spark counts Sunday as 1
               month(d) AS month
        FROM (SELECT explode(sequence(DATE '2025-01-01', DATE '2025-12-31',
                                      INTERVAL 1 DAY)) AS d)""",

    # Payment types, from the TLC data dictionary.
    "dim_payment_type": """
        SELECT * FROM VALUES (0, 'Flex fare'), (1, 'Credit card'), (2, 'Cash'),
                             (3, 'No charge'), (4, 'Dispute'), (5, 'Unknown'),
                             (6, 'Voided trip')
        AS t(payment_type_key, payment_name)""",

    # One row per trip. Silver already removed fares under $3, so tip_pct
    # never divides by zero; the DOUBLE casts keep the division from rounding.
    "fact_trip": """
        SELECT CAST(date_format(pickup_ts, 'yyyyMMdd') AS INT) AS date_key,
               pickup_hour,
               pu_location_id AS pu_zone_key,
               do_location_id AS do_zone_key,
               payment_type AS payment_type_key,
               payment_type = 1 AS is_card,
               fare_amount, tip_amount,
               CAST(tip_amount AS DOUBLE) / CAST(fare_amount AS DOUBLE) AS tip_pct,
               trip_miles, trip_minutes, total_amount, passenger_count,
               year, month
        FROM trips""",
}

for name, sql in tables.items():
    df = spark.sql(sql)
    if name == "fact_trip":
        (df.repartition("year", "month")            # one file per month
           .write.mode("overwrite").partitionBy("year", "month")
           .parquet(f"{base}/gold/{name}/"))
    else:
        df.coalesce(1).write.mode("overwrite").parquet(f"{base}/gold/{name}/")
    spark.read.parquet(f"{base}/gold/{name}/").createOrReplaceTempView(name)

# The summary mart: one row per hour, borough and weather. Answers most
# questions without touching 44 million rows. Tips are averaged over card
# trips only, because cash tips aren't recorded.
(spark.sql("""
    SELECT f.pickup_hour, z.borough, w.condition, w.is_raining,
           COUNT(*) AS trips,
           COUNT_IF(f.is_card) AS card_trips,
           CAST(AVG(f.fare_amount) AS DOUBLE) AS avg_fare,
           AVG(CASE WHEN f.is_card THEN f.tip_pct END) AS avg_tip_pct_card,
           AVG(f.trip_minutes) AS avg_trip_minutes
    FROM fact_trip f
    JOIN dim_zone z ON f.pu_zone_key = z.zone_key
    LEFT JOIN dim_weather_hour w ON f.pickup_hour = w.pickup_hour
    GROUP BY 1, 2, 3, 4""")
   .coalesce(1).write.mode("overwrite")
   .parquet(f"{base}/gold/agg_hourly_borough_weather/"))
