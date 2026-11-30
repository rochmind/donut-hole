#!/usr/bin/env bash
set -euo pipefail

# Idempotent setup for PostgreSQL logical replication publisher on Production (M73)
echo "==> Checking current wal_level on local postgres container..."
CURRENT_WAL="$(docker compose exec -T postgres psql -tA -U donuthole -d donuthole -c "SHOW wal_level;")"

docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U donuthole -d donuthole \
  -c "ALTER SYSTEM SET wal_level = 'logical';" \
  -c "ALTER SYSTEM SET max_slot_wal_keep_size = '512MB';"

if [ "$CURRENT_WAL" != "logical" ]; then
  echo "==> Restarting postgres to activate wal_level=logical..."
  docker compose restart postgres
  sleep 4
fi

echo "==> Creating publication donuthole_prod_pub (if not already present)..."
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U donuthole -d donuthole -c "
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'donuthole_prod_pub') THEN
    CREATE PUBLICATION donuthole_prod_pub FOR TABLE
      domains, classifications, decisions, device_queries,
      daily_query_stats, auto_decision_rules, scheduled_exports,
      query_timelines, classification_queue, export_history;
  END IF;
END \$\$;
"

echo "==> Publisher status:"
docker compose exec -T postgres psql -U donuthole -d donuthole \
  -c "SHOW wal_level;" \
  -c "SHOW max_slot_wal_keep_size;" \
  -c "SELECT pubname, puballtables FROM pg_publication WHERE pubname = 'donuthole_prod_pub';"
