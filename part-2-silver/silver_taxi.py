"""Clean one month of taxi trips: bronze -> silver. Counts every row it drops.

Job parameters: --BASE (s3://your-bucket, or file:///data on a laptop), --YEAR, --MONTH
"""
import sys

from awsglue.context import GlueContext
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from pyspark.sql import functions as F

args = getResolvedOptions(sys.argv, ["BASE", "YEAR", "MONTH"])
spark = GlueContext(SparkContext()).spark_session
spark.conf.set("spark.sql.session.timeZone", "UTC")  # keep NYC wall-clock times as-is
spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")  # only replace this month

base, y, m = args["BASE"], int(args["YEAR"]), int(args["MONTH"])
raw = spark.read.parquet(f"{base}/bronze/taxi_yellow/year={y}/month={m:02d}/")

money = ["fare_amount", "tip_amount", "tolls_amount", "total_amount"]
trips = (
    raw.select(
        F.col("VendorID").cast("int").alias("vendor_id"),
        F.col("tpep_pickup_datetime").cast("timestamp").alias("pickup_ts"),
        F.col("tpep_dropoff_datetime").cast("timestamp").alias("dropoff_ts"),
        F.col("passenger_count").cast("int").alias("passenger_count"),
        F.col("trip_distance").cast("double").alias("trip_miles"),
        F.col("PULocationID").cast("int").alias("pu_location_id"),
        F.col("DOLocationID").cast("int").alias("do_location_id"),
        F.col("payment_type").cast("int").alias("payment_type"),
        *[F.col(c).cast("decimal(10,2)").alias(c) for c in money],
    )
    .withColumn("trip_minutes",
                (F.unix_timestamp("dropoff_ts") - F.unix_timestamp("pickup_ts")) / 60.0)
    .withColumn("pickup_hour", F.date_trunc("hour", "pickup_ts"))
)

rules = [
    ("pickup outside month", (F.year("pickup_ts") == y) & (F.month("pickup_ts") == m)),
    ("bad trip length", (F.col("trip_minutes") > 0) & (F.col("trip_minutes") <= 180)),
    ("bad distance", (F.col("trip_miles") > 0) & (F.col("trip_miles") <= 100)),
    ("fare under $3", F.col("fare_amount") >= 3),  # the meter starts at $3
]

df = trips.cache()
dropped = [("rows read", df.count())]
for name, keep in rules:
    before = df.count()
    df = df.filter(keep).cache()
    dropped.append((name, before - df.count()))

before = df.count()
df = df.dropDuplicates(["vendor_id", "pickup_ts", "dropoff_ts",
                        "pu_location_id", "do_location_id", "fare_amount"]).cache()
dropped.append(("duplicates", before - df.count()))

(df.withColumn("year", F.lit(y)).withColumn("month", F.lit(m))
   .write.mode("overwrite").partitionBy("year", "month")
   .parquet(f"{base}/silver/taxi_trips/"))

(spark.createDataFrame(dropped, ["rule", "rows"])
   .coalesce(1).write.mode("overwrite").option("header", True)
   .csv(f"{base}/silver/_quality/taxi_trips/year={y}/month={m:02d}/"))
