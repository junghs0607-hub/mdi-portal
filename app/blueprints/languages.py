"""Languages blueprint (STEP 12).

Lists supported languages to any authenticated user, and lets an ADMIN update a
language's active flag / per-language TTS defaults.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..auth.decorators import roles_required
from ..extensions import db
from ..models import Language, log_admin_event
from ..services.localize import language_by_code, supported_languages

languages_bp = Blueprint("languages", __name__, url_prefix="/api/languages")


@languages_bp.route("", methods=["GET"])
@jwt_required()
def list_languages():
    langs = supported_languages(active_only=False)
    return jsonify({"languages": [l.to_dict() for l in langs], "count": len(langs)})


@languages_bp.route("/<string:code>", methods=["GET"])
@jwt_required()
def get_language(code: str):
    lang = language_by_code(code)
    if lang is None:
        return jsonify({"error": "언어를 찾을 수 없습니다."}), 404
    return jsonify(lang.to_dict())


@languages_bp.route("/<string:code>", methods=["PUT"])
@roles_required("ADMIN")
def update_language(code: str):
    lang = language_by_code(code)
    if lang is None:
        return jsonify({"error": "언어를 찾을 수 없습니다."}), 404
    data = request.get_json(silent=True) or {}
    if "is_active" in data:
        lang.is_active = bool(data.get("is_active"))
    if "name" in data and (data.get("name") or "").strip():
        lang.name = data["name"].strip()
    if "native_name" in data and (data.get("native_name") or "").strip():
        lang.native_name = data["native_name"].strip()
    if "tts" in data and isinstance(data["tts"], dict):
        tts = data["tts"]
        if "provider" in tts:
            lang.tts_provider = tts.get("provider") or "local"
        if "model" in tts:
            lang.tts_model = tts.get("model") or ""
        if "voice" in tts:
            lang.tts_voice = tts.get("voice") or ""
        if "speed" in tts:
            lang.tts_speed = float(tts.get("speed") or 1.0)
        if "pitch" in tts:
            lang.tts_pitch = float(tts.get("pitch") or 1.0)
    db.session.commit()
    log_admin_event(f"언어 수정: {lang.code} ({lang.native_name})", scope="languages")
    return jsonify({"message": "언어가 수정되었습니다.", "language": lang.to_dict()})
