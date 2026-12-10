"""Tests for ingest_taxi.py, using a simulated S3 (moto). Nothing here touches AWS.

Run: python -m unittest -v
"""
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

# Fake settings, so a test can never reach the real account.
os.environ.pop("AWS_PROFILE", None)
os.environ.update(
    BUCKET="test-bucket",
    AWS_ACCESS_KEY_ID="test",
    AWS_SECRET_ACCESS_KEY="test",
    AWS_DEFAULT_REGION="us-east-1",
)

from moto import mock_aws

import ingest_taxi

KEY = "bronze/taxi_yellow/year=2025/month=01/yellow_tripdata_2025-01.parquet"
EVENT = {"year": 2025, "month": 1}
FILE = b"x" * 20_000_000  # over 8 MB, where boto3 switches to multipart uploads


class FakeTLC(BaseHTTPRequestHandler):
    """Serves FILE, or only half of it when `truncate` is on."""
    truncate = False

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", str(len(FILE)))
        self.end_headers()
        self.wfile.write(FILE[:len(FILE) // 2] if self.truncate else FILE)

    def log_message(self, *args):
        pass


class IngestTaxiTest(unittest.TestCase):
    def setUp(self):
        mock = mock_aws()
        mock.start()
        self.addCleanup(mock.stop)
        ingest_taxi.s3.create_bucket(Bucket="test-bucket")

        FakeTLC.truncate = False
        server = HTTPServer(("127.0.0.1", 0), FakeTLC)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        ingest_taxi.URL = f"http://127.0.0.1:{server.server_port}/{{y}}-{{m:02d}}"

    def test_loads_then_skips(self):
        self.assertEqual(ingest_taxi.handler(EVENT, None), {"status": "loaded", "key": KEY})
        saved = ingest_taxi.s3.get_object(Bucket="test-bucket", Key=KEY)["Body"].read()
        self.assertEqual(saved, FILE)
        self.assertEqual(ingest_taxi.handler(EVENT, None), {"status": "skipped", "key": KEY})

    def test_dropped_download_is_not_saved(self):
        FakeTLC.truncate = True
        with self.assertRaises(Exception):
            ingest_taxi.handler(EVENT, None)
        self.assertFalse(ingest_taxi.exists(KEY))


if __name__ == "__main__":
    unittest.main()
