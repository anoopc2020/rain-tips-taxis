#!/usr/bin/env bash
# Run both silver jobs on this laptop, in AWS's Glue container. Nothing touches AWS.
# Usage (Git Bash, with Docker running):  ./run_local.sh 1 2 3    (months of 2025)
set -euo pipefail
export MSYS_NO_PATHCONV=1   # stop Git Bash rewriting the container's paths
data="$(cygpath -m "$HOME/rain-tips-taxis-data")"
code="$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")"

for month in "$@"; do
  for job in silver_weather silver_taxi; do
    echo "$job 2025-$month"
    docker run --rm -v "$data:/data" -v "$code:/home/hadoop/workspace:ro" \
      -e AWS_REGION=us-east-1 public.ecr.aws/glue/aws-glue-libs:5 \
      spark-submit --driver-memory 8g "/home/hadoop/workspace/$job.py" \
      --BASE file:///data --YEAR 2025 --MONTH "$month" > "$data/last_run.log" 2>&1 \
      || { echo "FAILED, see $data/last_run.log"; exit 1; }
  done
done
echo "done"
