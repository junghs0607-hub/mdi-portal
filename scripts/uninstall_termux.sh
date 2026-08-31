#!/usr/bin/env bash
# =============================================================================
# AI Video Platform - uninstall_termux.sh
#
# Removes local runtime artifacts (venv, logs, caches, Remotion node deps).
# Source code is NOT touched. PostgreSQL is left running (stop it manually if
# desired:  pg_ctlcluster <ver> main stop).
#
# Usage (from the project root):
#   bash scripts/uninstall_termux.sh
#
# Options (env vars):
#   REMOVE_ENV=1     Also delete .env (contains secrets - be sure)
#   KEEP_REMOTION=1  Keep remotion/node_modules and remotion/out
#   FORCE=1          Skip the confirmation prompt
# =============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

REMOVE_ENV="${REMOVE_ENV:-0}"
KEEP_REMOTION="${KEEP_REMOTION:-0}"
FORCE="${FORCE:-0}"

targets=(
  "${PROJECT_DIR}/.venv"
  "${PROJECT_DIR}/logs"
  "${PROJECT_DIR}/instance"
)
if [ "${KEEP_REMOTION}" != "1" ]; then
  targets+=("${PROJECT_DIR}/remotion/node_modules" "${PROJECT_DIR}/remotion/out")
fi
if [ "${REMOVE_ENV}" = "1" ]; then
  targets+=("${PROJECT_DIR}/.env")
fi

echo "The following items will be deleted (if present):"
for t in "${targets[@]}"; do
  [ -e "$t" ] && echo "  - $t"
done
echo ""
echo "Source code (app/, remotion/src, scripts/, etc.) is NOT deleted."
echo "PostgreSQL is left as-is."

if [ "${FORCE}" != "1" ]; then
  read -r -p "Proceed? (y/N) " ans
  if [ "${ans}" != "y" ] && [ "${ans}" != "Y" ]; then
    echo "Aborted."
    exit 0
  fi
fi

for t in "${targets[@]}"; do
  if [ -e "$t" ]; then
    rm -rf "$t"
    echo "Removed $t"
  fi
done

echo ""
echo "Uninstall complete."
if [ "${REMOVE_ENV}" != "1" ]; then
  echo "Note: .env was kept. Delete it manually if you no longer need the secrets."
fi
exit 0
