"""STEP 4 tests: DB-backed genres + AI Provider/Model (adapter structure)."""

import uuid

import pytest

PASSWORD = "Password123"


def _unique_email(prefix="u"):
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


def _register(client):
    email = _unique_email()
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": "Test User", "password": PASSWORD},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.get_json()['access_token']}"}


def _admin_headers(client):
    from app.config import Config

    resp = client.post(
        "/api/auth/login",
        json={"email": Config.INITIAL_ADMIN_EMAIL, "password": Config.INITIAL_ADMIN_PASSWORD},
    )
    assert resp.status_code == 200, resp.get_json()
    return {"Authorization": f"Bearer {resp.get_json()['access_token']}"}


@pytest.fixture()
def user_headers(client):
    return _register(client)


@pytest.fixture()
def admin_headers(client):
    return _admin_headers(client)


# --- Genres: seed + list ---------------------------------------------------
def test_default_genres_seeded(client, user_headers):
    resp = client.get("/api/genres", headers=user_headers)
    assert resp.status_code == 200
    genres = resp.get_json()["genres"]
    assert len(genres) >= 16
    names = [g["name"] for g in genres]
    for expected in ["건축", "요리", "과학", "IT", "역사", "미스터리", "여행", "자동차", "자연", "기타"]:
        assert expected in names, expected


def test_genre_settings_fields_present(client, user_headers):
    genres = client.get("/api/genres", headers=user_headers).get_json()["genres"]
    g = genres[0]
    for field in ("story", "visual", "camera", "transformation", "narration", "prompt"):
        assert field in g, field


def test_genres_require_auth(client):
    assert client.get("/api/genres").status_code == 401


# --- Genres: admin CRUD ----------------------------------------------------
def test_admin_can_create_and_update_genre(client, admin_headers):
    resp = client.post(
        "/api/genres",
        headers=admin_headers,
        json={
            "name": "스포츠",
            "story": "역동적인 스토리",
            "visual": "고대비 비주얼",
            "camera": "빠른 판",
            "transformation": "컷 전환",
            "narration": "열정적 내레이션",
            "prompt": "스포츠 프롬프트",
        },
    )
    assert resp.status_code == 201, resp.get_json()
    gid = resp.get_json()["genre"]["id"]
    assert resp.get_json()["genre"]["story"] == "역동적인 스토리"

    upd = client.put(
        f"/api/genres/{gid}",
        headers=admin_headers,
        json={"name": "프로 스포츠", "camera": "드론"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["genre"]["name"] == "프로 스포츠"
    assert upd.get_json()["genre"]["camera"] == "드론"
    # untouched setting preserved
    assert upd.get_json()["genre"]["story"] == "역동적인 스토리"


def test_user_cannot_manage_genres(client, user_headers):
    resp = client.post(
        "/api/genres", headers=user_headers, json={"name": "해킹"}
    )
    assert resp.status_code == 403


def test_default_genre_cannot_delete(client, admin_headers):
    genres = client.get("/api/genres", headers=admin_headers).get_json()["genres"]
    default = next(g for g in genres if g["is_default"])
    resp = client.delete(f"/api/genres/{default['id']}", headers=admin_headers)
    assert resp.status_code == 400


def test_genre_duplicate_name(client, admin_headers):
    resp = client.post("/api/genres", headers=admin_headers, json={"name": "건축"})
    assert resp.status_code == 409


# --- AI providers ----------------------------------------------------------
def test_default_providers_seeded(client, admin_headers):
    resp = client.get("/api/settings/providers", headers=admin_headers)
    assert resp.status_code == 200
    providers = resp.get_json()["providers"]
    keys = {p["key"] for p in providers}
    assert {"openai", "google", "anthropic", "custom"} <= keys
    # adapter_keys listed
    assert {"openai", "google", "anthropic", "custom"} <= set(resp.get_json()["adapter_keys"])


def test_providers_require_admin(client, user_headers):
    assert client.get("/api/settings/providers", headers=user_headers).status_code == 403
    assert client.get("/api/settings/providers").status_code == 401


def test_update_provider_api_key_kept(client, admin_headers):
    providers = client.get("/api/settings/providers", headers=admin_headers).get_json()["providers"]
    openai = next(p for p in providers if p["key"] == "openai")

    # set an api key
    resp = client.put(
        f"/api/settings/providers/{openai['id']}",
        headers=admin_headers,
        json={"api_key": "sk-test-1234567890"},
    )
    assert resp.status_code == 200
    assert resp.get_json()["provider"]["api_key"] == "sk-test-1234567890"

    # re-fetch confirms it is stored
    got = client.get(f"/api/settings/providers/{openai['id']}", headers=admin_headers).get_json()
    assert got["api_key"] == "sk-test-1234567890"
    assert got["has_api_key"] is True


def test_update_provider_clears_api_key(client, admin_headers):
    providers = client.get("/api/settings/providers", headers=admin_headers).get_json()["providers"]
    google = next(p for p in providers if p["key"] == "google")
    client.put(
        f"/api/settings/providers/{google['id']}",
        headers=admin_headers,
        json={"api_key": "AIza-test123456"},
    )
    resp = client.put(
        f"/api/settings/providers/{google['id']}",
        headers=admin_headers,
        json={"api_key": "__CLEAR__"},
    )
    assert resp.status_code == 200
    got = client.get(f"/api/settings/providers/{google['id']}", headers=admin_headers).get_json()
    assert got["api_key"] == ""
    assert got["has_api_key"] is False


# --- AI models -------------------------------------------------------------
def test_list_and_create_model(client, admin_headers):
    providers = client.get("/api/settings/providers", headers=admin_headers).get_json()["providers"]
    custom = next(p for p in providers if p["key"] == "custom")

    resp = client.post(
        "/api/settings/models",
        headers=admin_headers,
        json={"provider_id": custom["id"], "name": "my-llama-3", "display_name": "My Llama 3"},
    )
    assert resp.status_code == 201
    assert resp.get_json()["model"]["provider_key"] == "custom"

    models = client.get("/api/settings/models", headers=admin_headers).get_json()["models"]
    assert any(m["name"] == "my-llama-3" for m in models)


def test_update_and_delete_model(client, admin_headers):
    providers = client.get("/api/settings/providers", headers=admin_headers).get_json()["providers"]
    custom = next(p for p in providers if p["key"] == "custom")
    created = client.post(
        "/api/settings/models",
        headers=admin_headers,
        json={"provider_id": custom["id"], "name": "tmp-model"},
    ).get_json()["model"]

    upd = client.put(
        f"/api/settings/models/{created['id']}",
        headers=admin_headers,
        json={"is_active": False, "display_name": "Tmp Model"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["model"]["is_active"] is False

    dele = client.delete(
        f"/api/settings/models/{created['id']}", headers=admin_headers
    )
    assert dele.status_code == 200


# --- Adapter structure -----------------------------------------------------
def test_adapter_registry_mapping():
    from app.ai import get_adapter, list_adapters, adapter_classes
    from app.ai.anthropic_adapter import AnthropicAdapter
    from app.ai.custom_adapter import CustomAdapter
    from app.ai.google_adapter import GoogleAdapter
    from app.ai.openai_adapter import OpenAIAdapter

    assert adapter_classes["openai"] is OpenAIAdapter
    assert adapter_classes["google"] is GoogleAdapter
    assert adapter_classes["anthropic"] is AnthropicAdapter
    assert adapter_classes["custom"] is CustomAdapter

    a = get_adapter("openai", api_key="x", base_url="http://localhost")
    assert isinstance(a, OpenAIAdapter)

    with pytest.raises(ValueError):
        get_adapter("nope")


def test_openai_adapter_builds_request_and_normalizes(monkeypatch):
    """Verify request shape + response normalization using a fake requests."""
    import app.ai.openai_adapter as mod

    captured = {}

    def fake_post(url, json=None, headers=None, timeout=None, **kw):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        class R:
            status_code = 200

            def json(self):
                return {"choices": [{"message": {"content": "hello"}}], "usage": {"prompt_tokens": 3}}
        return R()

    monkeypatch.setattr(mod.requests, "post", fake_post)
    adapter = mod.OpenAIAdapter(api_key="sk-key", base_url="https://api.openai.com/v1", default_model="gpt-4o")
    resp = adapter.generate([mod.AIChatMessage(role="user", content="hi")])
    assert resp.text == "hello"
    assert resp.model == "gpt-4o"
    assert captured["headers"]["Authorization"] == "Bearer sk-key"
    assert captured["json"]["model"] == "gpt-4o"
    assert captured["url"].endswith("/chat/completions")
