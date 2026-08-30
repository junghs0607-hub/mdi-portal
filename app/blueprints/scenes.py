"""Scene blueprint.

Generates scenes from a project's Story Blueprint + Script, and manages the
shared Scene World (Character/Location/Object/Material/Color/Lighting/Camera/
Visual Style) applied to all scenes. Owner-scoped.
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..auth.services import current_user
from ..extensions import db
from ..models import VideoProject, WORLD_KEYS
from ..services.pipeline import (
    generate_scenes,
    scenes_payload,
    update_scene_world,
)

scenes_bp = Blueprint("scenes", __name__, url_prefix="/api/projects")


def _owned_project(project_id: int, user_id: int) -> VideoProject | None:
    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user_id:
        return None
    return project


# --- Generate / list scenes ------------------------------------------------
@scenes_bp.route("/<int:project_id>/scenes", methods=["POST"])
@jwt_required()
def generate(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    scenes = generate_scenes(project)
    return jsonify(
        {
            "message": f"{len(scenes)}개의 Scene이 생성되었습니다.",
            "world": project.scene_world.to_dict() if project.scene_world else None,
            "scenes": [s.to_dict() for s in scenes],
        }
    )


@scenes_bp.route("/<int:project_id>/scenes", methods=["GET"])
@jwt_required()
def list_scenes(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    return jsonify(scenes_payload(project))


# --- Scene World (shared consistency) --------------------------------------
@scenes_bp.route("/<int:project_id>/world", methods=["GET"])
@jwt_required()
def get_world(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    if project.scene_world is None:
        # Materialize defaults on first access.
        from ..services.pipeline import _world_dict

        world = _world_dict(project)
        return jsonify({"world": world})
    return jsonify({"world": project.scene_world.to_dict()})


@scenes_bp.route("/<int:project_id>/world", methods=["PUT"])
@jwt_required()
def put_world(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    if not any(k in data for k in WORLD_KEYS):
        return jsonify({"error": "변경할 항목이 없습니다."}), 400

    world = update_scene_world(project, data)
    return jsonify({"message": "Scene World가 업데이트되었습니다.", "world": world.to_dict()})
