"""Copy one month of hourly New York weather into the bronze layer in S3."""
import json
import urllib.parse
import urllib.request
from datetime import date

from ingest_taxi import BUCKET, default_month, exists, s3


def handler(event, context):
    if "year" in event:
        y, m = int(event["year"]), int(event["month"])
    else:
        y, m = default_month()
    key = f"bronze/weather_hourly/year={y}/month={m:02d}/open_meteo_{y}-{m:02d}.json"
    if exists(key):
        return {"status": "skipped", "key": key}
    # Ask for UTC: with a New York time zone, Open-Meteo uses one fixed offset for every
    # hour, so half the year comes back an hour off. Silver converts to New York time.
    # Include the 1st of the next month, because that's when the month's last evening
    # in New York happens in UTC.
    next_month = date(y + m // 12, m % 12 + 1, 1)
    params = {
        "latitude": 40.71, "longitude": -74.01,
        "start_date": f"{y}-{m:02d}-01", "end_date": next_month.isoformat(),
        "hourly": "temperature_2m,precipitation,rain,snowfall,weather_code,wind_speed_10m",
        "timezone": "GMT",
    }
    url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=60) as resp:
        body = resp.read()
    json.loads(body)  # fail loudly on a bad response instead of saving junk
    s3.put_object(Bucket=BUCKET, Key=key, Body=body, ContentType="application/json")
    return {"status": "loaded", "key": key}
