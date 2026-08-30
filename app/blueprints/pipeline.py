"""Pipeline blueprint: Story Blueprint → Transformation → Narration Script.

Owner-scoped (users may only run the pipeline on their own projects). The
generation is synchronous and orchestrated by ``app/services/pipeline.py``.
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..auth.services import current_user
from ..extensions import db
from ..models import VideoProject
from ..services.pipeline import (
    generate_narration_script,
    generate_story_blueprint,
    generate_transformation_blueprint,
    run_pipeline,
)

pipeline_bp = Blueprint("pipeline", __name__)


def _owned_project(project_id: int, user_id: int) -> VideoProject | None:
    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user_id:
        return None
    return project


# --- Full pipeline ---------------------------------------------------------
@pipeline_bp.route("/api/projects/<int:project_id>/pipeline", methods=["POST"])
@jwt_required()
def create_pipeline(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    result = run_pipeline(project)
    project.status = "processing"
    db.session.commit()
    result["project"] = project.to_dict()
    return jsonify(result)


@pipeline_bp.route("/api/projects/<int:project_id>/pipeline", methods=["GET"])
@jwt_required()
def get_pipeline(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    return jsonify(
        {
            "project": project.to_dict(),
            "story_blueprint": project.story_blueprint.to_dict() if project.story_blueprint else None,
            "transformation_blueprint": project.transformation_blueprint.to_dict()
            if project.transformation_blueprint
            else None,
            "narration_script": project.narration_script.to_dict() if project.narration_script else None,
        }
    )


# --- Individual stages -----------------------------------------------------
@pipeline_bp.route("/api/projects/<int:project_id>/blueprint", methods=["POST"])
@jwt_required()
def create_blueprint(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    story = generate_story_blueprint(project)
    return jsonify({"message": "Story Blueprint가 생성되었습니다.", "story_blueprint": story.to_dict()})


@pipeline_bp.route("/api/projects/<int:project_id>/blueprint", methods=["GET"])
@jwt_required()
def get_blueprint(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    if project.story_blueprint is None:
        return jsonify({"error": "아직 Story Blueprint가 없습니다."}), 404
    return jsonify({"story_blueprint": project.story_blueprint.to_dict()})


@pipeline_bp.route("/api/projects/<int:project_id>/transformation", methods=["POST"])
@jwt_required()
def create_transformation(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    tb = generate_transformation_blueprint(project)
    return jsonify({"message": "Transformation Blueprint가 생성되었습니다.", "transformation_blueprint": tb.to_dict()})


@pipeline_bp.route("/api/projects/<int:project_id>/transformation", methods=["GET"])
@jwt_required()
def get_transformation(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    if project.transformation_blueprint is None:
        return jsonify({"error": "아직 Transformation Blueprint가 없습니다."}), 404
    return jsonify({"transformation_blueprint": project.transformation_blueprint.to_dict()})


@pipeline_bp.route("/api/projects/<int:project_id>/script", methods=["POST"])
@jwt_required()
def create_script(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    script = generate_narration_script(project)
    return jsonify({"message": "Narration Script가 생성되었습니다.", "narration_script": script.to_dict()})


@pipeline_bp.route("/api/projects/<int:project_id>/script", methods=["GET"])
@jwt_required()
def get_script(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    if project.narration_script is None:
        return jsonify({"error": "아직 Narration Script가 없습니다."}), 404
    return jsonify({"narration_script": project.narration_script.to_dict()})
