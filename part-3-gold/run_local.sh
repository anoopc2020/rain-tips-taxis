#!/usr/bin/env bash
# Build the gold tables on this laptop, in Trino (the engine behind Athena). Nothing touches AWS.
# Usage (Git Bash, with Docker running):  ./run_local.sh
# Afterwards, query the tables with:  docker exec -it rtt-trino trino --catalog hive
# When you're finished:               docker rm -f rtt-trino
set -euo pipefail
export MSYS_NO_PATHCONV=1   # stop Git Bash rewriting the container's paths
cd "$(dirname "$0")"
data="$HOME/rain-tips-taxis-data"

docker rm -f rtt-trino >/dev/null 2>&1 || true
rm -rf "$data/gold" "$data/metastore"   # start fresh: the tables can't be created twice
docker run -d --name rtt-trino -v "$(cygpath -m "$data"):/data" \
  -v "$(cygpath -m "$PWD")/trino-hive.properties:/etc/trino/catalog/hive.properties:ro" \
  trinodb/trino >/dev/null

echo "Waiting for Trino to start"
until docker exec rtt-trino trino --execute "SELECT 1" >/dev/null 2>&1; do sleep 3; done

docker exec -i rtt-trino trino --catalog hive < setup_local.sql
sed 's|s3://rain-tips-taxis-yourname/|local:///|' gold.sql | docker exec -i rtt-trino trino --catalog hive
echo "done"
