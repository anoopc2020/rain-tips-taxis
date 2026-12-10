"""Look at the data in your browser, with SQL. Read-only: it can't change the files.

Run: python explore.py     (press Enter in the terminal to stop)
"""
from pathlib import Path

import duckdb

DATA = (Path.home() / "rain-tips-taxis-data").as_posix()
TABLES = {
    "bronze.taxi_yellow": f"read_parquet('{DATA}/bronze/taxi_yellow/*/*/*.parquet', hive_partitioning = true)",
    "bronze.weather_hourly": f"read_json('{DATA}/bronze/weather_hourly/*/*/*.json', hive_partitioning = true)",
    "bronze.taxi_zones": f"read_csv('{DATA}/bronze/taxi_zones/*.csv')",
    "silver.taxi_trips": f"read_parquet('{DATA}/silver/taxi_trips/*/*/*.parquet', hive_partitioning = true)",
    "silver.weather_hourly": f"read_parquet('{DATA}/silver/weather_hourly/*/*/*.parquet', hive_partitioning = true)",
    "gold.fact_trip": f"read_parquet('{DATA}/gold/fact_trip/*/*/*', hive_partitioning = true)",
    "gold.dim_weather_hour": f"read_parquet('{DATA}/gold/dim_weather_hour/*')",
    "gold.dim_zone": f"read_parquet('{DATA}/gold/dim_zone/*')",
    "gold.dim_date": f"read_parquet('{DATA}/gold/dim_date/*')",
    "gold.dim_payment_type": f"read_parquet('{DATA}/gold/dim_payment_type/*')",
    "gold.agg_hourly_borough_weather": f"read_parquet('{DATA}/gold/agg_hourly_borough_weather/*')",
}

db = duckdb.connect()
for layer in ("bronze", "silver", "gold"):
    db.execute(f"CREATE SCHEMA {layer}")
for name, files in TABLES.items():
    try:
        db.execute(f"CREATE VIEW {name} AS SELECT * FROM {files}")
        print("ready:    ", name)
    except duckdb.Error as e:
        print("not ready:", name, "-", str(e).splitlines()[0])

db.execute("CALL start_ui()")
input("Open at http://localhost:4213. Press Enter here to stop.")
