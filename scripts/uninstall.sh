#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=================================================="
echo "  MDI Portal - Uninstall"
echo "=================================================="
echo ""
echo "[WARNING] This will remove the portal installation."
echo ""

read -p "Delete database? (server/db/) [y/N]: " DEL_DB
read -p "Delete logs? (server/logs/) [y/N]: " DEL_LOGS
read -p "Delete built JAR? (target/) [y/N]: " DEL_JAR
read -p "Confirm uninstall? [y/N]: " CONFIRM

if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 0
fi

cd "$PROJECT_DIR"

if [[ "$DEL_DB" =~ ^[Yy]$ ]]; then
    rm -rf server/db
    echo "  Removed: server/db/"
fi

if [[ "$DEL_LOGS" =~ ^[Yy]$ ]]; then
    rm -rf server/logs
    echo "  Removed: server/logs/"
fi

if [[ "$DEL_JAR" =~ ^[Yy]$ ]]; then
    rm -rf target
    echo "  Removed: target/"
fi

rm -f run.sh
echo "  Removed: run.sh"

echo ""
echo "  Uninstall complete."
echo ""
