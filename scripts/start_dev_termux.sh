#!/usr/bin/env bash
# =============================================================================
# AI Video Platform - start_dev_termux.sh
#
# Starts the Flask development server on Termux (auto-reload, binds 0.0.0.0).
# Also makes a best-effort attempt to ensure PostgreSQL is running first.
#
# Usage (from the project root):
#   bash scripts/start_dev_termux.sh
#   PORT=9000 bash scripts/start_dev_termux.sh
# =============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

VENV_DIR="${VENV_DIR:-${PROJECT_DIR}/.venv}"
PORT="${PORT:-8000}"

warn() { echo "WARNING: $*" >&2; }

if [ ! -x "${VENV_DIR}/bin/python" ]; then
  echo "ERROR: ${VENV_DIR} not found - run scripts/install_termux.sh first." >&2
  exit 1
fi

# Best-effort: ensure PostgreSQL is up (non-fatal if it fails).
PG_BIN_DIR="$(ls -d "${PREFIX:-/data/data/com.termux/files/usr}/lib/postgresql/"*/bin 2>/dev/null | sort -V | tail -n1)"
if [ -n "${PG_BIN_DIR}" ] && command -v pg_ctlcluster >/dev/null 2>&1; then
  PG_VER="$(basename "$(dirname "${PG_BIN_DIR}")")"
  if ! pg_isready -q 2>/dev/null; then
    echo "Starting PostgreSQL ${PG_VER} ..."
    pg_ctlcluster "${PG_VER}" main start 2>/dev/null || warn "could not start PostgreSQL (continuing anyway)."
  fi
fi

export FLASK_ENV="${FLASK_ENV:-development}"
export FLASK_DEBUG="${FLASK_DEBUG:-1}"
export APP_HOST="${APP_HOST:-0.0.0.0}"
export APP_PORT="${PORT}"

echo "Starting dev server on http://0.0.0.0:${APP_PORT}"
echo "Health check: http://localhost:${APP_PORT}/api/health"
echo "Press Ctrl+C to stop."

exec "${VENV_DIR}/bin/python" run.py
