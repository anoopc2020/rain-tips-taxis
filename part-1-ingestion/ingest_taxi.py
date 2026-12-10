"""Copy one month of NYC yellow taxi trips into the bronze layer in S3."""
import os
import urllib.request
from datetime import date

import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET"]
URL = "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_{y}-{m:02d}.parquet"


def exists(key):
    try:
        s3.head_object(Bucket=BUCKET, Key=key)
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
            return False
        raise


def default_month(lag=3):
    """TLC publishes ~2 months late, so by default load the month 3 months back."""
    t = date.today()
    total = t.year * 12 + (t.month - 1) - lag
    return total // 12, total % 12 + 1


def handler(event, context):
    if "year" in event:
        y, m = int(event["year"]), int(event["month"])
    else:
        y, m = default_month()
    key = f"bronze/taxi_yellow/year={y}/month={m:02d}/yellow_tripdata_{y}-{m:02d}.parquet"
    if exists(key):
        return {"status": "skipped", "key": key}
    url = URL.format(y=y, m=m)
    with urllib.request.urlopen(url, timeout=240) as resp:
        # Read the whole file before saving: read() raises an error if the download
        # is cut short. Streaming it to S3 would save the partial file instead.
        body = resp.read()
    s3.put_object(Bucket=BUCKET, Key=key, Body=body, Metadata={"source_url": url})
    return {"status": "loaded", "key": key}
