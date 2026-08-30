"""AI Provider / Model settings blueprint.

Management endpoints are ``ADMIN``-only. An API-key "test connection" endpoint
uses the adapter registry to hit the provider.

Important: the API key is an admin-internal setting. The frontend must render it
in an ordinary ``type="text"`` input (never ``type="password"``) per the spec.
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..ai import AIAdapterError, get_adapter
from ..auth.decorators import roles_required
from ..extensions import db
from ..models import AIModel, AIProvider, PROVIDER_KEYS

ai_settings_bp = Blueprint("ai_settings", __name__, url_prefix="/api/settings")

# Sentinel so we can tell "not provided" from "clear the key".
_KEY_CLEAR = "__CLEAR__"


def _mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "•" * len(key)
    return f"{key[:4]}••••{key[-4:]}"


def _provider_to_dict(provider, include_key: bool) -> dict:
    data = provider.to_dict()
    data["api_key"] = provider.api_key if include_key else _mask_key(provider.api_key)
    data["has_api_key"] = bool(provider.api_key)
    return data


# --- Providers -------------------------------------------------------------
@ai_settings_bp.route("/providers", methods=["GET"])
@roles_required("ADMIN")
def list_providers():
    providers = db.session.query(AIProvider).order_by(AIProvider.id).all()
    return jsonify(
        {
            "providers": [_provider_to_dict(p, include_key=True) for p in providers],
            "adapter_keys": list(PROVIDER_KEYS),
            "count": len(providers),
        }
    )


@ai_settings_bp.route("/providers/<int:provider_id>", methods=["GET"])
@roles_required("ADMIN")
def get_provider(provider_id: int):
    provider = db.session.get(AIProvider, provider_id)
    if provider is None:
        return jsonify({"error": "Provider를 찾을 수 없습니다."}), 404
    return jsonify(_provider_to_dict(provider, include_key=True))


@ai_settings_bp.route("/providers", methods=["POST"])
@roles_required("ADMIN")
def create_provider():
    data = request.get_json(silent=True) or {}
    key = (data.get("key") or "").strip().lower()
    name = (data.get("name") or "").strip()

    if key not in PROVIDER_KEYS:
        return jsonify({"error": "유효하지 않은 provider key입니다."}), 400
    if not name:
        name = key.capitalize()
    if db.session.query(AIProvider).filter_by(key=key).first():
        return jsonify({"error": "이미 존재하는 provider입니다."}), 409

    provider = AIProvider(
        key=key,
        name=name,
        base_url=(data.get("base_url") or "").strip(),
        api_key=(data.get("api_key") or "").strip(),
        is_active=bool(data.get("is_active", True)),
        is_default=bool(data.get("is_default", False)),
    )
    db.session.add(provider)
    db.session.flush()

    # Optionally create an initial model.
    model_name = (data.get("model_name") or "").strip()
    if model_name:
        db.session.add(
            AIModel(
                provider=provider,
                name=model_name,
                display_name=(data.get("model_display_name") or model_name),
                is_active=True,
                is_default=True,
            )
        )

    db.session.commit()
    return jsonify({"message": "Provider가 생성되었습니다.", "provider": provider.to_dict()}), 201


@ai_settings_bp.route("/providers/<int:provider_id>", methods=["PUT"])
@roles_required("ADMIN")
def update_provider(provider_id: int):
    provider = db.session.get(AIProvider, provider_id)
    if provider is None:
        return jsonify({"error": "Provider를 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    if "name" in data:
        provider.name = (data.get("name") or "").strip() or provider.name
    if "base_url" in data:
        provider.base_url = (data.get("base_url") or "").strip()
    if "is_active" in data:
        provider.is_active = bool(data.get("is_active"))
    if "is_default" in data:
        provider.is_default = bool(data.get("is_default"))

    # API key handling: empty/omitted keeps existing, __CLEAR__ clears it.
    if "api_key" in data:
        val = data.get("api_key")
        if val == _KEY_CLEAR:
            provider.api_key = ""
        elif isinstance(val, str) and val.strip():
            provider.api_key = val.strip()
        # else: keep existing

    db.session.commit()
    return jsonify(
        {"message": "Provider가 수정되었습니다.", "provider": _provider_to_dict(provider, include_key=True)}
    )


@ai_settings_bp.route("/providers/<int:provider_id>", methods=["DELETE"])
@roles_required("ADMIN")
def delete_provider(provider_id: int):
    provider = db.session.get(AIProvider, provider_id)
    if provider is None:
        return jsonify({"error": "Provider를 찾을 수 없습니다."}), 404
    if provider.is_default:
        return jsonify({"error": "기본 provider는 삭제할 수 없습니다."}), 400

    db.session.delete(provider)
    db.session.commit()
    return jsonify({"message": "Provider가 삭제되었습니다."})


# --- Models ----------------------------------------------------------------
@ai_settings_bp.route("/models", methods=["GET"])
@roles_required("ADMIN")
def list_models():
    models = db.session.query(AIModel).order_by(AIModel.provider_id, AIModel.id).all()
    return jsonify({"models": [m.to_dict() for m in models], "count": len(models)})


@ai_settings_bp.route("/models", methods=["POST"])
@roles_required("ADMIN")
def create_model():
    data = request.get_json(silent=True) or {}
    provider_id = data.get("provider_id")
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "모델 이름을 입력하세요."}), 400

    provider = db.session.get(AIProvider, provider_id) if provider_id else None
    if provider is None:
        return jsonify({"error": "Provider를 찾을 수 없습니다."}), 400

    model = AIModel(
        provider=provider,
        name=name,
        display_name=(data.get("display_name") or name).strip(),
        is_active=bool(data.get("is_active", True)),
        is_default=bool(data.get("is_default", False)),
    )
    db.session.add(model)
    db.session.commit()
    return jsonify({"message": "모델이 생성되었습니다.", "model": model.to_dict()}), 201


@ai_settings_bp.route("/models/<int:model_id>", methods=["PUT"])
@roles_required("ADMIN")
def update_model(model_id: int):
    model = db.session.get(AIModel, model_id)
    if model is None:
        return jsonify({"error": "모델을 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    if "name" in data and (data.get("name") or "").strip():
        model.name = data.get("name").strip()
    if "display_name" in data:
        model.display_name = (data.get("display_name") or model.name).strip()
    if "is_active" in data:
        model.is_active = bool(data.get("is_active"))
    if "is_default" in data:
        model.is_default = bool(data.get("is_default"))

    db.session.commit()
    return jsonify({"message": "모델이 수정되었습니다.", "model": model.to_dict()})


@ai_settings_bp.route("/models/<int:model_id>", methods=["DELETE"])
@roles_required("ADMIN")
def delete_model(model_id: int):
    model = db.session.get(AIModel, model_id)
    if model is None:
        return jsonify({"error": "모델을 찾을 수 없습니다."}), 404
    if model.is_default:
        return jsonify({"error": "기본 모델은 삭제할 수 없습니다."}), 400

    db.session.delete(model)
    db.session.commit()
    return jsonify({"message": "모델이 삭제되었습니다."})


# --- Test connection -------------------------------------------------------
@ai_settings_bp.route("/providers/<int:provider_id>/test", methods=["POST"])
@roles_required("ADMIN")
def test_provider(provider_id: int):
    provider = db.session.get(AIProvider, provider_id)
    if provider is None:
        return jsonify({"error": "Provider를 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}
    model_name = data.get("model") or (provider.default_model.name if provider.default_model else "")

    adapter = get_adapter(
        provider.key,
        api_key=provider.api_key,
        base_url=provider.base_url,
        default_model=model_name,
    )
    try:
        response = adapter.test_connection(model=model_name or None)
    except AIAdapterError as exc:
        return jsonify({"error": str(exc), "connected": False}), 400

    return jsonify(
        {"connected": True, "provider": provider.key, "model": response.model, "reply": response.text}
    )
