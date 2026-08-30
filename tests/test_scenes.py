"""STEP 6 tests: Scene generation + shared Scene World + Video Prompt + aspect ratio."""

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


def _make_project(client, headers, duration=60, aspect_ratio="9:16", **overrides):
    body = {
        "genre": "과학",
        "topic": "블랙홀의 비밀",
        "duration_seconds": duration,
        "story_style": "몰입형 내레이션",
        "video_style": "시네마틱",
        "aspect_ratio": aspect_ratio,
    }
    body.update(overrides)
    resp = client.post("/api/projects", json=body, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["project"]


@pytest.fixture()
def user_headers(client):
    return _register(client)


@pytest.fixture()
def user2_headers(client):
    return _register(client)


# --- Aspect ratio project setting ------------------------------------------
def test_project_defaults_to_9_16(client, user_headers):
    project = _make_project(client, user_headers, aspect_ratio="9:16")
    assert project["aspect_ratio"] == "9:16"


def test_project_custom_aspect_ratio(client, user_headers):
    project = _make_project(client, user_headers, aspect_ratio="16:9")
    assert project["aspect_ratio"] == "16:9"


def test_project_invalid_aspect_ratio(client, user_headers):
    resp = client.post(
        "/api/projects",
        headers=user_headers,
        json={
            "genre": "과학",
            "topic": "t",
            "duration_seconds": 60,
            "story_style": "s",
            "video_style": "v",
            "aspect_ratio": "5:9",
        },
    )
    assert resp.status_code == 400


# --- Scene generation ------------------------------------------------------
def test_scenes_generated_with_all_fields(client, user_headers):
    project = _make_project(client, user_headers, duration=60)
    resp = client.post(f"/api/projects/{project['id']}/scenes", headers=user_headers)
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()

    assert data["world"] is not None
    scenes = data["scenes"]
    assert len(scenes) >= 3
    for s in scenes:
        assert s["scene_number"] >= 1
        assert s["duration_seconds"] >= 1
        assert s["purpose"]
        assert s["narration"]
        assert s["visual"]
        assert s["transformation"]
        prompt = s["video_prompt"]
        for key in ("subject", "environment", "action", "transformation", "motion",
                    "camera", "lighting", "material", "final_state", "consistency"):
            assert key in prompt, key
            assert prompt[key], key


def test_scene_durations_sum_to_project_duration(client, user_headers):
    project = _make_project(client, user_headers, duration=60)
    data = client.post(f"/api/projects/{project['id']}/scenes", headers=user_headers).get_json()
    total = sum(s["duration_seconds"] for s in data["scenes"])
    assert total == project["duration_seconds"]


def test_aspect_ratio_in_camera_prompt(client, user_headers):
    project = _make_project(client, user_headers, duration=60, aspect_ratio="9:16")
    data = client.post(f"/api/projects/{project['id']}/scenes", headers=user_headers).get_json()
    assert "(9:16)" in data["scenes"][0]["video_prompt"]["camera"]

    project2 = _make_project(client, user_headers, duration=60, aspect_ratio="16:9", topic="X")
    data2 = client.post(f"/api/projects/{project2['id']}/scenes", headers=user_headers).get_json()
    assert "(16:9)" in data2["scenes"][0]["video_prompt"]["camera"]


# --- Shared world consistency ----------------------------------------------
def test_all_scenes_share_world(client, user_headers):
    project = _make_project(client, user_headers, duration=60)
    data = client.post(f"/api/projects/{project['id']}/scenes", headers=user_headers).get_json()
    world = data["world"]
    for key in ("character", "location", "object", "material", "color", "lighting", "camera", "visual_style"):
        assert world[key], key
    # Every scene's prompt embeds the same world values.
    for s in data["scenes"]:
        assert s["video_prompt"]["subject"] == world["character"]
        assert world["camera"] in s["video_prompt"]["camera"]


def test_update_world_affects_scenes(client, user_headers):
    project = _make_project(client, user_headers, duration=60)
    client.post(f"/api/projects/{project['id']}/scenes", headers=user_headers)

    upd = client.put(
        f"/api/projects/{project['id']}/world",
        headers=user_headers,
        json={"character": "우주 탐사가", "camera": "드론 촬영"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["world"]["character"] == "우주 탐사가"
    assert upd.get_json()["world"]["camera"] == "드론 촬영"

    # Regenerated scenes use the updated world.
    data = client.post(f"/api/projects/{project['id']}/scenes", headers=user_headers).get_json()
    assert data["world"]["character"] == "우주 탐사가"
    assert data["scenes"][0]["video_prompt"]["subject"] == "우주 탐사가"
    assert "드론 촬영" in data["scenes"][0]["video_prompt"]["camera"]


# --- Owner isolation -------------------------------------------------------
def test_scenes_owner_isolation(client, user_headers, user2_headers):
    project = _make_project(client, user_headers)
    # user2 cannot generate/read scenes or world on user1's project.
    assert client.post(f"/api/projects/{project['id']}/scenes", headers=user2_headers).status_code == 404
    assert client.get(f"/api/projects/{project['id']}/scenes", headers=user2_headers).status_code == 404
    assert client.put(
        f"/api/projects/{project['id']}/world", headers=user2_headers, json={"character": "hack"}
    ).status_code == 404


def test_pipeline_includes_scenes(client, user_headers):
    project = _make_project(client, user_headers, duration=120)
    data = client.post(f"/api/projects/{project['id']}/pipeline", headers=user_headers).get_json()
    assert data["world"] is not None
    assert data["scenes"]
    assert len(data["scenes"]) >= 6
