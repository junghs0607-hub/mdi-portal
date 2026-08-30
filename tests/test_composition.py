"""STEP 9 tests: composition timeline builder (Scene + TTS + Subtitle sync) + render orchestration."""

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


def _full_project(client, headers, duration=60):
    """Project + pipeline + scenes + TTS so the timeline has real audio timing."""
    project = _make_project(client, headers, duration)
    assert client.post(f"/api/projects/{project['id']}/pipeline", headers=headers).status_code == 200
    scenes = client.post(f"/api/projects/{project['id']}/scenes", headers=headers).get_json()
    assert scenes
    assert client.post(f"/api/projects/{project['id']}/tts", headers=headers).status_code == 200
    return project


def _manifest(app, pid):
    """Build the composition manifest inside the app/session context."""
    from app.extensions import db
    from app.models import VideoProject
    from app.services.composition import build_composition

    with app.app_context():
        project = db.session.get(VideoProject, pid)
        return build_composition(project)


@pytest.fixture()
def user_headers(client):
    return _register(client)


@pytest.fixture()
def user2_headers(client):
    return _register(client)


# --- Sync engine -----------------------------------------------------------
def test_caption_chunking():
    from app.services.composition import split_caption_chunks

    chunks = split_caption_chunks("안녕하세요 여러분. 오늘은 블랙홀에 대해 이야기합니다! 정말 신기한 주제죠.")
    assert chunks == ["안녕하세요 여러분.", "오늘은 블랙홀에 대해 이야기합니다!", "정말 신기한 주제죠."]
    assert split_caption_chunks("") == []


def test_build_composition_syncs_scene_and_audio(app, client, user_headers):
    project = _full_project(client, user_headers, duration=60)
    manifest = _manifest(app, project["id"])
    assert manifest["fps"] == 30
    assert manifest["durationInFrames"] == sum(s["durationInFrames"] for s in manifest["scenes"])
    assert manifest["durationInFrames"] > 0
    assert len(manifest["scenes"]) >= 3

    # Scene duration is driven upward by the TTS audio timing.
    cursor = 0
    for sc in manifest["scenes"]:
        assert sc["from"] == cursor
        assert sc["durationInFrames"] > 0
        assert sc["durationSeconds"] >= sc["audioDurationSeconds"]
        assert sc["hasAudio"] is True
        assert len(sc["captions"]) > 0
        cursor = sc["from"] + sc["durationInFrames"]
    assert cursor == manifest["durationInFrames"]


def test_captions_timed_within_audio(app, client, user_headers):
    project = _full_project(client, user_headers, duration=60)
    manifest = _manifest(app, project["id"])
    fps = manifest["fps"]
    for sc in manifest["scenes"]:
        # Every caption must start inside the scene and end by scene end.
        for cap in sc["captions"]:
            assert cap["from"] >= 0
            assert cap["from"] + cap["durationInFrames"] <= sc["durationInFrames"]
            assert cap["text"].strip()


def test_timing_summary():
    from app.services.composition import timing_summary

    manifest = {
        "fps": 30,
        "durationInFrames": 600,
        "durationSeconds": 20.0,
        "scenes": [
            {"scene_number": 1, "from": 0, "durationSeconds": 10.0,
             "audioDurationSeconds": 9.0, "captions": [1, 2]},
            {"scene_number": 2, "from": 300, "durationSeconds": 10.0,
             "audioDurationSeconds": 9.0, "captions": [1]},
        ],
    }
    summary = timing_summary(manifest)
    assert summary["fps"] == 30
    assert summary["total_frames"] == 600
    assert summary["scenes"][0]["start_seconds"] == 0.0
    assert summary["scenes"][1]["start_seconds"] == 10.0
    assert summary["scenes"][0]["caption_count"] == 2


# --- API -------------------------------------------------------------------
def test_build_render_api(client, user_headers):
    project = _full_project(client, user_headers, duration=60)
    resp = client.post(f"/api/projects/{project['id']}/composition", headers=user_headers)
    assert resp.status_code == 200, resp.get_json()
    render = resp.get_json()["render"]
    assert render["status"] == "generated"
    assert render["duration_frames"] > 0
    assert len(render["manifest"]["scenes"]) >= 3


def test_get_composition(client, user_headers):
    project = _full_project(client, user_headers, duration=60)
    client.post(f"/api/projects/{project['id']}/composition", headers=user_headers)
    resp = client.get(f"/api/projects/{project['id']}/composition", headers=user_headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "generated"
    assert data["manifest"]["durationInFrames"] > 0


def test_composition_owner_isolation(client, user_headers, user2_headers):
    project = _full_project(client, user_headers, duration=60)
    assert client.post(f"/api/projects/{project['id']}/composition", headers=user2_headers).status_code == 404
    assert client.get(f"/api/projects/{project['id']}/composition", headers=user2_headers).status_code == 404
    assert client.post(f"/api/projects/{project['id']}/render", headers=user2_headers).status_code == 404


# --- Render orchestration --------------------------------------------------
def test_render_project_records_failed_without_remotion(app, client, user_headers, monkeypatch):
    project = _full_project(client, user_headers, duration=60)
    from app.services import render as render_mod

    # Force the "no Remotion" path so it fails fast and deterministically.
    monkeypatch.setattr(render_mod, "_remotion_available", lambda: (False, "no node"))

    resp = client.post(f"/api/projects/{project['id']}/render", headers=user_headers)
    assert resp.status_code == 400
    data = resp.get_json()
    assert data["render"]["status"] == "failed"
    assert data["render"]["error"]
    assert data["render"]["has_output"] is False


def test_render_project_run_directly(app, client, user_headers, monkeypatch):
    project = _full_project(client, user_headers, duration=60)
    from app.extensions import db
    from app.services import render as render_mod

    monkeypatch.setattr(render_mod, "_remotion_available", lambda: (False, "remotion not installed"))
    with app.app_context():
        from app.models import VideoProject

        p = db.session.get(VideoProject, project["id"])
        r = render_mod.render_project(p)
        assert r.status == "failed"
        assert "remotion" in (r.error or "").lower()
        assert not r.output_bytes


def test_final_404_when_no_render(client, user_headers):
    project = _make_project(client, user_headers, duration=30)
    resp = client.get(f"/api/projects/{project['id']}/final", headers=user_headers)
    assert resp.status_code == 404
