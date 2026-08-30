"""Admin dashboard blueprint (STEP 11).

Admin-only endpoints for the management dashboard panels:

    Users             → app/blueprints/admin.py   (/api/admin/users)
    Genres            → app/blueprints/genres.py  (/api/genres)
    AI Providers/Models → app/blueprints/ai_settings.py (/api/settings)
    Prompt Templates  → here
    TTS               → here
    Video Providers   → here
    Jobs              → here (cross-user admin management)
    Logs              → here
    System Settings   → here

Every route in this module is guarded by ``roles_required("ADMIN")`` so a normal
USER gets ``403`` server-side.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..auth.decorators import roles_required
from ..extensions import db
from ..models import (
    PROMPT_VARIABLES,
    AdminLog,
    LOG_LEVELS,
    PromptTemplate,
    SystemSetting,
    VideoJob,
    VideoProject,
    User,
    get_setting,
    log_admin_event,
    render_template_template,
    set_setting,
    template_variables,
)
from ..services.jobs import JobError, request_cancel, retry_job
from ..tts import list_tts_adapters
from ..auth.services import current_user
from ..video import (
    ASPECT_RATIO_CHOICES,
    DEFAULT_ASPECT_RATIO,
    DEFAULT_FPS,
    DEFAULT_RESOLUTION,
    list_video_adapters,
)

admin_dashboard_bp = Blueprint("admin_dashboard", __name__, url_prefix="/api/admin")

# TTS / Video default settings are persisted in the system_settings table.
_TTS_DEFAULTS = {
    "tts.default.provider": ("local", "기본 TTS 제공자"),
    "tts.default.model": ("", "기본 TTS 모델"),
    "tts.default.voice": ("", "기본 TTS 음성"),
    "tts.default.language": ("ko", "기본 TTS 언어"),
    "tts.default.speed": (1.0, "기본 TTS 속도"),
    "tts.default.pitch": (1.0, "기본 TTS 피치"),
}

_VIDEO_DEFAULTS = {
    "video.default.provider": ("local", "기본 비디오 제공자"),
    "video.default.model": ("", "기본 비디오 모델"),
    "video.default.api_url": ("", "기본 비디오 API URL"),
    "video.default.api_key": ("", "기본 비디오 API Key"),
    "video.default.resolution": (DEFAULT_RESOLUTION, "기본 해상도"),
    "video.default.fps": (DEFAULT_FPS, "기본 FPS"),
    "video.default.aspect_ratio": (DEFAULT_ASPECT_RATIO, "기본 비율"),
}


def _settings_payload(defaults: dict) -> dict:
    """Read the stored default settings, falling back to the built-in defaults."""
    out = {}
    for key, (default, _desc) in defaults.items():
        out[key] = get_setting(key, default)
    return out


def _actor() -> tuple[int | None, str]:
    """Return ``(actor_id, actor_email)`` for the acting admin, if any."""
    user, err = current_user()
    if user is None:
        return None, ""
    return user.id, user.email or ""


def _log(message: str, *, level: str = "info", scope: str = "system") -> None:
    """Append an audit log entry attributed to the acting admin."""
    actor_id, actor_email = _actor()
    log_admin_event(
        message, level=level, scope=scope, actor_id=actor_id, actor_email=actor_email
    )


# =========================================================================
# Prompt Templates
# =========================================================================
@admin_dashboard_bp.route("/prompt-templates", methods=["GET"])
@roles_required("ADMIN")
def list_prompt_templates():
    templates = db.session.query(PromptTemplate).order_by(PromptTemplate.name).all()
    return jsonify(
        {
            "templates": [t.to_dict() for t in templates],
            "variables": list(PROMPT_VARIABLES),
            "count": len(templates),
        }
    )


@admin_dashboard_bp.route("/prompt-templates/<int:template_id>", methods=["GET"])
@roles_required("ADMIN")
def get_prompt_template(template_id: int):
    template = db.session.get(PromptTemplate, template_id)
    if template is None:
        return jsonify({"error": "템플릿을 찾을 수 없습니다."}), 404
    return jsonify(template.to_dict())


@admin_dashboard_bp.route("/prompt-templates", methods=["POST"])
@roles_required("ADMIN")
def create_prompt_template():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    key = (data.get("key") or "").strip().lower()
    if not name:
        return jsonify({"error": "템플릿 이름을 입력하세요."}), 400
    if not key:
        key = name.lower().replace(" ", "-")[:80]
    if db.session.query(PromptTemplate).filter_by(key=key).first():
        return jsonify({"error": "이미 존재하는 key입니다."}), 409

    is_default = bool(data.get("is_default", False))
    template = PromptTemplate(
        name=name,
        key=key,
        description=(data.get("description") or "").strip(),
        category=(data.get("category") or "video").strip(),
        content=(data.get("content") or ""),
        is_active=bool(data.get("is_active", True)),
        is_default=is_default,
    )
    db.session.add(template)
    db.session.commit()
    _log(f"프롬프트 템플릿 생성: {name} ({key})", scope="prompt-template")
    return jsonify({"message": "템플릿이 생성되었습니다.", "template": template.to_dict()}), 201


@admin_dashboard_bp.route("/prompt-templates/<int:template_id>", methods=["PUT"])
@roles_required("ADMIN")
def update_prompt_template(template_id: int):
    template = db.session.get(PromptTemplate, template_id)
    if template is None:
        return jsonify({"error": "템플릿을 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    if "name" in data and (data.get("name") or "").strip():
        template.name = data["name"].strip()
    if "description" in data:
        template.description = (data.get("description") or "").strip()
    if "category" in data:
        template.category = (data.get("category") or "").strip()
    if "content" in data:
        template.content = data.get("content") or ""
    if "is_active" in data:
        template.is_active = bool(data.get("is_active"))
    if "is_default" in data:
        template.is_default = bool(data.get("is_default"))

    db.session.commit()
    _log(
        f"프롬프트 템플릿 수정: {template.name} ({template.key})",
        scope="prompt-template",
    )
    return jsonify({"message": "템플릿이 수정되었습니다.", "template": template.to_dict()})


@admin_dashboard_bp.route("/prompt-templates/<int:template_id>", methods=["DELETE"])
@roles_required("ADMIN")
def delete_prompt_template(template_id: int):
    template = db.session.get(PromptTemplate, template_id)
    if template is None:
        return jsonify({"error": "템플릿을 찾을 수 없습니다."}), 404
    if template.is_default:
        return jsonify({"error": "기본 템플릿은 삭제할 수 없습니다."}), 400

    key = template.key
    db.session.delete(template)
    db.session.commit()
    _log(f"프롬프트 템플릿 삭제: {key}", scope="prompt-template")
    return jsonify({"message": "템플릿이 삭제되었습니다."})


@admin_dashboard_bp.route("/prompt-templates/render", methods=["POST"])
@roles_required("ADMIN")
def render_prompt_template():
    """Interpolate ``{{...}}`` variables in a template (or raw content).

    Body: ``{template_id?, content?, variables?}``. If ``content`` is omitted a
    ``template_id`` must reference an existing template.
    """
    data = request.get_json(silent=True) or {}
    variables = data.get("variables") or {}
    if not isinstance(variables, dict):
        return jsonify({"error": "variables는 객체여야 합니다."}), 400

    content = (data.get("content") or "").strip()
    if not content and "template_id" in data:
        template = db.session.get(PromptTemplate, data["template_id"])
        if template is None:
            return jsonify({"error": "템플릿을 찾을 수 없습니다."}), 404
        content = template.content

    rendered = render_template_template(content, variables)
    return jsonify(
        {
            "rendered": rendered,
            "used_variables": template_variables(content),
            "provided_variables": sorted(variables.keys()),
            "variables": list(PROMPT_VARIABLES),
        }
    )


# =========================================================================
# TTS
# =========================================================================
@admin_dashboard_bp.route("/tts", methods=["GET"])
@roles_required("ADMIN")
def get_tts_dashboard():
    return jsonify(
        {
            "adapters": [{"key": k} for k in list_tts_adapters()],
            "settings": _settings_payload(_TTS_DEFAULTS),
            "setting_keys": {k: d for k, (_, d) in _TTS_DEFAULTS.items()},
        }
    )


@admin_dashboard_bp.route("/tts/settings", methods=["PUT"])
@roles_required("ADMIN")
def update_tts_settings():
    data = request.get_json(silent=True) or {}
    mapping = {
        "provider": "tts.default.provider",
        "model": "tts.default.model",
        "voice": "tts.default.voice",
        "language": "tts.default.language",
        "speed": "tts.default.speed",
        "pitch": "tts.default.pitch",
    }
    updated = {}
    for field, key in mapping.items():
        if field in data:
            set_setting(key, data[field])
            updated[key] = data[field]
    _log("TTS 기본 설정이 변경되었습니다.", scope="tts")
    return jsonify({"message": "TTS 설정이 저장되었습니다.", "settings": _settings_payload(_TTS_DEFAULTS), "updated": updated})


# =========================================================================
# Video Providers
# =========================================================================
@admin_dashboard_bp.route("/video/providers", methods=["GET"])
@roles_required("ADMIN")
def get_video_dashboard():
    adapters = []
    for key in list_video_adapters():
        adapters.append(
            {
                "key": key,
                "api_key": get_setting(f"video.provider.{key}.api_key", ""),
                "base_url": get_setting(f"video.provider.{key}.base_url", ""),
            }
        )
    return jsonify(
        {
            "adapters": adapters,
            "settings": _settings_payload(_VIDEO_DEFAULTS),
            "setting_keys": {k: d for k, (_, d) in _VIDEO_DEFAULTS.items()},
            "aspect_ratio_choices": list(ASPECT_RATIO_CHOICES),
            "default_resolution": DEFAULT_RESOLUTION,
            "default_fps": DEFAULT_FPS,
            "default_aspect_ratio": DEFAULT_ASPECT_RATIO,
        }
    )


@admin_dashboard_bp.route("/video/providers", methods=["PUT"])
@roles_required("ADMIN")
def update_video_dashboard():
    data = request.get_json(silent=True) or {}
    updated = {}

    # Provider-level config (per adapter key).
    for config in data.get("providers") or []:
        key = (config.get("key") or "").strip()
        if not key:
            continue
        if "api_key" in config:
            set_setting(f"video.provider.{key}.api_key", config.get("api_key") or "")
        if "base_url" in config:
            set_setting(f"video.provider.{key}.base_url", config.get("base_url") or "")
        updated[f"video.provider.{key}"] = key

    # Global default settings.
    mapping = {
        "provider": "video.default.provider",
        "model": "video.default.model",
        "api_url": "video.default.api_url",
        "api_key": "video.default.api_key",
        "resolution": "video.default.resolution",
        "fps": "video.default.fps",
        "aspect_ratio": "video.default.aspect_ratio",
    }
    for field, key in mapping.items():
        if field in data:
            set_setting(key, data[field])
            updated[key] = data[field]

    _log("Video Provider 설정이 변경되었습니다.", scope="video")
    return jsonify({"message": "Video 설정이 저장되었습니다.", "settings": _settings_payload(_VIDEO_DEFAULTS), "updated": updated})


# =========================================================================
# Jobs (cross-user admin management)
# =========================================================================
def _job_detail(job: VideoJob) -> dict:
    data = job.to_dict()
    project = db.session.get(VideoProject, job.project_id)
    owner = db.session.get(User, job.owner_id)
    if project:
        data["project_title"] = f"{project.genre} · {project.topic}"
        data["genre"] = project.genre
        data["topic"] = project.topic
    else:
        data["project_title"] = None
        data["genre"] = None
        data["topic"] = None
    data["owner_email"] = owner.email if owner else None
    return data


@admin_dashboard_bp.route("/jobs", methods=["GET"])
@roles_required("ADMIN")
def list_admin_jobs():
    status = (request.args.get("status") or "").strip().upper() or None
    query = db.session.query(VideoJob)
    if status:
        query = query.filter(VideoJob.status == status)
    query = query.order_by(VideoJob.created_at.desc())

    limit = min(max(int(request.args.get("limit", 100) or 100), 1), 500)
    offset = max(int(request.args.get("offset", 0) or 0), 0)
    total = query.count()
    jobs = query.offset(offset).limit(limit).all()

    return jsonify(
        {
            "jobs": [_job_detail(j) for j in jobs],
            "total": total,
            "count": len(jobs),
            "limit": limit,
            "offset": offset,
        }
    )


@admin_dashboard_bp.route("/jobs/<int:job_id>", methods=["GET"])
@roles_required("ADMIN")
def get_admin_job(job_id: int):
    job = db.session.get(VideoJob, job_id)
    if job is None:
        return jsonify({"error": "Job을 찾을 수 없습니다."}), 404
    return jsonify({"job": _job_detail(job)})


@admin_dashboard_bp.route("/jobs/<int:job_id>/cancel", methods=["POST"])
@roles_required("ADMIN")
def admin_cancel_job(job_id: int):
    job = db.session.get(VideoJob, job_id)
    if job is None:
        return jsonify({"error": "Job을 찾을 수 없습니다."}), 404
    project = db.session.get(VideoProject, job.project_id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    try:
        job = request_cancel(project, job)
    except JobError as exc:
        return jsonify({"error": str(exc)}), 400
    _log(f"관리자 Job 취소: #{job.id} ({job.status})", scope="jobs")
    return jsonify({"message": "취소 요청이 접수되었습니다.", "job": job.to_dict()})


@admin_dashboard_bp.route("/jobs/<int:job_id>/retry", methods=["POST"])
@roles_required("ADMIN")
def admin_retry_job(job_id: int):
    job = db.session.get(VideoJob, job_id)
    if job is None:
        return jsonify({"error": "Job을 찾을 수 없습니다."}), 404
    project = db.session.get(VideoProject, job.project_id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    try:
        job = retry_job(project, job)
    except JobError as exc:
        return jsonify({"error": str(exc)}), 400
    _log(f"관리자 Job 재시도: #{job.id}", scope="jobs")
    return jsonify({"message": "Job을 재시도했습니다.", "job": job.to_dict()}), 202


# =========================================================================
# Logs
# =========================================================================
@admin_dashboard_bp.route("/logs", methods=["GET"])
@roles_required("ADMIN")
def list_admin_logs():
    level = (request.args.get("level") or "").strip().lower() or None
    scope = (request.args.get("scope") or "").strip() or None
    query = db.session.query(AdminLog)
    if level:
        query = query.filter(AdminLog.level == level)
    if scope:
        query = query.filter(AdminLog.scope == scope)
    query = query.order_by(AdminLog.created_at.desc())

    limit = min(max(int(request.args.get("limit", 100) or 100), 1), 500)
    offset = max(int(request.args.get("offset", 0) or 0), 0)
    total = query.count()
    logs = query.offset(offset).limit(limit).all()

    return jsonify(
        {
            "logs": [l.to_dict() for l in logs],
            "total": total,
            "count": len(logs),
            "levels": list(LOG_LEVELS),
            "scopes": sorted({s for (s,) in db.session.query(AdminLog.scope).distinct().all()}),
        }
    )


@admin_dashboard_bp.route("/logs", methods=["POST"])
@roles_required("ADMIN")
def create_admin_log():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "메시지를 입력하세요."}), 400
    actor_id, actor_email = _actor()
    log = AdminLog(
        level=(data.get("level") or "info").lower(),
        scope=(data.get("scope") or "system").strip(),
        message=message,
        actor_id=data.get("actor_id", actor_id),
        actor_email=(data.get("actor_email") or actor_email or "").strip(),
    )
    db.session.add(log)
    db.session.commit()
    return jsonify({"message": "로그가 기록되었습니다.", "log": log.to_dict()}), 201


# =========================================================================
# System Settings
# =========================================================================
@admin_dashboard_bp.route("/system-settings", methods=["GET"])
@roles_required("ADMIN")
def list_system_settings():
    rows = db.session.query(SystemSetting).order_by(SystemSetting.key).all()
    return jsonify({"settings": [s.to_dict() for s in rows], "count": len(rows)})


@admin_dashboard_bp.route("/system-settings/<string:key>", methods=["GET"])
@roles_required("ADMIN")
def get_system_setting(key: str):
    row = db.session.query(SystemSetting).filter_by(key=key).first()
    if row is None:
        return jsonify({"error": "설정을 찾을 수 없습니다."}), 404
    return jsonify(row.to_dict())


@admin_dashboard_bp.route("/system-settings", methods=["POST"])
@roles_required("ADMIN")
def create_system_setting():
    data = request.get_json(silent=True) or {}
    key = (data.get("key") or "").strip()
    if not key:
        return jsonify({"error": "key를 입력하세요."}), 400
    existing = db.session.query(SystemSetting).filter_by(key=key).first()
    if existing:
        return jsonify({"error": "이미 존재하는 key입니다."}), 409
    row = SystemSetting(key=key)
    # Set the value through the JSON property.
    row.value_json = data.get("value")
    if data.get("description"):
        row.description = data["description"].strip()
    db.session.add(row)
    db.session.commit()
    _log(f"시스템 설정 생성: {key}", scope="system-settings")
    return jsonify({"message": "설정이 생성되었습니다.", "setting": row.to_dict()}), 201


@admin_dashboard_bp.route("/system-settings/<string:key>", methods=["PUT"])
@roles_required("ADMIN")
def update_system_setting(key: str):
    row = db.session.query(SystemSetting).filter_by(key=key).first()
    if row is None:
        return jsonify({"error": "설정을 찾을 수 없습니다."}), 404
    data = request.get_json(silent=True) or {}
    if "value" in data:
        row.value_json = data.get("value")
    if "description" in data:
        row.description = (data.get("description") or "").strip()
    db.session.commit()
    _log(f"시스템 설정 수정: {key}", scope="system-settings")
    return jsonify({"message": "설정이 수정되었습니다.", "setting": row.to_dict()})


@admin_dashboard_bp.route("/system-settings/<string:key>", methods=["DELETE"])
@roles_required("ADMIN")
def delete_system_setting(key: str):
    row = db.session.query(SystemSetting).filter_by(key=key).first()
    if row is None:
        return jsonify({"error": "설정을 찾을 수 없습니다."}), 404
    db.session.delete(row)
    db.session.commit()
    _log(f"시스템 설정 삭제: {key}", scope="system-settings")
    return jsonify({"message": "설정이 삭제되었습니다."})
