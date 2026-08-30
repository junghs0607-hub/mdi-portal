"""TTS blueprint.

Owner-scoped. Generates per-scene speech via the TTS adapter registry and serves
the audio back. The project's TTS defaults (provider/model/voice/language/speed/
pitch) can be read and updated here.
"""
from __future__ import annotations

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import jwt_required

from ..auth.services import current_user
from ..extensions import db
from ..models import VideoProject, TTS_SETTINGS_KEYS
from ..services.tts import generate_project_tts, synthesize_scene, tts_payload
from ..tts import TTSAdapterError

tts_bp = Blueprint("tts", __name__, url_prefix="/api/projects")

# TTS setting keys that may be updated at the project level.
TTS_PROJECT_FIELDS = (
    "tts_provider", "tts_model", "tts_voice", "tts_language", "tts_speed", "tts_pitch",
)

# Map the short API names (as used in /tts/settings and generation body) to the
# project storage columns. Accepts both short and "tts_" prefixed keys.
SHORT_TO_COLUMN = {
    "provider": "tts_provider",
    "model": "tts_model",
    "voice": "tts_voice",
    "language": "tts_language",
    "speed": "tts_speed",
    "pitch": "tts_pitch",
}
COLUMN_TO_SHORT = {v: k for k, v in SHORT_TO_COLUMN.items()}

# Request-option keys (lowercase) that override settings for a generation.
SETTING_KEYS = set(TTS_SETTINGS_KEYS)


def _owned_project(project_id: int, user_id: int) -> VideoProject | None:
    project = db.session.get(VideoProject, project_id)
    if project is None or project.owner_id != user_id:
        return None
    return project


def _props_from_payload(payload: dict) -> dict:
    return {k: v for k, v in (payload or {}).items() if k in SETTING_KEYS}


def _settings_to_columns(data: dict) -> dict:
    """Turn request settings (short or 'tts_' keys) into (column, value) map."""
    out = {}
    for short, col in SHORT_TO_COLUMN.items():
        if short in data:
            out[col] = data[short]
    for col in TTS_PROJECT_FIELDS:
        if col in data:
            out[col] = data[col]
    return out


def _settings_response(project: VideoProject) -> dict:
    return {
        COLUMN_TO_SHORT.get(k, k): getattr(project, k)
        for k in TTS_PROJECT_FIELDS
    }


# --- Generate TTS for all scenes -------------------------------------------
@tts_bp.route("/<int:project_id>/tts", methods=["POST"])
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
    persist_fields = _settings_to_columns(data)
    if persist_fields:
        for col, v in persist_fields.items():
            setattr(project, col, v)
        db.session.commit()

    props = _props_from_payload(data)
    generate_project_tts(project, props)
    payload = tts_payload(project)
    return jsonify(
        {
            "message": "TTS 생성이 완료되었습니다.",
            "project": payload["project"],
            "settings": payload["settings"],
            "scenes": payload["scenes"],
        }
    )


# --- Get TTS status --------------------------------------------------------
@tts_bp.route("/<int:project_id>/tts", methods=["GET"])
@jwt_required()
def get_tts(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    return jsonify(tts_payload(project))


# --- Update project TTS defaults -------------------------------------------
@tts_bp.route("/<int:project_id>/tts/settings", methods=["GET"])
@jwt_required()
def get_settings(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    return jsonify({"settings": _settings_response(project)})


@tts_bp.route("/<int:project_id>/tts/settings", methods=["PUT"])
@jwt_required()
def put_settings(project_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    cols = _settings_to_columns(data)
    if not cols:
        return jsonify({"error": "변경할 항목이 없습니다."}), 400
    # Clamp numeric settings to a sane range before persisting.
    for col in ("tts_speed", "tts_pitch"):
        if col in cols:
            try:
                cols[col] = min(3.0, max(0.25, float(cols[col])))
            except (TypeError, ValueError):
                pass
    for col, v in cols.items():
        setattr(project, col, v)
    db.session.commit()
    return jsonify({"message": "TTS 설정이 저장되었습니다.", "settings": _settings_response(project)})


# --- Synthesize a single scene ---------------------------------------------
@tts_bp.route("/<int:project_id>/scenes/<int:scene_id>/tts", methods=["POST"])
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
        tts = synthesize_scene(project, scene, props)
    except TTSAdapterError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"message": "TTS가 생성되었습니다.", "tts": tts.to_dict()})


# --- Serve audio -----------------------------------------------------------
@tts_bp.route("/<int:project_id>/scenes/<int:scene_id>/audio", methods=["GET"])
@jwt_required()
def audio(project_id: int, scene_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404

    scene = next((s for s in project.scenes if s.id == scene_id), None)
    if scene is None or scene.tts is None or not scene.tts.audio_bytes:
        return jsonify({"error": "오디오가 없습니다."}), 404

    fmt = (scene.tts.audio_format or "wav").lower()
    mime = "audio/wav" if fmt == "wav" else "audio/mpeg"
    return Response(scene.tts.audio_bytes, mimetype=mime)


@tts_bp.route("/<int:project_id>/scenes/<int:scene_id>/tts", methods=["GET"])
@jwt_required()
def get_scene_tts(project_id: int, scene_id: int):
    user, err = current_user()
    if err:
        return err
    project = _owned_project(project_id, user.id)
    if project is None:
        return jsonify({"error": "프로젝트를 찾을 수 없습니다."}), 404
    scene = next((s for s in project.scenes if s.id == scene_id), None)
    if scene is None:
        return jsonify({"error": "Scene을 찾을 수 없습니다."}), 404
    return jsonify({"tts": scene.tts.to_dict() if scene.tts else None})
