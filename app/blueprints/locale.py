"""Locale blueprint (STEP 12).

Owner-scoped routes to create, watch, cancel, and retry a *localized* video
version for a project, and to serve its per-language assets (subtitle / final
MP4 / per-scene audio & video). The actual work runs via
``app/services/localize.py`` (a worker thread).
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request, send_file, send_from_directory
from flask_jwt_extended import jwt_required
from io import BytesIO

from ..auth.services import current_user
from ..extensions import db
from ..models import (
    LOCALE_STATUS_CHOICES,
    SceneLocale,
    VideoProject,
    log_admin_event,
)
from ..services.localize import (
    LocaleError,
    enqueue_locale,
    ensure_locale,
    locale_payload,
    request_locale_cancel,
    retry_locale,
    supported_languages,
)

locale_bp = Blueprint("locale", __name__, url_prefix="/api/projects")


def _owned_project(project_id: int, user_id: int) -> VideoProject | None:
    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user_id:
        return None
    return project


def _owned_locale(project: VideoProject, code: str):
    code = (code or "").strip().lower()
    for loc in project.locales:
        if loc.language_code == code:
            return loc
    return None


# --- Supported languages ----------------------------------------------------
@locale_bp.route("/<int:project_id>/languages", methods=["GET"])
@jwt_required()
def languages(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    items = []
    for lang in supported_languages(active_only=True):
        item = lang.to_dict()
        loc = _owned_locale(project, lang.code)
        item["enabled"] = loc is not None
        item["locale"] = loc.to_dict(include_render=True) if loc else None
        items.append(item)
    return jsonify({"languages": items, "count": len(items)})


# --- Create / enqueue locale version ---------------------------------------
@locale_bp.route("/<int:project_id>/locales", methods=["POST"])
@jwt_required()
def create(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    data = request.get_json(silent=True) or {}
    code = (data.get("language") or "").strip().lower()
    reuse_video = bool(data.get("reuse_video", True))
    try:
        locale = enqueue_locale(project, code, reuse_video=reuse_video)
    except LocaleError as exc:
        return jsonify({"error": str(exc)}), 400
    log_admin_event(
        f"프로젝트 #{project.id} {code} 로케일 실행 (재사용 영상={reuse_video})",
        scope="locale",
        actor_id=user.id,
        actor_email=user.email or "",
    )
    return jsonify({"message": "로케일 Job이 실행되었습니다.", "locale": locale.to_dict(include_render=True)}), 202


# --- List locales -----------------------------------------------------------
@locale_bp.route("/<int:project_id>/locales", methods=["GET"])
@jwt_required()
def index(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    locales = [l.to_dict(include_render=True) for l in project.locales]
    return jsonify({"locales": locales, "count": len(locales)})


# --- Detail -----------------------------------------------------------------
@locale_bp.route("/<int:project_id>/locales/<string:code>", methods=["GET"])
@jwt_required()
def get(project_id: int, code: str):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    locale = _owned_locale(project, code)
    if locale is None:
        return jsonify({"error": "로케일을 찾을 수 없습니다."}), 404
    return jsonify(locale_payload(project, locale))


# --- Cancel ----------------------------------------------------------------
@locale_bp.route("/<int:project_id>/locales/<string:code>/cancel", methods=["POST"])
@jwt_required()
def cancel(project_id: int, code: str):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    locale = _owned_locale(project, code)
    if locale is None:
        return jsonify({"error": "로케일을 찾을 수 없습니다."}), 404
    try:
        locale = request_locale_cancel(project, locale)
    except LocaleError as exc:
        return jsonify({"error": str(exc)}), 400
    log_admin_event(f"프로젝트 #{project.id} {code} 로케일 취소", scope="locale", actor_id=user.id, actor_email=user.email or "")
    return jsonify({"message": "취소 요청이 접수되었습니다.", "locale": locale.to_dict()})


# --- Retry -----------------------------------------------------------------
@locale_bp.route("/<int:project_id>/locales/<string:code>/retry", methods=["POST"])
@jwt_required()
def retry(project_id: int, code: str):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    locale = _owned_locale(project, code)
    if locale is None:
        return jsonify({"error": "로케일을 찾을 수 없습니다."}), 404
    try:
        locale = retry_locale(project, locale)
    except LocaleError as exc:
        return jsonify({"error": str(exc)}), 400
    log_admin_event(f"프로젝트 #{project.id} {code} 로케일 재시도", scope="locale", actor_id=user.id, actor_email=user.email or "")
    return jsonify({"message": "로케일을 재시도했습니다.", "locale": locale.to_dict(include_render=True)}), 202


# --- Regenerate locale video ------------------------------------------------
@locale_bp.route("/<int:project_id>/locales/<string:code>/video", methods=["POST"])
@jwt_required()
def regenerate_video(project_id: int, code: str):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    locale = _owned_locale(project, code)
    if locale is None:
        locale = ensure_locale(project, code, reuse_video=False)
    # Mark to regenerate scene video and re-run.
    locale.reuse_video = False
    db.session.commit()
    try:
        locale = enqueue_locale(project, code, reuse_video=False)
    except LocaleError as exc:
        return jsonify({"error": str(exc)}), 400
    log_admin_event(f"프로젝트 #{project.id} {code} 로케일 비디오 재생성", scope="locale", actor_id=user.id, actor_email=user.email or "")
    return jsonify({"message": "로케일 비디오를 재생성합니다.", "locale": locale.to_dict(include_render=True)}), 202


# --- Assets ----------------------------------------------------------------
@locale_bp.route("/<int:project_id>/locales/<string:code>/subtitle", methods=["GET"])
@jwt_required()
def subtitle(project_id: int, code: str):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    locale = _owned_locale(project, code)
    if locale is None:
        return jsonify({"error": "로케일을 찾을 수 없습니다."}), 404
    content = (locale.subtitle_content or "").strip()
    if not content:
        return jsonify({"error": "자막이 아직 없습니다."}), 404
    return (
        content,
        200,
        {
            "Content-Type": "text/plain; charset=utf-8",
            "Content-Disposition": f"inline; filename={code}.srt",
        },
    )


@locale_bp.route("/<int:project_id>/locales/<string:code>/final", methods=["GET"])
@jwt_required()
def final(project_id: int, code: str):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    locale = _owned_locale(project, code)
    if locale is None:
        return jsonify({"error": "로케일을 찾을 수 없습니다."}), 404
    render = locale.render
    if render is None or not render.output_bytes:
        return jsonify({"error": "최종 파일이 아직 없습니다."}), 404
    return send_file(
        BytesIO(render.output_bytes),
        mimetype="video/mp4",
        download_name=f"final-{code}.mp4",
        as_attachment=False,
    )


@locale_bp.route("/<int:project_id>/locales/<string:code>/scenes/<int:scene_id>/audio", methods=["GET"])
@jwt_required()
def scene_audio(project_id: int, code: str, scene_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    locale = _owned_locale(project, code)
    if locale is None:
        return jsonify({"error": "로케일을 찾을 수 없습니다."}), 404
    row = (
        db.session.query(SceneLocale)
        .filter_by(locale_id=locale.id, scene_id=scene_id)
        .first()
    )
    if row is None or row.tts is None or not row.tts.audio_bytes:
        return jsonify({"error": "오디오가 없습니다."}), 404
    mimetype = "audio/wav" if (row.tts.audio_format or "wav") == "wav" else "audio/mpeg"
    return send_file(BytesIO(row.tts.audio_bytes), mimetype=mimetype)
