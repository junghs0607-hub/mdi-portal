#!/usr/bin/env bash
# =============================================================================
# AI Video Platform — setup_remotion.sh
# Prepares the Remotion renderer (Node + headless browser) for STEP 9.
#
# The Flask backend can build the timeline manifest without Node, but rendering
# the final MP4 requires this setup. Run it once on a server that will render.
#
# Usage:
#   bash scripts/setup_remotion.sh
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REMOTION_DIR="${PROJECT_DIR}/remotion"

echo "[1/4] Node version"
node --version || { echo "Node.js가 필요합니다 (>=18)."; exit 1; }

echo "[2/4] Installing Remotion dependencies in ${REMOTION_DIR}"
cd "${REMOTION_DIR}"
if [ -f package-lock.json ]; then
  npm ci
else
  npm install
fi

echo "[3/4] Ensuring headless browser for Remotion"
npx remotion browser ensure || true

echo "[4/4] Type-checking the composition"
npm run typecheck || true

echo "Remotion setup complete. Render with:"
echo "  bash scripts/render_video.sh <project_id>"
echo "  # or from the API:  POST /api/projects/<id>/render"
