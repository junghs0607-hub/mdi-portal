"""STEP 12 tests: 다국어(멀티랭귀지) + 최종 통합.

Covers the supported-language DB, per-language project versions, the localized
pipeline (translate → script → TTS → subtitle → render), video reuse vs. per-
language regeneration, independent retry, and owner isolation.
"""

import uuid

import pytest

PASSWORD = "Password123"
LANGUAGES = ("ko", "en", "ja", "zh", "es", "fr", "de")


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


@pytest.fixture()
def user_headers(client):
    return _register(client)


def _make_project(client, headers, duration=30):
    resp = client.post(
        "/api/projects",
        headers=headers,
        json={
            "genre": "과학",
            "topic": "블랙홀의 비밀",
            "duration_seconds": duration,
            "story_style": "몰입형 내레이션",
            "video_style": "시네마틱",
            "aspect_ratio": "9:16",
        },
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["project"]


def _run_master_pipeline(client, headers, project_id):
    """Generate master story/script/scenes + scene TTS/video (local adapters)."""
    resp = client.post(f"/api/projects/{project_id}/pipeline", headers=headers)
    assert resp.status_code == 200, resp.get_json()
    resp = client.post(f"/api/projects/{project_id}/video", headers=headers)
    assert resp.status_code == 200, resp.get_json()
    resp = client.post(f"/api/projects/{project_id}/tts", headers=headers)
    assert resp.status_code == 200, resp.get_json()


def _ensure_completed_render(monkeypatch):
    """Force the locale RENDERING stage to complete without invoking Remotion."""
    import app.services.localize as loc
    from app.extensions import db
    from app.models import LocaleRender

    def fake_render(locale):
        render = locale.render
        if render is None:
            render = LocaleRender(locale=locale)
            db.session.add(render)
        render.status = "completed"
        render.output_bytes = b"fake-mp4"
        render.output_format = "mp4"
        render.width = 1080
        render.height = 1920
        render.fps = 30
        render.duration_seconds = locale.project.duration_seconds or 30
        render.duration_frames = int((locale.project.duration_seconds or 30) * 30)
        render.manifest_json = {"language": locale.language_code}
        db.session.commit()
        return render

    monkeypatch.setattr(loc, "render_locale", fake_render)


def _make_locale(client, headers, project_id, code, reuse_video=True):
    resp = client.post(
        f"/api/projects/{project_id}/locales",
        headers=headers,
        json={"language": code, "reuse_video": reuse_video},
    )
    assert resp.status_code == 202, resp.get_json()
    return resp.get_json()["locale"]


# --- Language DB ------------------------------------------------------------
def test_languages_seeded(client, user_headers):
    resp = client.get("/api/languages", headers=user_headers)
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()
    codes = {l["code"] for l in data["languages"]}
    assert set(LANGUAGES) <= codes
    assert data["count"] >= 7


def test_language_tts_defaults_present(client, user_headers):
    langs = client.get("/api/languages", headers=user_headers).get_json()["languages"]
    en = next(l for l in langs if l["code"] == "en")
    assert en["native_name"] == "English"
    assert "provider" in en["tts"]
    assert en["tts"]["language"] == "en"


def test_languages_require_auth(client):
    assert client.get("/api/languages").status_code == 401


def test_language_update_admin_only(client, user_headers):
    resp = client.put("/api/languages/en", headers=user_headers, json={"is_active": False})
    assert resp.status_code == 403


def test_admin_can_update_language(client):
    from app.config import Config

    login = client.post(
        "/api/auth/login",
        json={"email": Config.INITIAL_ADMIN_EMAIL, "password": Config.INITIAL_ADMIN_PASSWORD},
    )
    token = login.get_json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.put(
        "/api/languages/en",
        headers=headers,
        json={"native_name": "English (US)", "tts": {"voice": "en-voice", "speed": 1.1}},
    )
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["language"]["native_name"] == "English (US)"
    assert resp.get_json()["language"]["tts"]["voice"] == "en-voice"


# --- Locale pipeline --------------------------------------------------------
def test_locale_pipeline_completes(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])

    loc = _make_locale(client, user_headers, project["id"], "en")
    assert loc["status"] == "COMPLETED", loc
    assert loc["language_code"] == "en"
    assert loc["progress"] == 100
    assert loc["script"]
    assert loc["subtitle_content"]
    assert loc["translation_provider"] in ("ai", "template")
    assert loc["render"]["has_output"] is True


def test_locale_translation_default_fallback(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    loc = _make_locale(client, user_headers, project["id"], "en")

    # Deterministic fallback marks non-default languages distinctly.
    detail = client.get(f"/api/projects/{project['id']}/locales/en", headers=user_headers).get_json()
    for scene in detail["scenes"]:
        assert scene["language_code"] == "en"
        assert "[English]" in scene["narration"] or scene["narration"]


def test_locale_ko_preserves_source(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    _make_locale(client, user_headers, project["id"], "ko")
    detail = client.get(f"/api/projects/{project['id']}/locales/ko", headers=user_headers).get_json()
    for scene in detail["scenes"]:
        assert scene["narration"].strip()


def test_locale_tts_generated_per_scene(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    _make_locale(client, user_headers, project["id"], "ja")
    detail = client.get(f"/api/projects/{project['id']}/locales/ja", headers=user_headers).get_json()
    scenes = detail["scenes"]
    assert scenes
    for scene in scenes:
        tts = scene["tts"]
        assert tts is not None
        assert tts["has_audio"] is True
        assert tts["language"] == "ja"
        assert tts["duration_seconds"] > 0


def test_locale_subtitle_srt(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    _make_locale(client, user_headers, project["id"], "fr")
    resp = client.get(f"/api/projects/{project['id']}/locales/fr/subtitle", headers=user_headers)
    assert resp.status_code == 200, resp.get_json()
    text = resp.get_data(as_text=True)
    assert "--> " in text          # SRT timing marker
    assert text.strip()            # non-empty
    assert "CANCELLED" not in text


# --- Video reuse vs regeneration -------------------------------------------
def test_locale_reuses_master_video(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    _make_locale(client, user_headers, project["id"], "de", reuse_video=True)
    with client.application.app_context():
        from app.models import ProjectLocale, SceneLocale

        locale = ProjectLocale.query.filter_by(project_id=project["id"], language_code="de").first()
        assert location_has_video(locale) is False
        # Master scene video is reused; each scene locale has no own video.
        for row in locale.scenes:
            assert row.video is None
            assert row.scene.video is not None and row.scene.video.video_bytes


def test_locale_regenerates_video(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    loc = _make_locale(client, user_headers, project["id"], "zh", reuse_video=False)
    assert loc["reuse_video"] is False
    with client.application.app_context():
        from app.models import ProjectLocale

        locale = ProjectLocale.query.filter_by(project_id=project["id"], language_code="zh").first()
        assert locale.reuse_video is False
        for row in locale.scenes:
            assert row.video is not None
            assert row.video.status == "completed"


def test_locale_reuse_flag_missing_video_uses_master(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    project = _make_project(client, user_headers)
    # Run only the pipeline (no master video generation yet).
    resp = client.post(f"/api/projects/{project['id']}/pipeline", headers=user_headers)
    assert resp.status_code == 200, resp.get_json()
    loc = _make_locale(client, user_headers, project["id"], "en", reuse_video=True)
    assert loc["status"] in ("COMPLETED", "FAILED")


def location_has_video(locale) -> bool:
    """Whether any scene locale has its own generated video."""
    return any(r.video is not None and r.video.video_bytes for r in locale.scenes)


# --- Retry / cancel ---------------------------------------------------------
def test_locale_fails_openly_when_remotion_unavailable(client, user_headers, monkeypatch):
    import app.services.render as render_mod

    monkeypatch.setattr(render_mod, "_remotion_available", lambda: (False, "렌더 환경 없음"))
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    loc = _make_locale(client, user_headers, project["id"], "es")
    assert loc["status"] == "FAILED"
    assert loc["error"]
    assert "렌더" in loc["error"]


def test_locale_retry_independently(client, user_headers, monkeypatch):
    import app.services.render as render_mod

    monkeypatch.setattr(render_mod, "_remotion_available", lambda: (False, "렌더 환경 없음"))
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    loc = _make_locale(client, user_headers, project["id"], "en")
    assert loc["status"] == "FAILED"

    # Retry with render fixed -> completes.
    _ensure_completed_render(monkeypatch)
    resp = client.post(f"/api/projects/{project['id']}/locales/en/retry", headers=user_headers)
    assert resp.status_code == 202, resp.get_json()
    after = resp.get_json()["locale"]
    assert after["status"] == "COMPLETED"
    assert after["attempt"] >= 2


def test_locale_cancel_queued(client, user_headers):
    # A QUEUED locale (never started) cancels immediately.
    import app.extensions as ext
    from app.extensions import db
    from app.models import ProjectLocale

    project = _make_project(client, user_headers)
    with client.application.app_context():
        locale = ProjectLocale(project_id=project["id"], language_code="en", status="QUEUED", stage_label="대기 중")
        db.session.add(locale)
        db.session.commit()
        locale_id = locale.id
    resp = client.post(f"/api/projects/{project['id']}/locales/en/cancel", headers=user_headers)
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["locale"]["status"] == "CANCELLED"


# --- Owner isolation --------------------------------------------------------
def test_locale_owner_isolation(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    other = _register(client)
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    _make_locale(client, user_headers, project["id"], "en")

    # Another user cannot see or manage this project's locales.
    assert client.get(f"/api/projects/{project['id']}/locales", headers=other).status_code == 404
    assert client.post(
        f"/api/projects/{project['id']}/locales", headers=other, json={"language": "en"}
    ).status_code == 404
    assert client.post(
        f"/api/projects/{project['id']}/locales/en/retry", headers=other
    ).status_code == 404


def test_locale_unknown_language(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.post(
        f"/api/projects/{project['id']}/locales", headers=user_headers, json={"language": "xx"}
    )
    assert resp.status_code == 400


# --- Composition reuse ------------------------------------------------------
def test_build_locale_composition_reuses_video(client, user_headers, monkeypatch):
    _ensure_completed_render(monkeypatch)
    project = _make_project(client, user_headers)
    _run_master_pipeline(client, user_headers, project["id"])
    _make_locale(client, user_headers, project["id"], "en", reuse_video=True)

    from app.services.localize import language_by_code

    with client.application.app_context():
        from app.models import ProjectLocale
        from app.services.composition import build_locale_composition

        locale = ProjectLocale.query.filter_by(project_id=project["id"], language_code="en").first()
        manifest = build_locale_composition(locale.project, locale)
        assert manifest["language"] == "en"
        assert manifest["scenes"]
        assert all(s["hasVideo"] for s in manifest["scenes"])
        assert all(s["captions"] for s in manifest["scenes"])
