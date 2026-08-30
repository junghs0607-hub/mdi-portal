"""Genres blueprint.

Genres carry the AI settings used when generating videos. List is open to any
authenticated user (used by the project form); create/update/delete require
``ADMIN``.

The six settings a genre stores:
    story / visual / camera / transformation / narration / prompt
"""
from __future__ import annotations

import re

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..auth.decorators import roles_required
from ..extensions import db
from ..models import GENRE_SETTINGS, Genre

genres_bp = Blueprint("genres", __name__, url_prefix="/api/genres")


def _slugify(name: str) -> str:
    slug = re.sub(r"[^\w\-]+", "-", name.strip().lower(), flags=re.UNICODE).strip("-")
    return slug[:80] or "genre"


def _normalize(data: dict) -> dict:
    return {k: (data.get(k) or "") for k in GENRE_SETTINGS}


# --- List (any authenticated user) -----------------------------------------
@genres_bp.route("", methods=["GET"])
@jwt_required()
def list_genres():
    genres = db.session.query(Genre).order_by(Genre.sort_order, Genre.name).all()
    return jsonify({"genres": [g.to_dict() for g in genres], "count": len(genres)})


@genres_bp.route("/<int:genre_id>", methods=["GET"])
@jwt_required()
def get_genre(genre_id: int):
    genre = db.session.get(Genre, genre_id)
    if genre is None:
        return jsonify({"error": "장르를 찾을 수 없습니다."}), 404
    return jsonify(genre.to_dict())


# --- Create / Update / Delete (ADMIN) --------------------------------------
@genres_bp.route("", methods=["POST"])
@roles_required("ADMIN")
def create_genre():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "장르 이름을 입력하세요."}), 400

    clash = db.session.query(Genre).filter_by(name=name).first()
    if clash:
        return jsonify({"error": "이미 존재하는 장르입니다."}), 409
    clash_slug = db.session.query(Genre).filter_by(slug=_slugify(name)).first()
    if clash_slug:
        return jsonify({"error": "동일한 슬러그의 장르가 존재합니다."}), 409

    genre = Genre(
        name=name,
        slug=_slugify(name),
        is_default=False,
        sort_order=int(data.get("sort_order", 0) or 0),
    )
    settings = _normalize(data)
    for key, value in settings.items():
        setattr(genre, key, value)

    db.session.add(genre)
    db.session.commit()
    return jsonify({"message": "장르가 생성되었습니다.", "genre": genre.to_dict()}), 201


@genres_bp.route("/<int:genre_id>", methods=["PUT"])
@roles_required("ADMIN")
def update_genre(genre_id: int):
    genre = db.session.get(Genre, genre_id)
    if genre is None:
        return jsonify({"error": "장르를 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    if "name" in data:
        name = (data.get("name") or "").strip()
        if not name:
            return jsonify({"error": "장르 이름을 입력하세요."}), 400
        clash = db.session.query(Genre).filter(Genre.name == name, Genre.id != genre.id).first()
        if clash:
            return jsonify({"error": "이미 존재하는 장르입니다."}), 409
        genre.name = name
        genre.slug = _slugify(name)

    if "sort_order" in data:
        genre.sort_order = int(data.get("sort_order") or 0)

    if "is_default" in data:
        genre.is_default = bool(data.get("is_default"))

    # Apply any of the six settings present.
    for key in GENRE_SETTINGS:
        if key in data:
            setattr(genre, key, (data.get(key) or ""))

    db.session.commit()
    return jsonify({"message": "장르가 수정되었습니다.", "genre": genre.to_dict()})


@genres_bp.route("/<int:genre_id>", methods=["DELETE"])
@roles_required("ADMIN")
def delete_genre(genre_id: int):
    genre = db.session.get(Genre, genre_id)
    if genre is None:
        return jsonify({"error": "장르를 찾을 수 없습니다."}), 404
    if genre.is_default:
        return jsonify({"error": "기본 장르는 삭제할 수 없습니다."}), 400

    db.session.delete(genre)
    db.session.commit()
    return jsonify({"message": "장르가 삭제되었습니다."})
