#!/usr/bin/env bash
set -euo pipefail

CONTAINER_NAME="donut-hole-postgres"
FORCE=false

# Parse optional flags
for arg in "$@"; do
  case "$arg" in
    -f|--force)
      FORCE=true
      ;;
    *)
      echo "Unknown option: $arg"
      echo "Usage: $0 [-f|--force]"
      exit 1
      ;;
  esac
done

# Ask for confirmation unless --force is passed
if [ "$FORCE" = false ]; then
  read -rp "⚠️  This will wipe all data tables in $CONTAINER_NAME. Continue? [y/N]: " confirm
  if [[ ! "$confirm" =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 0
  fi
fi

echo "Truncating tables..."

docker exec "$CONTAINER_NAME" sh -c '
  psql -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-donuthole}" -d "${POSTGRES_DB:-donuthole}" <<-"EOSQL"
    TRUNCATE TABLE
      classification_queue,
      classifications,
      daily_query_stats,
      decisions,
      device_queries,
      domains,
      export_history,
      llm_usages,
      query_timelines
    RESTART IDENTITY CASCADE;
EOSQL
'

echo "Restarting backend to clear in-memory cache..."
docker compose restart backend

echo "✅ Database truncated and backend cache cleared."
