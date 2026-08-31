#!/usr/bin/env bash
# =============================================================================
# AI Video Platform — setup.sh
# One-shot local/server setup: create venv, install deps, prepare `.env`.
# Safe to re-run.
#
# Usage:
#   bash scripts/setup.sh
#   DATABASE_URL=postgresql://... bash scripts/setup.sh   # use existing DB
# =============================================================================
set -euo pipefail

# --- Paths -------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

VENV_DIR="${VENV_DIR:-${PROJECT_DIR}/.venv}"
PYTHON="${PYTHON:-python3}"
CREATE_DB="${CREATE_DB:-0}"   # set to 1 to also run init_db.sh
USE_SQLITE="${USE_SQLITE:-0}" # set to 1 to use a local SQLite file (no PostgreSQL)

echo "[1/5] Python version"
"${PYTHON}" --version

echo "[2/5] Creating virtualenv at ${VENV_DIR}"
if [ ! -d "${VENV_DIR}" ]; then
  "${PYTHON}" -m venv "${VENV_DIR}"
fi
source "${VENV_DIR}/bin/activate"
python -m pip install --upgrade pip >/dev/null

echo "[3/5] Installing requirements"
if [ -f requirements-dev.txt ] && [ "${INSTALL_DEV:-0}" = "1" ]; then
  pip install -r requirements-dev.txt
else
  pip install -r requirements.txt
fi

echo "[4/5] Preparing .env"
if [ ! -f "${PROJECT_DIR}/.env" ]; then
  cp .env.example .env
  echo "    Created .env from .env.example — edit it before running."
else
  echo "    .env already exists; leaving it unchanged."
fi

if [ "${USE_SQLITE}" = "1" ]; then
  SQLITE_FILE="${PROJECT_DIR}/instance/aivideo.db"
  mkdir -p "${PROJECT_DIR}/instance"
  SQLITE_URI="sqlite:///${SQLITE_FILE}"
  if grep -q '^DATABASE_URL=' "${PROJECT_DIR}/.env"; then
    sed -i.bak "s|^DATABASE_URL=.*|DATABASE_URL=${SQLITE_URI}|" "${PROJECT_DIR}/.env"
    rm -f "${PROJECT_DIR}/.env.bak"
  else
    printf '\nDATABASE_URL=%s\n' "${SQLITE_URI}" >> "${PROJECT_DIR}/.env"
  fi
  echo "    DATABASE_URL set to SQLite: ${SQLITE_URI}"
fi

echo "[5/5] Verifying app boots + DB connection"
python -c "from app import create_app; app = create_app()"

if [ "${USE_SQLITE}" = "1" ]; then
  cat <<EOF

Setup complete (SQLite mode — no PostgreSQL needed).

Next steps:
  1. Start dev server:  bash scripts/run_dev.sh
  2. Open http://localhost:8000  (health: /api/health)
  (Database file instance/aivideo.db is created on first boot.)
EOF
else
  cat <<EOF

Setup complete.

Next steps:
  1. Edit .env (database credentials, secret key)
     Optionally run:  CREATE_DB=1 bash scripts/init_db.sh
  2. Start dev server:  bash scripts/run_dev.sh
  3. Production:        bash scripts/deploy.sh
EOF
fi
