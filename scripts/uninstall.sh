#!/usr/bin/env bash
# =============================================================================
# AI Video Platform — uninstall.sh
# Removes the systemd service (if installed). Does NOT delete the database.
# Use --purge to also remove the venv and logs.
#
# Usage:
#   bash scripts/uninstall.sh
#   bash scripts/uninstall.sh --purge
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

SERVICE_NAME="${SERVICE_NAME:-aivideo}"
VENV_DIR="${VENV_DIR:-${PROJECT_DIR}/.venv}"
UNIT_FILE="/etc/systemd/system/${SERVICE_NAME}.service"

echo "[uninstall] Stopping & disabling systemd service (if present)"
if [ -f "${UNIT_FILE}" ]; then
  systemctl stop "${SERVICE_NAME}" || true
  systemctl disable "${SERVICE_NAME}" || true
  rm -f "${UNIT_FILE}"
  systemctl daemon-reload || true
  echo "    Removed ${UNIT_FILE}"
else
  echo "    No systemd unit found; skipping."
fi

if [ "${1:-}" = "--purge" ]; then
  echo "[uninstall] Purging venv and logs"
  rm -rf "${VENV_DIR}" "${PROJECT_DIR}/logs" "${PROJECT_DIR}/instance"
  echo "    Removed ${VENV_DIR}, logs, instance"
fi

echo "[uninstall] Done. The database was NOT touched."
