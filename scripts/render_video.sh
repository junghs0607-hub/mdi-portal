#!/usr/bin/env bash
# =============================================================================
# AI Video Platform — render_video.sh
# Renders a project's composition to a final MP4 via Remotion (STEP 9).
#
# Prerequisite: scripts/setup_remotion.sh has been run (Node + browser).
#
# Usage:
#   bash scripts/render_video.sh <project_id>
# =============================================================================
set -euo pipefail

PROJECT_ID="${1:?Usage: bash scripts/render_video.sh <project_id>}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

echo "[render] Project #${PROJECT_ID}"
VIDEO_RENDER_PROJECT_ID="${PROJECT_ID}" DATABASE_URL="${DATABASE_URL:-}" .venv/bin/python - <<'PY'
import os
from app import create_app
from app.extensions import db
from app.models import VideoProject
from app.services.render import render_project

app = create_app()
with app.app_context():
    pid = int(os.environ["VIDEO_RENDER_PROJECT_ID"])
    project = db.session.get(VideoProject, pid)
    if project is None:
        raise SystemExit(f"프로젝트를 찾을 수 없습니다: {pid}")
    print(f"[render] Project #{pid} scenes={len(project.scenes)}")
    render = render_project(project)
    print(f"[render] status = {render.status}")
    if render.error:
        print(f"[render] error = {render.error}")
    if render.output_bytes:
        print(f"[render] final MP4 bytes = {len(render.output_bytes)} "
              f"({render.output_width}x{render.output_height}, {render.duration_seconds}s)")
        print(f"[render] serve at GET /api/projects/{pid}/final")
PY
