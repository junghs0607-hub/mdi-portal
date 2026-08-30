#!/usr/bin/env bash
# =============================================================================
# AI Video Platform — run_dev.sh
# Starts the Flask development server (auto-reload). Binds to 0.0.0.0.
#
# Usage:
#   bash scripts/run_dev.sh
#   PORT=8000 bash scripts/run_dev.sh
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

VENV_DIR="${VENV_DIR:-${PROJECT_DIR}/.venv}"
if [ -d "${VENV_DIR}" ]; then
  source "${VENV_DIR}/bin/activate"
fi

export FLASK_ENV="${FLASK_ENV:-development}"
export FLASK_DEBUG="${FLASK_DEBUG:-1}"
export APP_HOST="${APP_HOST:-0.0.0.0}"
export APP_PORT="${APP_PORT:-8000}"

echo "Starting dev server on http://${APP_HOST}:${APP_PORT}"
echo "Health check: http://localhost:${APP_PORT}/api/health"

exec python run.py
