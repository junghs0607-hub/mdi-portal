#!/usr/bin/env bash
# =============================================================================
# AI Video Platform — deploy.sh
# Production deployment using gunicorn. Installs a systemd unit so the service
# starts on boot and restarts on failure.
#
# Usage (on the target server):
#   bash scripts/deploy.sh
#
# Environment overrides:
#   APP_PORT=8000 GUNICORN_WORKERS=4 SERVICE_USER=www-data bash scripts/deploy.sh
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

VENV_DIR="${VENV_DIR:-${PROJECT_DIR}/.venv}"
APP_PORT="${APP_PORT:-8000}"
APP_HOST="${APP_HOST:-0.0.0.0}"
SERVICE_NAME="${SERVICE_NAME:-aivideo}"
SERVICE_USER="${SERVICE_USER:-$(whoami)}"
SERVICE_ENV_FILE="${PROJECT_DIR}/.env"

# --- Ensure venv + deps -------------------------------------------------
if [ ! -d "${VENV_DIR}" ]; then
  python3 -m venv "${VENV_DIR}"
fi
source "${VENV_DIR}/bin/activate"
pip install -r requirements.txt >/dev/null

# --- Check DB reachable --------------------------------------------------
echo "[deploy] Verifying DB connection..."
python - <<'PY'
from app import create_app
app = create_app()
from app.extensions import db
from sqlalchemy import text
with app.app_context():
    db.session.execute(text("SELECT 1"))
print("[deploy] DB connection OK")
PY

# --- Install systemd unit ------------------------------------------------
UNIT_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
cat > "${UNIT_FILE}" <<EOF
[Unit]
Description=AI Video Platform (gunicorn)
After=network.target postgresql.service

[Service]
User=${SERVICE_USER}
Group=${SERVICE_USER}
WorkingDirectory=${PROJECT_DIR}
EnvironmentFile=${SERVICE_ENV_FILE}
Environment=PYTHONUNBUFFERED=1
ExecStart=${VENV_DIR}/bin/gunicorn -c ${PROJECT_DIR}/gunicorn.conf.py wsgi:app
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

echo "[deploy] systemd unit written: ${UNIT_FILE}"
echo "[deploy] Reload + enable + start service"
systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl restart "${SERVICE_NAME}"

cat <<EOF

Deployed.

Check status:   systemctl status ${SERVICE_NAME}
View logs:      journalctl -u ${SERVICE_NAME} -f
Health check:   curl -s http://localhost:${APP_PORT}/api/health
EOF
