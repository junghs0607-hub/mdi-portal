"""Admin blueprint.

Demonstrates role-based authorization. These endpoints require the ``ADMIN``
role (via ``roles_required``). A regular ``USER`` gets ``403``.
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..auth.decorators import roles_required
from ..extensions import db
from ..models import Role, User

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.route("/users", methods=["GET"])
@roles_required("ADMIN")
def list_users():
    users = db.session.query(User).order_by(User.id).all()
    return jsonify({"users": [u.to_dict() for u in users], "count": len(users)})


@admin_bp.route("/users/<int:user_id>", methods=["GET"])
@roles_required("ADMIN")
def get_user(user_id: int):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "사용자를 찾을 수 없습니다."}), 404
    return jsonify(user.to_dict())


@admin_bp.route("/users/<int:user_id>/role", methods=["PUT"])
@roles_required("ADMIN")
def update_user_role(user_id: int):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "사용자를 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    role_name = (data.get("role") or "").upper()
    role = db.session.query(Role).filter_by(name=role_name).first()
    if role is None:
        return jsonify({"error": "유효하지 않은 역할입니다."}), 400

    user.role = role
    db.session.commit()
    return jsonify({"message": "역할이 변경되었습니다.", "user": user.to_dict()})


@admin_bp.route("/users/<int:user_id>/active", methods=["PUT"])
@roles_required("ADMIN")
def set_user_active(user_id: int):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "사용자를 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    user.is_active = bool(data.get("is_active", True))
    db.session.commit()
    return jsonify({"message": "계정 상태가 변경되었습니다.", "user": user.to_dict()})
