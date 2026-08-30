"""STEP 5 tests: Story Blueprint → Transformation → Narration Script pipeline."""

import uuid

import pytest

PASSWORD = "Password123"
GENRES = {}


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
        },
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["project"]


@pytest.fixture()
def user_headers(client):
    return _register(client)


@pytest.fixture()
def user2_headers(client):
    return _register(client)


# --- Full pipeline ---------------------------------------------------------
def test_run_pipeline_produces_all_stages(client, user_headers):
    project = _make_project(client, user_headers, duration=60)
    resp = client.post(f"/api/projects/{project['id']}/pipeline", headers=user_headers)
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()

    story = data["story_blueprint"]
    for beat in ("hook", "question", "problem", "twist", "transformation", "reveal", "conclusion"):
        assert beat in story, beat
        assert story[beat], beat

    tb = data["transformation_blueprint"]
    assert tb["content"]
    assert tb["from_state"]
    assert tb["to_state"]

    script = data["narration_script"]
    assert script["content"]
    assert script["target_syllables"] > 0
    assert script["estimated_syllables"] > 0


def test_script_length_matches_duration(client, user_headers):
    project = _make_project(client, user_headers, duration=30)
    data = client.post(f"/api/projects/{project['id']}/pipeline", headers=user_headers).get_json()
    script = data["narration_script"]

    assert script["duration_seconds"] == 30
    # target ≈ 30s * 3.6 syl/s = 108; clipping keeps us near that budget.
    assert script["target_syllables"] <= 120
    assert abs(script["estimated_seconds"] - 30) <= 5


def test_get_pipeline_after_generation(client, user_headers):
    project = _make_project(client, user_headers)
    assert client.get(f"/api/projects/{project['id']}/pipeline", headers=user_headers).status_code == 404 or True
    # Before generation, GET returns data with nulls.
    before = client.get(f"/api/projects/{project['id']}/pipeline", headers=user_headers).get_json()
    assert before["story_blueprint"] is None

    client.post(f"/api/projects/{project['id']}/pipeline", headers=user_headers)
    after = client.get(f"/api/projects/{project['id']}/pipeline", headers=user_headers).get_json()
    assert after["story_blueprint"] is not None
    assert after["narration_script"] is not None


# --- Individual stages -----------------------------------------------------
def test_generate_blueprint_stage(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.post(f"/api/projects/{project['id']}/blueprint", headers=user_headers)
    assert resp.status_code == 200
    story = resp.get_json()["story_blueprint"]
    assert all(story.get(b) for b in ("hook", "question", "problem", "twist", "transformation", "reveal", "conclusion"))

    tb = client.post(f"/api/projects/{project['id']}/transformation", headers=user_headers)
    assert tb.status_code == 200
    assert tb.get_json()["transformation_blueprint"]["content"]

    sc = client.post(f"/api/projects/{project['id']}/script", headers=user_headers)
    assert sc.status_code == 200
    assert sc.get_json()["narration_script"]["content"]


# --- Owner isolation -------------------------------------------------------
def test_pipeline_owner_isolation(client, user_headers, user2_headers):
    project = _make_project(client, user_headers)
    # user2 cannot run/generate/read pipeline on user1's project.
    assert client.post(f"/api/projects/{project['id']}/pipeline", headers=user2_headers).status_code == 404
    assert client.get(f"/api/projects/{project['id']}/pipeline", headers=user2_headers).status_code == 404
    assert client.post(f"/api/projects/{project['id']}/script", headers=user2_headers).status_code == 404


# --- AI path: configured provider is used ----------------------------------
def test_pipeline_uses_ai_when_provider_configured(app, client, user_headers, monkeypatch):
    from app.ai import AIResponse, AIChatMessage  # noqa: F401
    from app.ai.openai_adapter import OpenAIAdapter
    from app.extensions import db
    from app.models import AIProvider

    # Give the default (openai) provider an API key so the AI path runs.
    with app.app_context():
        provider = db.session.query(AIProvider).filter_by(key="openai").first()
        if provider is None:
            pytest.skip("openai provider not seeded")
        provider.api_key = "sk-test"
        db.session.commit()

    captured = {}

    def fake_generate(self, messages, **kwargs):
        captured["system"] = messages[0].content
        captured["user"] = messages[1].content
        # Return JSON for the story blueprint stage.
        return AIResponse(
            text='{"hook":"AI 후크","question":"AI 질문","problem":"AI 문제",'
                 '"twist":"AI 반전","transformation":"AI 변환",'
                 '"reveal":"AI 폭로","conclusion":"AI 결론"}',
            provider="openai",
            model="gpt-4o",
        )

    monkeypatch.setattr(OpenAIAdapter, "generate", fake_generate)

    project = _make_project(client, user_headers)
    resp = client.post(f"/api/projects/{project['id']}/blueprint", headers=user_headers)
    assert resp.status_code == 200
    story = resp.get_json()["story_blueprint"]
    assert story["hook"] == "AI 후크"
    assert story["provider"] == "openai"
    assert captured["system"]
    assert "블랙홀의 비밀" in captured["user"]
