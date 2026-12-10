"""Copy the taxi zone lookup (zone number -> name) into the bronze layer in S3."""
import urllib.request

from ingest_taxi import BUCKET, exists, s3

URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"
KEY = "bronze/taxi_zones/taxi_zone_lookup.csv"


def handler(event, context):
    if exists(KEY):
        return {"status": "skipped", "key": KEY}
    with urllib.request.urlopen(URL, timeout=60) as resp:
        body = resp.read()
    s3.put_object(Bucket=BUCKET, Key=KEY, Body=body, ContentType="text/csv")
    return {"status": "loaded", "key": KEY}
