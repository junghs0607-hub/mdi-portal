"""Composition blueprint (STEP 9 — Remotion).

Builds the timeline manifest (Scene Video + TTS + Subtitle → Remotion → Final MP4),
auto-syncing scene duration and audio timing. Owner-scoped.
"""

from __future__ import annotations

from flask import Blueprint, Response, jsonify
from flask_jwt_extended import jwt_required

from ..auth.services import current_user
from ..extensions import db
from ..models import VideoProject
from ..services.render import build_render, render_payload, render_project

composition_bp = Blueprint("composition", __name__, url_prefix="/api/projects")


def _owned_project(project_id: int, user_id: int) -> VideoProject | None:
    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user_id:
        return None
    return project


# --- Build / read the timeline manifest ------------------------------------
@composition_bp.route("/<int:project_id>/composition", methods=["POST"])
@jwt_required()
def build(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    render = build_render(project)
    return jsonify({"message": "타임라인이 생성되었습니다.", "render": render.to_dict()})


@composition_bp.route("/<int:project_id>/composition", methods=["GET"])
@jwt_required()
def get_composition(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    return jsonify(render_payload(project))


# --- Render (Remotion → Final MP4) -----------------------------------------
@composition_bp.route("/<int:project_id>/render", methods=["POST"])
@jwt_required()
def render(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    render_obj = render_project(project)
    if render_obj.status == "failed":
        return jsonify({"message": "렌더링 실패", "render": render_obj.to_dict()}), 400
    return jsonify({"message": "렌더링 완료", "render": render_obj.to_dict()})


# --- Serve the final MP4 ---------------------------------------------------
@composition_bp.route("/<int:project_id>/final", methods=["GET"])
@jwt_required()
def final(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    render = project.render
    if render is None or not render.output_bytes:
        return jsonify({"error": "렌더링된 최종 영상이 없습니다."}), 404
    fmt = (render.output_format or "mp4").lower()
    mime = "video/mp4" if fmt == "mp4" else "application/octet-stream"
    return Response(render.output_bytes, mimetype=mime)
