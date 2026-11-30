#!/usr/bin/env bash
set -euo pipefail

if [ -f .env ]; then
  while IFS="=" read -r key val; do
    [[ -z "$key" || "$key" =~ ^# ]] && continue
    val="${val#'}"; val="${val%'}"
    val="${val#\"}"; val="${val%\"}"
    export "$key=$val"
  done < .env
fi

: "${PROD_HOST:?Set PROD_HOST in .env (or pass PROD_HOST=<host> ./scripts/reset-dev-replication.sh)}"
PROD_PORT="${PROD_PORT:-5432}"
PROD_DB="${PROD_DB:-donuthole}"
PROD_USER="${PROD_USER:-donuthole}"
PROD_PASS="${PROD_PASS:-${POSTGRES_PASSWORD:-change_me}}"

echo "==> Dropping existing subscription and truncating local dev tables..."
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U donuthole -d donuthole \
  -c "DROP SUBSCRIPTION IF EXISTS donuthole_dev_sub;" \
  -c "TRUNCATE TABLE domains, classifications, decisions, device_queries, daily_query_stats, auto_decision_rules, scheduled_exports RESTART IDENTITY CASCADE;"

echo "==> Recreating subscription from ${PROD_HOST}:${PROD_PORT} with full initial copy..."
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U donuthole -d donuthole \
  -c "CREATE SUBSCRIPTION donuthole_dev_sub CONNECTION 'host=${PROD_HOST} port=${PROD_PORT} dbname=${PROD_DB} user=${PROD_USER} password=${PROD_PASS}' PUBLICATION donuthole_prod_pub WITH (copy_data = true);"

sleep 3
echo "==> Replication status & row counts:"
docker compose exec -T postgres psql -U donuthole -d donuthole \
  -c "SELECT subname, pid, received_lsn, last_msg_receipt_time FROM pg_stat_subscription;" \
  -c "SELECT (SELECT COUNT(*) FROM domains) AS domains, (SELECT COUNT(*) FROM classifications) AS classifications, (SELECT COUNT(*) FROM decisions) AS decisions;"
