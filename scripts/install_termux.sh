#!/usr/bin/env bash
# =============================================================================
# AI Video Platform - install_termux.sh
#
# One-shot setup for Termux (Android). Mirrors scripts/setup.sh, adapted for
# the Termux package manager (`pkg`) and Android limitations.
#
#   [1/6] System packages (python; + postgresql, clang for PostgreSQL mode)
#   [2/6] Virtualenv + dependencies (psycopg2 built from source - no Android
#         wheel exists for psycopg2-binary; skipped in SQLite mode)
#   [3/6] .env preparation (auto-generates SECRET_KEY / JWT_SECRET_KEY)
#   [4/6] Database check (PostgreSQL cluster, or SQLite with USE_SQLITE=1)
#   [5/6] Remotion renderer (OPTIONAL - final MP4 render usually NOT possible
#         on Android; see INSTALL_TERMUX.md)
#   [6/6] App boot verification
#
# Usage (from the project root, i.e. the folder containing `app/`):
#   bash scripts/install_termux.sh
#   USE_SQLITE=1 bash scripts/install_termux.sh   # no PostgreSQL needed
#
# Options (env vars):
#   USE_SQLITE=1             Use a local SQLite file instead of PostgreSQL
#                            (lighter install: no postgresql/clang/psycopg2;
#                            DATABASE_URL is set to instance/aivideo.db)
#   PORT=9000                Write APP_PORT=9000 into .env
#   INSTALL_REMOTION=1       Also try Node + Remotion setup (may not render)
#   SKIP_DB=1                Skip starting/checking PostgreSQL
#   DEV_DEPS=1               Install requirements-dev.txt instead
#
# Safe to re-run: existing .venv / .env are kept.
# =============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

VENV_DIR="${VENV_DIR:-${PROJECT_DIR}/.venv}"
USE_SQLITE="${USE_SQLITE:-0}"
PORT="${PORT:-0}"
INSTALL_REMOTION="${INSTALL_REMOTION:-0}"
SKIP_DB="${SKIP_DB:-0}"
DEV_DEPS="${DEV_DEPS:-0}"

step() { echo ""; echo "=== $* ==="; }
err()  { echo "ERROR: $*" >&2; }
warn() { echo "WARNING: $*" >&2; }

# A random 48-char key (hex), generated without openssl dependency.
rand_key() {
  local n=0 out=""
  while [ "$n" -lt 48 ]; do
    out+=$(od -An -N1 -tx1 /dev/urandom | tr -d ' \n')
    n=$((n + 2))
  done
  echo "${out:0:48}"
}

# --- [1/6] System packages ---------------------------------------------------
step "[1/6] System packages (pkg)"
if ! command -v pkg >/dev/null 2>&1; then
  err "Termux 'pkg' not found. Run this from inside Termux on Android."
  exit 1
fi
if [ "${USE_SQLITE}" = "1" ]; then
  PKG_LIST="python"
  echo "SQLite mode: installing only python (no PostgreSQL needed) ..."
else
  PKG_LIST="python postgresql clang"
  echo "Installing python, postgresql, clang (this can take a while) ..."
fi
if ! pkg install -y ${PKG_LIST}; then
  err "pkg install failed. Check your network and retry."
  exit 1
fi

# --- [2/6] venv + deps -------------------------------------------------------
step "[2/6] Virtualenv + dependencies"
if [ ! -d "${VENV_DIR}" ]; then
  python -m venv "${VENV_DIR}" || { err "venv creation failed"; exit 1; }
  echo "Created ${VENV_DIR}"
else
  echo "${VENV_DIR} already exists - keeping it."
fi
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"
python -m pip install --disable-pip-version-check --upgrade pip

REQ_FILE="requirements.txt"
if [ "${DEV_DEPS}" = "1" ] && [ -f requirements-dev.txt ]; then
  REQ_FILE="requirements-dev.txt"
fi

if [ "${USE_SQLITE}" = "1" ]; then
  # SQLite mode: no PostgreSQL driver is required at all.
  TMP_REQ="$(mktemp)"
  grep -v -e '^psycopg2-binary' -e '^psycopg2' "${REQ_FILE}" > "${TMP_REQ}"
  echo "Installing ${REQ_FILE} (psycopg2 excluded - SQLite mode) ..."
  if ! pip install --disable-pip-version-check -r "${TMP_REQ}"; then
    err "pip install failed."; rm -f "${TMP_REQ}"; exit 1
  fi
  rm -f "${TMP_REQ}"
else
  # Termux (Android) has NO prebuilt wheel for psycopg2-binary, so install the
  # rest first, then build psycopg2 from source against Termux libpq + clang.
  TMP_REQ="$(mktemp)"
  grep -v '^psycopg2-binary' "${REQ_FILE}" > "${TMP_REQ}"
  echo "Installing ${REQ_FILE} (psycopg2-binary excluded) ..."
  if ! pip install --disable-pip-version-check -r "${TMP_REQ}"; then
    err "pip install failed."; rm -f "${TMP_REQ}"; exit 1
  fi
  rm -f "${TMP_REQ}"
  echo "Building psycopg2 from source (needs postgresql + clang) ..."
  if ! pip install --disable-pip-version-check "psycopg2==2.9.9"; then
    err "psycopg2 build failed. Ensure 'pkg install postgresql clang' succeeded."
    exit 1
  fi
fi
deactivate

# --- [3/6] .env --------------------------------------------------------------
step "[3/6] .env"
ENV_FILE="${PROJECT_DIR}/.env"
if [ -f "${ENV_FILE}" ]; then
  echo ".env already exists - keeping it."
  if [ "${PORT}" != "0" ]; then
    # Update APP_PORT in place (first occurrence).
    sed -i.bak "s/^APP_PORT=.*/APP_PORT=${PORT}/" "${ENV_FILE}" && rm -f "${ENV_FILE}.bak"
    echo "APP_PORT set to ${PORT}"
  fi
else
  if [ ! -f .env.example ]; then
    err ".env.example not found - is the project root correct?"
    exit 1
  fi
  cp .env.example .env
  SK="$(rand_key)"; JK="$(rand_key)"
  sed -i.bak \
    -e "s#^SECRET_KEY=.*#SECRET_KEY=${SK}#" \
    -e "s#^JWT_SECRET_KEY=.*#JWT_SECRET_KEY=${JK}#" \
    .env
  rm -f .env.bak
  if [ "${PORT}" != "0" ]; then
    sed -i.bak "s/^APP_PORT=.*/APP_PORT=${PORT}/" .env && rm -f .env.bak
  fi
  echo "Created .env from .env.example"
  echo "  - SECRET_KEY / JWT_SECRET_KEY auto-generated (48 hex chars)"
  echo "  - Initial admin account: see ADMIN_EMAIL / ADMIN_PASSWORD in .env"
fi

if [ "${USE_SQLITE}" = "1" ]; then
  SQLITE_FILE="${PROJECT_DIR}/instance/aivideo.db"
  mkdir -p "$(dirname "${SQLITE_FILE}")"
  SQLITE_URI="sqlite:///${SQLITE_FILE}"
  if grep -q '^DATABASE_URL=' "${ENV_FILE}"; then
    sed -i.bak "s|^DATABASE_URL=.*|DATABASE_URL=${SQLITE_URI}|" "${ENV_FILE}" && rm -f "${ENV_FILE}.bak"
  else
    printf '\nDATABASE_URL=%s\n' "${SQLITE_URI}" >> "${ENV_FILE}"
  fi
  echo "DATABASE_URL set to SQLite: ${SQLITE_URI}"
fi

# --- [4/6] Database ---------------------------------------------------------
step "[4/6] Database"
if [ "${USE_SQLITE}" = "1" ]; then
  echo "SQLite mode - no DB server needed (file: instance/aivideo.db)."
elif [ "${SKIP_DB}" = "1" ]; then
  echo "Skipped (SKIP_DB=1)."
else
  # Find the installed major version (e.g. 15 or 16).
  PG_BIN_DIR="$(ls -d "${PREFIX:-/data/data/com.termux/files/usr}/lib/postgresql/"*/bin 2>/dev/null | sort -V | tail -n1)"
  if [ -n "${PG_BIN_DIR}" ]; then
    PG_VER="$(basename "$(dirname "${PG_BIN_DIR}")")"
    echo "Detected PostgreSQL ${PG_VER}."
    if command -v pg_ctlcluster >/dev/null 2>&1; then
      echo "Starting cluster '${PG_VER} main' (idempotent) ..."
      pg_ctlcluster "${PG_VER}" main start || warn "pg_ctlcluster start returned non-zero (may already be running)."
    else
      warn "pg_ctlcluster not found; please start PostgreSQL manually if it is not running."
    fi
  else
    warn "Could not locate a Termux PostgreSQL install. Did 'pkg install postgresql' succeed?"
  fi

  # Reachability check from Python (matches what the app will do).
  DB_URL="$(grep -E '^DATABASE_URL=' .env | head -n1 | cut -d= -f2-)"
  DB_HOST="localhost"; DB_PORT_N="5432"
  if [ -n "${DB_URL}" ]; then
    h="$(echo "${DB_URL}" | sed -E 's#.*@([^:/]+)(:[0-9]+)?(/.*)?$#\1#')"
    p="$(echo "${DB_URL}" | sed -E 's#.*@[^:/]+:([0-9]+)(/.*)?$#\1#')"
    [ -n "${h}" ] && [ "${h}" != "${DB_URL}" ] && DB_HOST="${h}"
    [ -n "${p}" ] && [ "${p}" != "${DB_URL}" ] && DB_PORT_N="${p}"
  fi
  if "${VENV_DIR}/bin/python" -c "import socket,sys
try:
    socket.create_connection(('${DB_HOST}', ${DB_PORT_N}), timeout=3)
except Exception:
    sys.exit(1)"; then
    echo "PostgreSQL reachable at ${DB_HOST}:${DB_PORT_N}"
  else
    warn "Cannot reach PostgreSQL at ${DB_HOST}:${DB_PORT_N}."
    echo "  Start it:  pkg install postgresql && pg_ctlcluster \$(ls -d \${PREFIX}/lib/postgresql/*/bin | sort -V | tail -n1 | xargs dirname | xargs basename) main start"
    echo "  Then run:  bash scripts/init_db_termux.sh"
  fi
fi

# --- [5/6] Remotion (optional) ----------------------------------------------
step "[5/6] Remotion renderer (final MP4)"
if [ "${INSTALL_REMOTION}" = "1" ]; then
  if ! command -v node >/dev/null 2>&1; then
    echo "Installing Node.js via pkg ..."
    pkg install -y nodejs || warn "nodejs install failed."
  fi
  if command -v node >/dev/null 2>&1; then
    echo "Node.js $(node --version) found."
    ( cd remotion && { [ -f package-lock.json ] && npm ci || npm install; } ) \
      || warn "npm install failed."
    warn "NOTE: 'npx remotion browser ensure' downloads a Linux Chrome build that"
    warn "      normally does NOT run on Android. Final MP4 rendering may be unavailable."
    warn "      Story/Script/TTS/per-scene AI video still work; only Remotion compositing is affected."
  else
    warn "Node.js unavailable - skipping Remotion."
  fi
else
  echo "Skipped. Final MP4 rendering via Remotion is usually not possible on Android."
  echo "See INSTALL_TERMUX.md for the 'remotion off' mode and alternatives."
fi

# --- [6/6] Boot verification --------------------------------------------------
step "[6/6] App boot check"
if BOOT_OUT="$("${VENV_DIR}/bin/python" -c "from app import create_app; app = create_app(); print('app OK')")"; then
  echo "${BOOT_OUT}"
else
  echo "${BOOT_OUT}"
  err "App failed to boot - check the message above and .env."
  exit 1
fi

echo ""
echo "============================================================"
echo "Setup complete! Next steps:"
echo "============================================================"
if [ "${USE_SQLITE}" = "1" ]; then
  echo "  1) Start the development server (no DB setup needed):"
  echo "       bash scripts/start_dev_termux.sh"
  echo "  2) Open http://localhost:8000  (health: /api/health)"
  echo "  (SQLite mode: database file instance/aivideo.db is created on first boot)"
else
  echo "  1) One-time DB role/database creation:"
  echo "       bash scripts/init_db_termux.sh"
  echo "  2) Start the development server:"
  echo "       bash scripts/start_dev_termux.sh"
  echo "  3) Open http://localhost:8000  (health: /api/health)"
fi
echo "  Initial admin account: see ADMIN_EMAIL / ADMIN_PASSWORD in .env"
echo "Uninstall (optional): bash scripts/uninstall_termux.sh"

exit 0
