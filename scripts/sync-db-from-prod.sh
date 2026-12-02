#!/usr/bin/env bash
set -euo pipefail

# Refresh local dev Postgres from prod using pg_dump / pg_restore
# (replaces continuous logical replication so dev can write freely without conflicts).

PROD_HOST="${PROD_HOST:-192.168.50.7}"
PROD_PORT="${PROD_PORT:-5432}"
PROD_DB="${PROD_DB:-donuthole}"
PROD_USER="${PROD_USER:-donuthole}"
PROD_PASSWORD="${PROD_PASSWORD:-change_me}"

DEV_CONTAINER="${DEV_CONTAINER:-donut-hole-postgres}"
DEV_DB="${DEV_DB:-donuthole}"
DEV_USER="${DEV_USER:-donuthole}"
SUB_NAME="${SUB_NAME:-donuthole_dev_sub}"

echo "==> Dropping logical replication subscription '$SUB_NAME' if it exists..."
docker exec "$DEV_CONTAINER" psql -U "$DEV_USER" -d "$DEV_DB" -c "
DO \$\$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_subscription WHERE subname = '$SUB_NAME') THEN
    EXECUTE 'ALTER SUBSCRIPTION $SUB_NAME DISABLE';
    EXECUTE 'DROP SUBSCRIPTION $SUB_NAME';
  END IF;
END
\$\$;"

echo "==> Dumping prod database ($PROD_HOST:$PROD_PORT/$PROD_DB) and restoring into dev..."
docker exec -e PGPASSWORD="$PROD_PASSWORD" "$DEV_CONTAINER" bash -c "
  pg_dump -h '$PROD_HOST' -p '$PROD_PORT' -U '$PROD_USER' -d '$PROD_DB' \
    --clean --if-exists --no-owner --no-acl -Fc \
  | pg_restore -U '$DEV_USER' -d '$DEV_DB' --clean --if-exists --no-owner --no-acl
"

echo "==> Done! Local dev database refreshed from prod."
