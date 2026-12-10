"""Download all of 2025 to this laptop, in the same folder layout as the S3 bucket.

Runs the Part 1 functions against a simulated S3, then copies each file to disk.
Nothing touches AWS. Files already on disk are skipped.

Run: python download_bronze.py
"""
import os
import sys
from pathlib import Path

# Fake settings, so this can never reach the real account.
os.environ.pop("AWS_PROFILE", None)
os.environ.update(
    BUCKET="test-bucket",
    AWS_ACCESS_KEY_ID="test",
    AWS_SECRET_ACCESS_KEY="test",
    AWS_DEFAULT_REGION="us-east-1",
)
sys.path.insert(0, str(Path(__file__).parent.parent / "part-1-ingestion"))

from moto import mock_aws

import ingest_taxi
import ingest_weather
import ingest_zones

DATA = Path.home() / "rain-tips-taxis-data"  # outside OneDrive, so it doesn't sync

# The functions skip files that exist. Here, "exists" means "is on this laptop".
for module in (ingest_taxi, ingest_weather, ingest_zones):
    module.exists = lambda key: (DATA / key).exists()


def download(fn, event):
    with mock_aws():
        ingest_taxi.s3.create_bucket(Bucket="test-bucket")
        result = fn.handler(event, None)
        if result["status"] == "loaded":
            path = DATA / result["key"]
            path.parent.mkdir(parents=True, exist_ok=True)
            body = ingest_taxi.s3.get_object(Bucket="test-bucket", Key=result["key"])["Body"].read()
            path.write_bytes(body)
        print(result["status"], result["key"])


download(ingest_zones, {})
for month in range(1, 13):
    for fn in (ingest_taxi, ingest_weather):
        download(fn, {"year": 2025, "month": month})
