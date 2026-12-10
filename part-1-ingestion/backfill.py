"""Load all of 2025 by calling the deployed Lambda functions once per month.

This runs on AWS. It's safe to run again: months already loaded are skipped.
"""
import json

import boto3

lam = boto3.client("lambda")
for month in range(1, 13):
    for fn in ("ingest_taxi", "ingest_weather"):
        payload = json.dumps({"year": 2025, "month": month})
        r = lam.invoke(FunctionName=fn, Payload=payload)
        print(fn, month, r["Payload"].read().decode())
