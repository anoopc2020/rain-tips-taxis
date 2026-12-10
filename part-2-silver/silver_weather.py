"""Flatten one month of hourly weather: bronze -> silver, in New York time.

Job parameters: --BASE (s3://your-bucket, or file:///data on a laptop), --YEAR, --MONTH
"""
import sys

from awsglue.context import GlueContext
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from pyspark.sql import Window
from pyspark.sql import functions as F

args = getResolvedOptions(sys.argv, ["BASE", "YEAR", "MONTH"])
spark = GlueContext(SparkContext()).spark_session
spark.conf.set("spark.sql.session.timeZone", "UTC")
spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")  # only replace this month

base, y, m = args["BASE"], int(args["YEAR"]), int(args["MONTH"])
w = spark.read.option("multiLine", True).json(
    f"{base}/bronze/weather_hourly/year={y}/month={m:02d}/").select("hourly.*")


def next_hour(col):
    """Open-Meteo's 3 p.m. rain fell between 2 and 3 p.m., so the 2 p.m. row needs it."""
    return F.lead(col).over(Window.orderBy("r.time"))


hours = (
    w.select(F.explode(F.arrays_zip("time", "temperature_2m", "precipitation", "rain",
                                    "snowfall", "weather_code", "wind_speed_10m")).alias("r"))
     .select(
        F.from_utc_timestamp(F.to_timestamp("r.time", "yyyy-MM-dd'T'HH:mm"),
                             "America/New_York").alias("weather_hour"),
        F.col("r.temperature_2m").alias("temp_c"),
        next_hour("r.precipitation").alias("precip_mm"),
        next_hour("r.rain").alias("rain_mm"),
        next_hour("r.snowfall").alias("snowfall_cm"),
        next_hour("r.weather_code").cast("int").alias("weather_code"),
        F.col("r.wind_speed_10m").alias("wind_kmh"),
     )
     .filter((F.year("weather_hour") == y) & (F.month("weather_hour") == m))
)

(hours.withColumn("year", F.lit(y)).withColumn("month", F.lit(m))
      .coalesce(1).write.mode("overwrite").partitionBy("year", "month")
      .parquet(f"{base}/silver/weather_hourly/"))
