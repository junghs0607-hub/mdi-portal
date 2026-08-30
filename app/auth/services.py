"""Shared authentication helper: resolve the current user from the JWT.

Keeps identity/type-coercion logic in one place so blueprints (auth, projects,
admin, ...) stay consistent.
"""
from __future__ import annotations

from flask import jsonify
from flask_jwt_extended import get_jwt_identity

from ..extensions import db
from ..models import User


def current_user() -> tuple[User | None, tuple | None]:
    """Return the authenticated ``User`` or an ``(error_response)`` tuple.

    ``current_user() -> (user, None)`` on success, ``(None, (payload, code))``
    on failure. The JWT identity (``sub``) is a string; we coerce to int.
    """
    raw = get_jwt_identity()
    if raw is None:
        return None, (jsonify({"error": "인증 토큰이 필요합니다."}), 401)

    try:
        user_id = int(raw)
    except (TypeError, ValueError):
        return None, (jsonify({"error": "사용자를 찾을 수 없습니다."}), 401)

    user = db.session.get(User, user_id)
    if user is None:
        return None, (jsonify({"error": "사용자를 찾을 수 없습니다."}), 401)
    if not user.is_active:
        return None, (jsonify({"error": "비활성화된 계정입니다."}), 403)
    return user, None
