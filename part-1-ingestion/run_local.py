"""Run all three functions twice: real downloads, simulated S3. Nothing touches AWS.

Run: python run_local.py
"""
import os

# Fake settings, so this can never reach the real account.
os.environ.pop("AWS_PROFILE", None)
os.environ.update(
    BUCKET="test-bucket",
    AWS_ACCESS_KEY_ID="test",
    AWS_SECRET_ACCESS_KEY="test",
    AWS_DEFAULT_REGION="us-east-1",
)

from moto import mock_aws

import ingest_taxi
import ingest_weather
import ingest_zones

with mock_aws():
    s3 = ingest_taxi.s3
    s3.create_bucket(Bucket="test-bucket")
    for attempt in ("First run (should load)", "Second run (should skip)"):
        print(attempt)
        for fn in (ingest_taxi, ingest_weather, ingest_zones):
            result = fn.handler({"year": 2025, "month": 1}, None)
            print(f"  {fn.__name__:<15} {result['status']}")
    print("Files in the simulated bucket")
    for obj in s3.list_objects_v2(Bucket="test-bucket")["Contents"]:
        print(f"  {obj['Size']:>11,} bytes  {obj['Key']}")
