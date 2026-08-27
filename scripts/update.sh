#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
DB_PATH="$PROJECT_DIR/server/db/portal.db"

echo "=================================================="
echo "  MDI Portal - Update"
echo "=================================================="

cd "$PROJECT_DIR"

echo "[1/3] Backing up database..."
if [ -f "$DB_PATH" ]; then
    BACKUP="$PROJECT_DIR/server/backup/portal_$(date +%Y%m%d_%H%M%S).db"
    cp "$DB_PATH" "$BACKUP"
    echo "  Backup: $BACKUP"
fi

echo "[2/3] Building..."
mvn clean package -DskipTests -q

echo "[3/3] Done."
echo ""
echo "  Restart the application to apply changes."
echo ""
