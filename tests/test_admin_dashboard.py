"""STEP 11 tests: 관리자 ADMIN dashboard.

Covers the admin page + the new admin endpoints: Users, Prompt Templates,
TTS, Video Providers, cross-user Jobs, Logs, and System Settings. Genres /
AI Providers / AI Models are exercised lightly for authorization (their full
CRUD is covered in test_genres_ai.py).
"""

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


# --- Page ----------------------------------------------------------------
def test_admin_page_renders(client):
    resp = client.get("/admin")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "관리자 대시보드" in body
    for panel in ("users", "genres", "ai", "models", "prompts", "tts", "video", "jobs", "logs", "settings"):
        assert f'id="panel-{panel}"' in body


# --- Authorization: 401 / 403 --------------------------------------------
@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/admin/prompt-templates"),
        ("GET", "/api/admin/tts"),
        ("GET", "/api/admin/video/providers"),
        ("GET", "/api/admin/jobs"),
        ("GET", "/api/admin/logs"),
        ("GET", "/api/admin/system-settings"),
    ],
)
def test_admin_endpoints_require_auth(client, method, path):
    resp = client.open(path, method=method)
    assert resp.status_code == 401


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/admin/prompt-templates"),
        ("GET", "/api/admin/tts"),
        ("GET", "/api/admin/video/providers"),
        ("GET", "/api/admin/jobs"),
        ("GET", "/api/admin/logs"),
        ("GET", "/api/admin/system-settings"),
        ("GET", "/api/admin/users"),
    ],
)
def test_admin_endpoints_reject_user(client, user_headers, method, path):
    resp = client.open(path, method=method, headers=user_headers)
    assert resp.status_code == 403


def test_user_cannot_render_prompt_template(client, user_headers):
    resp = client.post(
        "/api/admin/prompt-templates/render",
        headers=user_headers,
        json={"content": "{{genre}}", "variables": {"genre": "x"}},
    )
    assert resp.status_code == 403


# --- Prompt templates -----------------------------------------------------
def test_prompt_templates_seeded(client, admin_headers):
    resp = client.get("/api/admin/prompt-templates", headers=admin_headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] >= 3
    keys = {t["key"] for t in data["templates"]}
    assert "default-video" in keys
    # The exact variable set is advertised.
    for var in ("genre", "topic", "style", "duration", "language", "blueprint", "scene", "consistencyLock"):
        assert var in data["variables"]


def test_prompt_template_create_update_delete(client, admin_headers):
    resp = client.post(
        "/api/admin/prompt-templates",
        headers=admin_headers,
        json={
            "name": "테스트 템플릿",
            "key": "test-template",
            "category": "video",
            "content": "장르: {{genre}} / 주제: {{topic}}",
        },
    )
    assert resp.status_code == 201, resp.get_json()
    tid = resp.get_json()["template"]["id"]
    assert resp.get_json()["template"]["used_variables"] == ["genre", "topic"]

    upd = client.put(
        f"/api/admin/prompt-templates/{tid}",
        headers=admin_headers,
        json={"content": "장르: {{genre}} / 스타일: {{style}}"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["template"]["used_variables"] == ["genre", "style"]

    dele = client.delete(f"/api/admin/prompt-templates/{tid}", headers=admin_headers)
    assert dele.status_code == 200


def test_prompt_template_duplicate_key(client, admin_headers):
    client.post(
        "/api/admin/prompt-templates",
        headers=admin_headers,
        json={"name": "A", "key": "dup-key", "content": "x"},
    )
    resp = client.post(
        "/api/admin/prompt-templates",
        headers=admin_headers,
        json={"name": "B", "key": "dup-key", "content": "y"},
    )
    assert resp.status_code == 409


def test_prompt_template_default_cannot_delete(client, admin_headers):
    data = client.get("/api/admin/prompt-templates", headers=admin_headers).get_json()
    default_id = next(t["id"] for t in data["templates"] if t["is_default"])
    resp = client.delete(f"/api/admin/prompt-templates/{default_id}", headers=admin_headers)
    assert resp.status_code == 400


def test_prompt_template_render_all_variables(client, admin_headers):
    content = (
        "genre={{genre}} topic={{topic}} style={{style}} duration={{duration}} "
        "language={{language}} blueprint={{blueprint}} scene={{scene}} consistency={{consistencyLock}}"
    )
    variables = {
        "genre": "다큐",
        "topic": "도시",
        "style": "시네마틱",
        "duration": 30,
        "language": "ko",
        "blueprint": "HOOK",
        "scene": "1번 씬",
        "consistencyLock": "공통 설정",
    }
    resp = client.post(
        "/api/admin/prompt-templates/render",
        headers=admin_headers,
        json={"content": content, "variables": variables},
    )
    assert resp.status_code == 200, resp.get_json()
    rendered = resp.get_json()["rendered"]
    for key, value in variables.items():
        assert str(value) in rendered
        assert ("{{" + key + "}}") not in rendered


def test_prompt_template_render_via_template_id(client, admin_headers):
    data = client.get("/api/admin/prompt-templates", headers=admin_headers).get_json()
    template = data["templates"][0]
    resp = client.post(
        "/api/admin/prompt-templates/render",
        headers=admin_headers,
        json={"template_id": template["id"], "variables": {"genre": "과학", "topic": "블랙홀"}},
    )
    assert resp.status_code == 200, resp.get_json()


# --- TTS ------------------------------------------------------------------
def test_tts_dashboard_lists_adapters_and_settings(client, admin_headers):
    resp = client.get("/api/admin/tts", headers=admin_headers)
    assert resp.status_code == 200
    data = resp.get_json()
    keys = {a["key"] for a in data["adapters"]}
    assert {"local", "openai", "google", "custom"} <= keys
    assert "tts.default.provider" in data["settings"]
    assert data["settings"]["tts.default.language"] == "ko"


def test_tts_settings_update(client, admin_headers):
    resp = client.put(
        "/api/admin/tts/settings",
        headers=admin_headers,
        json={"provider": "openai", "model": "tts-1", "voice": "alloy", "language": "en", "speed": 1.2, "pitch": 0.9},
    )
    assert resp.status_code == 200, resp.get_json()
    s = resp.get_json()["settings"]
    assert s["tts.default.provider"] == "openai"
    assert s["tts.default.model"] == "tts-1"
    assert s["tts.default.speed"] == 1.2
    assert s["tts.default.pitch"] == 0.9


# --- Video providers ------------------------------------------------------
def test_video_dashboard_lists_adapters_and_settings(client, admin_headers):
    resp = client.get("/api/admin/video/providers", headers=admin_headers)
    assert resp.status_code == 200
    data = resp.get_json()
    keys = {a["key"] for a in data["adapters"]}
    assert {"local", "openai", "google", "custom"} <= keys
    assert "video.default.aspect_ratio" in data["settings"]
    assert data["aspect_ratio_choices"]


def test_video_dashboard_update(client, admin_headers):
    resp = client.put(
        "/api/admin/video/providers",
        headers=admin_headers,
        json={
            "provider": "custom",
            "model": "custom-model",
            "api_url": "https://v.example/v1",
            "api_key": "vid-key",
            "resolution": "1080x1920",
            "fps": 24,
            "aspect_ratio": "9:16",
            "providers": [
                {"key": "custom", "api_key": "v-123", "base_url": "https://v.example/v1"},
                {"key": "openai", "api_key": "", "base_url": ""},
            ],
        },
    )
    assert resp.status_code == 200, resp.get_json()
    s = resp.get_json()["settings"]
    assert s["video.default.provider"] == "custom"
    assert s["video.default.model"] == "custom-model"
    assert s["video.default.resolution"] == "1080x1920"
    assert s["video.default.fps"] == 24


# --- Jobs (cross-user) ----------------------------------------------------
def _make_project(client, headers, duration=60):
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


def _admin_jobs_make(client, user_headers, status="COMPLETED", progress=100, stage_label="완료"):
    """Create a project + a raw job row, returning the job's id."""
    project = _make_project(client, user_headers)
    with client.application.app_context():
        from app.extensions import db
        from app.models import VideoJob, VideoProject

        proj = db.session.get(VideoProject, project["id"])
        job = VideoJob(project_id=proj.id, owner_id=proj.owner_id, status=status,
                       stage_label=stage_label, progress=progress, attempt=1)
        db.session.add(job)
        db.session.commit()
        return job.id


def test_admin_lists_jobs_across_users(client, admin_headers, user_headers):
    job_id = _admin_jobs_make(client, user_headers, status="COMPLETED", progress=100, stage_label="완료")

    resp = client.get("/api/admin/jobs", headers=admin_headers)
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()
    assert data["total"] >= 1
    job = next(j for j in data["jobs"] if j["id"] == job_id)
    assert job["status"] == "COMPLETED"
    assert job["project_title"]
    assert job["owner_email"]


def test_admin_jobs_filter_by_status(client, admin_headers, user_headers):
    job_id = _admin_jobs_make(client, user_headers, status="FAILED", progress=41, stage_label="실패")

    resp = client.get("/api/admin/jobs?status=FAILED", headers=admin_headers)
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()
    assert all(j["status"] == "FAILED" for j in data["jobs"])
    assert any(j["id"] == job_id for j in data["jobs"])


def test_user_cannot_list_jobs(client, user_headers):
    resp = client.get("/api/admin/jobs", headers=user_headers)
    assert resp.status_code == 403


# --- Logs -----------------------------------------------------------------
def test_admin_logs_list_and_create(client, admin_headers):
    resp = client.post(
        "/api/admin/logs",
        headers=admin_headers,
        json={"level": "warning", "scope": "test", "message": "테스트 로그"},
    )
    assert resp.status_code == 201, resp.get_json()
    entry = resp.get_json()["log"]
    assert entry["level"] == "warning"

    lst = client.get("/api/admin/logs", headers=admin_headers)
    assert lst.status_code == 200
    data = lst.get_json()
    assert data["total"] >= 1
    assert any(l["message"] == "테스트 로그" for l in data["logs"])


def test_admin_logs_filter(client, admin_headers):
    client.post("/api/admin/logs", headers=admin_headers, json={"level": "error", "scope": "test", "message": "에러 로그"})
    resp = client.get("/api/admin/logs?level=error", headers=admin_headers)
    assert resp.status_code == 200
    assert all(l["level"] == "error" for l in resp.get_json()["logs"])


def test_admin_log_requires_message(client, admin_headers):
    resp = client.post("/api/admin/logs", headers=admin_headers, json={"level": "info"})
    assert resp.status_code == 400


# --- System settings ------------------------------------------------------
def test_system_settings_crud(client, admin_headers):
    resp = client.post(
        "/api/admin/system-settings",
        headers=admin_headers,
        json={"key": "site.brand", "value": "AI Video", "description": "브랜드명"},
    )
    assert resp.status_code == 201, resp.get_json()
    assert resp.get_json()["setting"]["value"] == "AI Video"

    upd = client.put(
        "/api/admin/system-settings/site.brand",
        headers=admin_headers,
        json={"value": {"name": "AI Video", "n": 3}},
    )
    assert upd.status_code == 200, upd.get_json()
    assert upd.get_json()["setting"]["value"] == {"name": "AI Video", "n": 3}

    got = client.get("/api/admin/system-settings/site.brand", headers=admin_headers)
    assert got.status_code == 200
    assert got.get_json()["value"]["name"] == "AI Video"

    lst = client.get("/api/admin/system-settings", headers=admin_headers)
    assert lst.status_code == 200
    assert any(s["key"] == "site.brand" for s in lst.get_json()["settings"])

    dele = client.delete("/api/admin/system-settings/site.brand", headers=admin_headers)
    assert dele.status_code == 200


def test_system_settings_duplicate_key(client, admin_headers):
    client.post("/api/admin/system-settings", headers=admin_headers, json={"key": "dup.setting", "value": 1})
    resp = client.post("/api/admin/system-settings", headers=admin_headers, json={"key": "dup.setting", "value": 2})
    assert resp.status_code == 409


def test_system_settings_not_found(client, admin_headers):
    resp = client.get("/api/admin/system-settings/nope", headers=admin_headers)
    assert resp.status_code == 404


# --- Render helper is also directly usable --------------------------------
def test_template_interpolation_helper():
    from app.models import render_template_template, template_variables

    out = render_template_template("{{topic}} / {{duration}}", {"topic": "바다", "duration": 30})
    assert out == "바다 / 30"
    # Unknown placeholders are left intact.
    out = render_template_template("{{missing}} {{topic}}", {"topic": "x"})
    assert out == "{{missing}} x"
    assert template_variables("{{genre}} {{topic}} {{genre}}") == ["genre", "topic"]
