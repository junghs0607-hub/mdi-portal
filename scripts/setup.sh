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

echo "[5/5] Verifying app boots + DB connection"
python -c "from app import create_app; app = create_app()"
cat <<EOF

Setup complete.

Next steps:
  1. Edit .env (database credentials, secret key)
     Optionally run:  CREATE_DB=1 bash scripts/init_db.sh
  2. Start dev server:  bash scripts/run_dev.sh
  3. Production:        bash scripts/deploy.sh
EOF
