"""Video projects blueprint — CRUD, owner-scoped.

All routes require a valid JWT. Ownership is enforced strictly: a user may only
read/update/delete their OWN projects. Querying another user's project returns
``404`` (so we do not leak that it exists).

Inputs (STEP 3):
    genre             (장르)      string, required
    topic             (주제)      string, required
    duration_seconds  (초)        one of 30 / 60 / 90 / 120
    story_style       (스토리 스타일) string, required
    video_style       (영상 스타일)   string, required
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..auth.services import current_user
from ..extensions import db
from ..models import (
    ASPECT_RATIO_CHOICES,
    DEFAULT_ASPECT_RATIO,
    DURATION_CHOICES,
    VideoProject,
)

projects_bp = Blueprint("projects", __name__, url_prefix="/api/projects")

ALLOWED_DURATIONS = set(DURATION_CHOICES)
ALLOWED_ASPECT_RATIOS = set(ASPECT_RATIO_CHOICES)


# --- Helpers ---------------------------------------------------------------
def _json_error(message: str, code: int):
    return jsonify({"error": message}), code


def _first_error(data: dict) -> str | None:
    """Validate input; return an error message or None."""
    genre = (data.get("genre") or "").strip()
    topic = (data.get("topic") or "").strip()
    story_style = (data.get("story_style") or "").strip()
    video_style = (data.get("video_style") or "").strip()
    duration = data.get("duration_seconds")

    if not genre:
        return "장르(genre)를 입력하세요."
    if not topic:
        return "주제(topic)를 입력하세요."
    if not story_style:
        return "스토리 스타일(story_style)을 입력하세요."
    if not video_style:
        return "영상 스타일(video_style)을 입력하세요."
    try:
        duration = int(duration)
    except (TypeError, ValueError):
        return "duration_seconds는 30/60/90/120 중 하나여야 합니다."
    if duration not in ALLOWED_DURATIONS:
        return f"duration_seconds는 {sorted(ALLOWED_DURATIONS)} 중 하나여야 합니다."
    return None


def _aspect_ratio_error(data: dict) -> str | None:
    if "aspect_ratio" not in data:
        return None
    ratio = (data.get("aspect_ratio") or "").strip()
    if ratio not in ALLOWED_ASPECT_RATIOS:
        return f"aspect_ratio는 {sorted(ALLOWED_ASPECT_RATIOS)} 중 하나여야 합니다."
    return None


def _apply_values(project: VideoProject, data: dict, partial: bool = False) -> None:
    if not partial or "genre" in data:
        project.genre = (data.get("genre") or "").strip()
    if not partial or "topic" in data:
        project.topic = (data.get("topic") or "").strip()
    if not partial or "story_style" in data:
        project.story_style = (data.get("story_style") or "").strip()
    if not partial or "video_style" in data:
        project.video_style = (data.get("video_style") or "").strip()
    if not partial or "aspect_ratio" in data:
        project.aspect_ratio = (data.get("aspect_ratio") or DEFAULT_ASPECT_RATIO).strip()
    if not partial or "duration_seconds" in data:
        project.duration_seconds = int(data.get("duration_seconds"))


# --- List ------------------------------------------------------------------
@projects_bp.route("", methods=["GET"])
@jwt_required()
def list_projects():
    user, err = current_user()
    if err:
        return err

    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 20, type=int), 100)

    query = VideoProject.query.filter_by(owner_id=user.id).order_by(VideoProject.created_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    items = [p.to_dict() for p in pagination.items]

    return jsonify(
        {
            "projects": items,
            "count": len(items),
            "total": pagination.total,
            "page": pagination.page,
            "pages": pagination.pages,
        }
    )


# --- Create ----------------------------------------------------------------
@projects_bp.route("", methods=["POST"])
@jwt_required()
def create_project():
    user, err = current_user()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    validation = _first_error(data)
    if validation:
        return _json_error(validation, 400)
    ratio_error = _aspect_ratio_error(data)
    if ratio_error:
        return _json_error(ratio_error, 400)

    project = VideoProject(owner_id=user.id, aspect_ratio=DEFAULT_ASPECT_RATIO)
    _apply_values(project, data)
    db.session.add(project)
    db.session.commit()
    return jsonify({"message": "프로젝트가 생성되었습니다.", "project": project.to_dict()}), 201


# --- Retrieve --------------------------------------------------------------
@projects_bp.route("/<int:project_id>", methods=["GET"])
@jwt_required()
def get_project(project_id: int):
    user, err = current_user()
    if err:
        return err

    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user.id:
        return _json_error("프로젝트를 찾을 수 없습니다.", 404)
    return jsonify(project.to_dict())


# --- Update ----------------------------------------------------------------
@projects_bp.route("/<int:project_id>", methods=["PUT"])
@jwt_required()
def update_project(project_id: int):
    user, err = current_user()
    if err:
        return err

    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user.id:
        return _json_error("프로젝트를 찾을 수 없습니다.", 404)

    data = request.get_json(silent=True) or {}
    # Partial apply: validate only the fields that are being changed.
    for field in ("genre", "topic", "story_style", "video_style"):
        if field in data and not (data.get(field) or "").strip():
            return _json_error(f"{field} 값은 비워둘 수 없습니다.", 400)
    if "duration_seconds" in data:
        try:
            duration = int(data.get("duration_seconds"))
        except (TypeError, ValueError):
            return _json_error(
                f"duration_seconds는 {sorted(ALLOWED_DURATIONS)} 중 하나여야 합니다.", 400
            )
        if duration not in ALLOWED_DURATIONS:
            return _json_error(
                f"duration_seconds는 {sorted(ALLOWED_DURATIONS)} 중 하나여야 합니다.", 400
            )
    ratio_error = _aspect_ratio_error(data)
    if ratio_error:
        return _json_error(ratio_error, 400)

    if not any(k in data for k in (
        "genre", "topic", "duration_seconds", "story_style", "video_style", "aspect_ratio"
    )):
        return _json_error("변경할 항목이 없습니다.", 400)

    _apply_values(project, data, partial=True)
    db.session.commit()
    return jsonify({"message": "프로젝트가 수정되었습니다.", "project": project.to_dict()})


# --- Delete ----------------------------------------------------------------
@projects_bp.route("/<int:project_id>", methods=["DELETE"])
@jwt_required()
def delete_project(project_id: int):
    user, err = current_user()
    if err:
        return err

    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user.id:
        return _json_error("프로젝트를 찾을 수 없습니다.", 404)

    db.session.delete(project)
    db.session.commit()
    return jsonify({"message": "프로젝트가 삭제되었습니다."})
