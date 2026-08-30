"""Pipeline job blueprint (STEP 10).

Owner-scoped routes to create, watch, cancel, and retry an asynchronous pipeline
job for a project. The actual work runs via ``app/services/jobs.py`` (a worker
thread). These routes are only responsible for durable state transitions and
exposing the live progress to the UI.
"""

from __future__ import annotations

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from ..auth.services import current_user
from ..extensions import db
from ..models import VideoJob, VideoProject, log_admin_event
from ..services.jobs import JobError, enqueue_job, request_cancel, retry_job

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api/projects")


def _owned_project(project_id: int, user_id: int) -> VideoProject | None:
    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user_id:
        return None
    return project


def _owned_job(project: VideoProject, job_id: int) -> VideoJob | None:
    job = db.session.query(VideoJob).filter_by(id=job_id, project_id=project.id).first()
    return job


# --- Create / enqueue ------------------------------------------------------
@jobs_bp.route("/<int:project_id>/jobs", methods=["POST"])
@jwt_required()
def create(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    job = enqueue_job(project)
    log_admin_event(
        f"프로젝트 #{project.id} 파이프라인 Job #{job.id} 실행 (시도 {job.attempt})",
        scope="jobs",
        actor_id=user.id,
        actor_email=user.email or "",
    )
    return jsonify({"message": "파이프라인 Job이 실행되었습니다.", "job": job.to_dict()}), 202


# --- List ------------------------------------------------------------------
@jobs_bp.route("/<int:project_id>/jobs", methods=["GET"])
@jwt_required()
def index(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    jobs = (
        db.session.query(VideoJob)
        .filter_by(project_id=project.id)
        .order_by(VideoJob.created_at.desc())
        .limit(50)
        .all()
    )
    return jsonify({"jobs": [j.to_dict() for j in jobs]})


# --- Status ----------------------------------------------------------------
@jobs_bp.route("/<int:project_id>/jobs/<int:job_id>", methods=["GET"])
@jwt_required()
def get(project_id: int, job_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    job = _owned_job(project, job_id)
    if job is None:
        return jsonify({"error": "Job을 찾을 수 없습니다."}), 404
    return jsonify({"job": job.to_dict()})


# --- Cancel ----------------------------------------------------------------
@jobs_bp.route("/<int:project_id>/jobs/<int:job_id>/cancel", methods=["POST"])
@jwt_required()
def cancel(project_id: int, job_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    job = _owned_job(project, job_id)
    if job is None:
        return jsonify({"error": "Job을 찾을 수 없습니다."}), 404

    try:
        job = request_cancel(project, job)
    except JobError as exc:
        return jsonify({"error": str(exc)}), 400
    log_admin_event(
        f"Job #{job.id} 취소 (상태 {job.status})",
        scope="jobs",
        actor_id=user.id,
        actor_email=user.email or "",
    )
    return jsonify({"message": "취소 요청이 접수되었습니다.", "job": job.to_dict()})


# --- Retry ----------------------------------------------------------------
@jobs_bp.route("/<int:project_id>/jobs/<int:job_id>/retry", methods=["POST"])
@jwt_required()
def retry(project_id: int, job_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    job = _owned_job(project, job_id)
    if job is None:
        return jsonify({"error": "Job을 찾을 수 없습니다."}), 404

    try:
        job = retry_job(project, job)
    except JobError as exc:
        return jsonify({"error": str(exc)}), 400
    log_admin_event(
        f"Job #{job.id} 재시도 (시도 {job.attempt})",
        scope="jobs",
        actor_id=user.id,
        actor_email=user.email or "",
    )
    return jsonify({"message": "Job을 재시도했습니다.", "job": job.to_dict()}), 202
