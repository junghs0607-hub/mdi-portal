"""Video blueprint (STEP 8).

Owner-scoped. Generates per-scene AI video via the video adapter registry, stores
the clip (and measured length) in the database, and serves it back. The project's
video defaults (provider/model/api_url/api_key/resolution/fps/aspect_ratio) can
be read and updated here.
"""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import jwt_required

from ..auth.services import current_user
from ..extensions import db
from ..models import VideoProject
from ..services.video import (
    _props_from_payload,
    _settings_to_columns,
    generate_project_videos,
    settings_response,
    synthesize_scene_video,
    video_payload,
)
from ..video import VideoAdapterError, normalize_resolution

video_bp = Blueprint("video", __name__, url_prefix="/api/projects")

# Content types for the clip formats we produce/serve.
_MIME = {
    "apng": "image/apng",
    "png": "image/png",
    "gif": "image/gif",
    "mp4": "video/mp4",
    "webm": "video/webm",
}


def _owned_project(project_id: int, user_id: int) -> VideoProject | None:
    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user_id:
        return None
    return project


def _coerce(cols: dict) -> dict:
    """Clamp fps and normalize resolution before persisting settings."""
    if "video_fps" in cols:
        try:
            cols["video_fps"] = min(60.0, max(1.0, float(cols["video_fps"])))
        except (TypeError, ValueError):
            pass
    if "video_resolution" in cols:
        res = normalize_resolution(cols["video_resolution"])
        if not res:
            cols.pop("video_resolution", None)
        else:
            cols["video_resolution"] = res
    return cols


# --- Generate / list videos for all scenes ---------------------------------
@video_bp.route("/<int:project_id>/video", methods=["POST"])
@jwt_required()
def generate(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    # Persist any provided settings as the project defaults (accept short keys too).
    persist_fields = _coerce(_settings_to_columns(data))
    if persist_fields:
        for col, v in persist_fields.items():
            setattr(project, col, v)
        db.session.commit()

    props = _props_from_payload(data)
    generate_project_videos(project, props)
    payload = video_payload(project)
    return jsonify(
        {
            "message": "비디오 생성이 완료되었습니다.",
            "project": payload["project"],
            "settings": payload["settings"],
            "scenes": payload["scenes"],
        }
    )


@video_bp.route("/<int:project_id>/video", methods=["GET"])
@jwt_required()
def get_video(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    return jsonify(video_payload(project))


# --- Update project video defaults -----------------------------------------
@video_bp.route("/<int:project_id>/video/settings", methods=["GET"])
@jwt_required()
def get_settings(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    return jsonify({"settings": settings_response(project, include_key=True)})


@video_bp.route("/<int:project_id>/video/settings", methods=["PUT"])
@jwt_required()
def put_settings(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    cols = _coerce(_settings_to_columns(data))
    if not cols:
        return jsonify({"error": "변경할 항목이 없습니다."}), 400
    for col, v in cols.items():
        setattr(project, col, v)
    db.session.commit()
    return jsonify({"message": "Video 설정이 저장되었습니다.", "settings": settings_response(project, include_key=True)})


# --- Synthesize a single scene ---------------------------------------------
@video_bp.route("/<int:project_id>/scenes/<int:scene_id>/video", methods=["POST"])
@jwt_required()
def synthesize_one(project_id: int, scene_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    scene = next((s for s in project.scenes if s.id == scene_id), None)
    if scene is None:
        return jsonify({"error": "Scene을 찾을 수 없습니다."}), 404

    props = _props_from_payload(request.get_json(silent=True) or {})
    try:
        video = synthesize_scene_video(project, scene, props)
    except VideoAdapterError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"message": "비디오가 생성되었습니다.", "video": video.to_dict()})


@video_bp.route("/<int:project_id>/scenes/<int:scene_id>/video", methods=["GET"])
@jwt_required()
def get_scene_video(project_id: int, scene_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    scene = next((s for s in project.scenes if s.id == scene_id), None)
    if scene is None:
        return jsonify({"error": "Scene을 찾을 수 없습니다."}), 404
    return jsonify({"video": scene.video.to_dict() if scene.video else None})


# --- Serve stored clip ------------------------------------------------------
@video_bp.route("/<int:project_id>/scenes/<int:scene_id>/file", methods=["GET"])
@jwt_required()
def file(project_id: int, scene_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    scene = next((s for s in project.scenes if s.id == scene_id), None)
    if scene is None or scene.video is None or not scene.video.video_bytes:
        return jsonify({"error": "비디오가 없습니다."}), 404

    fmt = (scene.video.video_format or "mp4").lower()
    mime = _MIME.get(fmt, "application/octet-stream")
    return Response(scene.video.video_bytes, mimetype=mime)
