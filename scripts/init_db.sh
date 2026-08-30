#!/usr/bin/env bash
# =============================================================================
# AI Video Platform — init_db.sh
# Creates the PostgreSQL role and database required by the app.
# Requires a PostgreSQL superuser (e.g. 'postgres') reachable from this host.
#
# Usage:
#   bash scripts/init_db.sh
#   DB_SUPERUSER=postgres DB_SUPERPASSWORD=secret bash scripts/init_db.sh
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

# --- Load .env -----------------------------------------------------------
if [ -f "${PROJECT_DIR}/.env" ]; then
  set -a
  . "${PROJECT_DIR}/.env"
  set +a
fi

DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-aivideo}"
DB_USER="${DB_USER:-aivideo}"
DB_PASSWORD="${DB_PASSWORD:-aivideo_password}"

# Superuser used only to create the role/database (not used by the app).
DB_SUPERUSER="${DB_SUPERUSER:-postgres}"
DB_SUPERPASSWORD="${DB_SUPERPASSWORD:-}"

export PGPASSWORD="${DB_SUPERPASSWORD}"

PSQL=(psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_SUPERUSER}" -d postgres -v ON_ERROR_STOP=1)

echo "[1/2] Creating role '${DB_USER}' (if missing)"
"${PSQL[@]}" <<-SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${DB_USER}') THEN
    CREATE ROLE "${DB_USER}" LOGIN PASSWORD '${DB_PASSWORD}';
  ELSE
    ALTER ROLE "${DB_USER}" WITH LOGIN PASSWORD '${DB_PASSWORD}';
  END IF;
END
\$\$;
SQL

echo "[2/2] Creating database '${DB_NAME}' (if missing)"
"${PSQL[@]}" <<-SQL
SELECT 'CREATE DATABASE "${DB_NAME}" OWNER "${DB_USER}"'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${DB_NAME}')\gexec
SQL

echo "Granting ownership/privileges on '${DB_NAME}'"
"${PSQL[@]}" <<-SQL
GRANT ALL PRIVILEGES ON DATABASE "${DB_NAME}" TO "${DB_USER}";
SQL

cat <<EOF

DB ready:
  host     : ${DB_HOST}:${DB_PORT}
  database : ${DB_NAME}
  user     : ${DB_USER}
EOF
