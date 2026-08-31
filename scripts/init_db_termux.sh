#!/usr/bin/env bash
# =============================================================================
# AI Video Platform - init_db_termux.sh
#
# One-time: start the Termux PostgreSQL cluster and create the app role +
# database. Mirrors scripts/init_db.sh, adapted for Termux.
#
# Termux notes:
#   * The package's initdb makes the CURRENT user a superuser, so bootstrap
#     connects over the local Unix socket as that user (no password needed).
#   * Use SUPERUSER=... to override the bootstrap superuser.
#
# Usage (from the project root, after install_termux.sh):
#   bash scripts/init_db_termux.sh
#   SUPERUSER=postgres bash scripts/init_db_termux.sh
#
# DB name/user/password are read from .env (DATABASE_URL or DB_* vars).
# =============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

err()  { echo "ERROR: $*" >&2; }
warn() { echo "WARNING: $*" >&2; }

# Escape a value for use inside a SQL single-quoted literal.
sqlq() { printf "%s" "$1" | sed "s/'/''/g"; }

# --- Load .env ---------------------------------------------------------------
ENV_FILE="${PROJECT_DIR}/.env"
[ -f "${ENV_FILE}" ] || { err ".env not found - run scripts/install_termux.sh first."; exit 1; }
# shellcheck disable=SC1090
set -a; . "${ENV_FILE}"; set +a

DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-aivideo}"
DB_USER="${DB_USER:-aivideo}"
DB_PASSWORD="${DB_PASSWORD:-aivideo_password}"

if [ -n "${DATABASE_URL:-}" ]; then
  # postgresql://USER:PASS@HOST:PORT/DB
  rest="${DATABASE_URL#postgresql://}"
  cred="${rest%%@*}"
  hostportdb="${rest##*@}"
  hostport="${hostportdb%%/*}"
  DB_USER="${cred%%:*}"
  DB_PASSWORD="${cred#*:}"
  DB_HOST="${hostport%%:*}"
  if [[ "${hostport}" == *:* ]]; then DB_PORT="${hostport##*:}"; fi
  DB_NAME="${hostportdb#*/}"
fi

SUPERUSER="${SUPERUSER:-$(whoami)}"

# --- Locate psql + start cluster --------------------------------------------
if ! command -v psql >/dev/null 2>&1; then
  err "psql not found. Run: pkg install postgresql"
  exit 1
fi

PG_BIN_DIR="$(ls -d "${PREFIX:-/data/data/com.termux/files/usr}/lib/postgresql/"*/bin 2>/dev/null | sort -V | tail -n1)"
if [ -n "${PG_BIN_DIR}" ]; then
  PG_VER="$(basename "$(dirname "${PG_BIN_DIR}")")"
  echo "PostgreSQL ${PG_VER} detected. Ensuring cluster is running ..."
  if command -v pg_ctlcluster >/dev/null 2>&1; then
    pg_ctlcluster "${PG_VER}" main start 2>/dev/null || warn "cluster may already be running."
  fi
fi

if ! pg_isready -q 2>/dev/null; then
  warn "PostgreSQL does not appear to be accepting connections yet."
  echo "  If you just installed it, try:  pg_ctlcluster ${PG_VER:-<ver>} main start"
fi

# --- Bootstrap role + database (idempotent DO blocks) ------------------------
PSQL="psql -U ${SUPERUSER} -d postgres -v ON_ERROR_STOP=1"
U="$(sqlq "${DB_USER}")"
P="$(sqlq "${DB_PASSWORD}")"
N="$(sqlq "${DB_NAME}")"

echo "Creating role '${DB_USER}' and database '${DB_NAME}' (superuser: ${SUPERUSER}) ..."

${PSQL} <<-SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${U}') THEN
    CREATE ROLE "${DB_USER}" LOGIN PASSWORD '${P}';
  ELSE
    ALTER ROLE "${DB_USER}" WITH LOGIN PASSWORD '${P}';
  END IF;
END
\$\$;
SQL
[ $? -eq 0 ] || { err "role step failed"; exit 1; }

${PSQL} <<-SQL
SELECT 'CREATE DATABASE "${DB_NAME}" OWNER "${DB_USER}"'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${N}')
\gexec
SQL
[ $? -eq 0 ] || { err "database step failed"; exit 1; }

${PSQL} -c "GRANT ALL PRIVILEGES ON DATABASE \"${DB_NAME}\" TO \"${DB_USER}\";"
[ $? -eq 0 ] || { err "grant step failed"; exit 1; }

echo ""
echo "PostgreSQL is ready:"
echo "  host     : ${DB_HOST}:${DB_PORT}"
echo "  database : ${DB_NAME}"
echo "  user     : ${DB_USER}"
exit 0
