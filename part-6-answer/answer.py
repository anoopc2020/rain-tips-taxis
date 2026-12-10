"""The answer: do New Yorkers tip more when it rains?   SPOILERS!

Card rides only, because cash tips aren't recorded. Tips over 100% of the fare are left out,
and so are snowy hours, so "dry" really means dry.

Run: python answer.py     (needs the gold tables built)
"""
from pathlib import Path

import duckdb

GOLD = (Path.home() / "rain-tips-taxis-data" / "gold").as_posix()
db = duckdb.connect()
db.execute("CREATE SCHEMA gold")
for t, path in (("fact_trip", "*/*/*"), ("dim_weather_hour", "*"), ("dim_zone", "*")):
    db.execute(f"CREATE VIEW gold.{t} AS SELECT * FROM read_parquet('{GOLD}/{t}/{path}', hive_partitioning = false)")

db.execute("""
CREATE VIEW card_trips AS
SELECT f.tip_pct, f.pickup_hour, w.is_raining, z.borough
FROM gold.fact_trip f
JOIN gold.dim_weather_hour w ON f.pickup_hour = w.pickup_hour
JOIN gold.dim_zone z ON f.pu_zone_key = z.zone_key
WHERE f.is_card = true AND f.tip_pct BETWEEN 0 AND 1 AND NOT w.is_snowing
""")


def compare(title, group):
    """Average and median tip, dry vs rainy, for each value of `group`."""
    print(f"\n{title}")
    print(db.sql(f"""
        SELECT {group} AS "group",
               COUNT(*) FILTER (NOT is_raining) AS dry_trips,
               COUNT(*) FILTER (is_raining) AS rainy_trips,
               ROUND(100 * AVG(tip_pct) FILTER (NOT is_raining), 2) AS dry_avg_tip,
               ROUND(100 * AVG(tip_pct) FILTER (is_raining), 2) AS rainy_avg_tip,
               ROUND(100 * MEDIAN(tip_pct) FILTER (NOT is_raining), 2) AS dry_median_tip,
               ROUND(100 * MEDIAN(tip_pct) FILTER (is_raining), 2) AS rainy_median_tip
        FROM card_trips GROUP BY 1 ORDER BY 1"""))


compare("The answer (tips as a % of the fare)", "'all rides'")
compare("Check 1: the same hour of the day", "EXTRACT(HOUR FROM pickup_hour)")
compare("Check 2: the same borough", "borough")
compare("Check 3: the same month", "EXTRACT(MONTH FROM pickup_hour)")

print("\nCheck 4: like for like (same month, hour, borough, and weekday or weekend)")
print(db.sql("""
    WITH groups AS (
      SELECT MONTH(pickup_hour) AS m, HOUR(pickup_hour) AS h, DAYOFWEEK(pickup_hour) IN (0, 6) AS weekend, borough,
             AVG(tip_pct) FILTER (is_raining) AS rainy, AVG(tip_pct) FILTER (NOT is_raining) AS dry,
             COUNT(*) FILTER (is_raining) AS rainy_trips
      FROM card_trips GROUP BY ALL)
    SELECT ROUND(100 * SUM(dry * rainy_trips) / SUM(rainy_trips), 2) AS dry_avg_tip,
           ROUND(100 * SUM(rainy * rainy_trips) / SUM(rainy_trips), 2) AS rainy_avg_tip
    FROM groups WHERE rainy IS NOT NULL AND dry IS NOT NULL"""))
