"""Authentication blueprint.

Endpoints:
    POST /api/auth/register   sign up (role=USER)
    POST /api/auth/login      obtain access + refresh tokens
    POST /api/auth/refresh    rotate an access token from a refresh token
    POST /api/auth/logout     revoke the presented token (blocklist)
    GET  /api/auth/profile    current user's profile
    PUT  /api/auth/profile    update current user's profile
    PUT  /api/auth/password   change current user's password

JWT is used for authentication; authorization is role- based via the ``role``
claim and the ``roles_required`` decorator.
"""
from __future__ import annotations

import re
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Role, TokenBlocklist, User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MIN_PASSWORD_LEN = 8


# --- Helpers ---------------------------------------------------------------
def _json_error(message: str, code: int):
    body = {"error": message}
    return jsonify(body), code


def _success(message: str, data: dict | None = None, code: int = 200):
    body = {"message": message}
    if data is not None:
        body.update(data)
    return jsonify(body), code


def _normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def _is_valid_email(email: str) -> bool:
    return bool(_EMAIL_RE.match(email or ""))


def _validate_password(password: str) -> str | None:
    if not password or len(password) < _MIN_PASSWORD_LEN:
        return f"비밀번호는 {_MIN_PASSWORD_LEN}자 이상이어야 합니다."
    return None


def _load_current_user() -> tuple[User | None, tuple | None]:
    """Return the (user, error_response) from the JWT identity.

    The JWT ``sub`` claim is a string; the primary key is an int, so we coerce.
    """
    raw = get_jwt_identity()
    try:
        user_id = int(raw)
    except (TypeError, ValueError):
        return None, _json_error("사용자를 찾을 수 없습니다.", 401)
    user = db.session.get(User, user_id)
    if user is None:
        return None, _json_error("사용자를 찾을 수 없습니다.", 401)
    if not user.is_active:
        return None, _json_error("비활성화된 계정입니다.", 403)
    return user, None


def _issue_tokens(user: User) -> dict:
    role = user.role_name or Role.ROLE_USER
    additional_claims = {"role": role, "email": user.email}
    # Identity must be a string for the JWT ``sub`` claim (PyJWT requirement).
    identity = str(user.id)
    access_token = create_access_token(identity=identity, additional_claims=additional_claims)
    refresh_token = create_refresh_token(identity=identity, additional_claims=additional_claims)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user.to_dict(),
    }


# --- Register --------------------------------------------------------------
@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    email = _normalize_email(data.get("email"))
    full_name = (data.get("full_name") or "").strip()
    password = data.get("password") or ""

    if not _is_valid_email(email):
        return _json_error("유효한 이메일 주소를 입력하세요.", 400)
    pw_error = _validate_password(password)
    if pw_error:
        return _json_error(pw_error, 400)

    user_role = db.session.query(Role).filter_by(name=Role.ROLE_USER).first()
    if user_role is None:
        db.session.add(Role(name=Role.ROLE_USER, description="일반 사용자"))
        db.session.commit()
        user_role = db.session.query(Role).filter_by(name=Role.ROLE_USER).first()

    existing = db.session.query(User).filter_by(email=email).first()
    if existing:
        return _json_error("이미 등록된 이메일입니다.", 409)

    user = User(email=email, full_name=full_name or email.split("@")[0], role=user_role)
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return _json_error("이미 등록된 이메일입니다.", 409)

    return _success("회원가입이 완료되었습니다.", _issue_tokens(user), 201)


# --- Login -----------------------------------------------------------------
@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = _normalize_email(data.get("email"))
    password = data.get("password") or ""

    user = db.session.query(User).filter_by(email=email).first()
    if user is None or not user.check_password(password):
        return _json_error("이메일 또는 비밀번호가 올바르지 않습니다.", 401)
    if not user.is_active:
        return _json_error("비활성화된 계정입니다.", 403)

    return _success("로그인되었습니다.", _issue_tokens(user))


# --- Refresh ---------------------------------------------------------------
@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    raw = get_jwt_identity()
    try:
        identity = int(raw)
    except (TypeError, ValueError):
        return _json_error("사용자를 찾을 수 없습니다.", 401)
    user = db.session.get(User, identity)
    if user is None or not user.is_active:
        return _json_error("사용자를 찾을 수 없습니다.", 401)
    claim_role = user.role_name or Role.ROLE_USER
    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": claim_role, "email": user.email},
    )
    return _success("토큰이 갱신되었습니다.", {"access_token": access_token})


# --- Logout ----------------------------------------------------------------
@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    jti = get_jwt()["jti"]
    token_type = get_jwt()["type"]
    raw = get_jwt_identity()
    user_id = None
    try:
        user_id = int(raw)
    except (TypeError, ValueError):
        user_id = None
    # Keep the token unusable until it would have expired anyway.
    block = TokenBlocklist(
        jti=jti,
        token_type=token_type,
        user_id=user_id,
        expires_at=_token_expiry(),
    )
    db.session.add(block)
    db.session.commit()
    return _success("로그아웃되었습니다.")


def _token_expiry() -> datetime:
    """Best-effort expiry. If not available, default to now + access TTL."""
    expires = get_jwt().get("exp")
    if expires:
        return datetime.utcfromtimestamp(expires)
    cfg = current_app.config.get("JWT_ACCESS_TOKEN_EXPIRES")
    now = datetime.utcnow()
    return now + (cfg if cfg else __import__("datetime").timedelta(minutes=30))


# --- Profile ---------------------------------------------------------------
@auth_bp.route("/profile", methods=["GET"])
@jwt_required()
def get_profile():
    user, err = _load_current_user()
    if err:
        return err
    return jsonify(user.to_dict())


@auth_bp.route("/profile", methods=["PUT"])
@jwt_required()
def update_profile():
    user, err = _load_current_user()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    if "full_name" in data:
        full_name = (data.get("full_name") or "").strip()
        if not full_name:
            return _json_error("이름을 입력하세요.", 400)
        user.full_name = full_name

    if "email" in data:
        new_email = _normalize_email(data.get("email"))
        if not _is_valid_email(new_email):
            return _json_error("유효한 이메일 주소를 입력하세요.", 400)
        clash = db.session.query(User).filter(User.email == new_email, User.id != user.id).first()
        if clash:
            return _json_error("이미 사용 중인 이메일입니다.", 409)
        user.email = new_email

    db.session.commit()
    return _success("프로필이 업데이트되었습니다.", {"user": user.to_dict()})


# --- Change password -------------------------------------------------------
@auth_bp.route("/password", methods=["PUT"])
@jwt_required()
def change_password():
    user, err = _load_current_user()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""

    if not user.check_password(current_password):
        return _json_error("현재 비밀번호가 올바르지 않습니다.", 400)
    pw_error = _validate_password(new_password)
    if pw_error:
        return _json_error(pw_error, 400)
    if current_password == new_password:
        return _json_error("현재 비밀번호와 다른 비밀번호를 입력하세요.", 400)

    user.set_password(new_password)
    db.session.commit()
    return _success("비밀번호가 변경되었습니다.")
