"""STEP 3 tests: video_projects CRUD + owner-only access."""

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
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _valid_body(**overrides):
    body = {
        "genre": "다큐멘터리",
        "topic": "AI와 미래 직업",
        "duration_seconds": 60,
        "story_style": "몰입형 내레이션",
        "video_style": "시네마틱",
    }
    body.update(overrides)
    return body


@pytest.fixture()
def user1(client):
    return _register(client)


@pytest.fixture()
def user2(client):
    return _register(client)


# --- Create ----------------------------------------------------------------
def test_create_project(client, user1):
    resp = client.post("/api/projects", json=_valid_body(), headers=user1)
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["project"]["genre"] == "다큐멘터리"
    assert body["project"]["duration_seconds"] == 60
    assert body["project"]["status"] == "draft"


@pytest.mark.parametrize(
    "payload",
    [
        _valid_body(genre=""),            # missing genre
        _valid_body(topic=""),            # missing topic
        _valid_body(story_style=""),      # missing story style
        _valid_body(video_style=""),      # missing video style
        _valid_body(duration_seconds=45), # invalid duration
        _valid_body(duration_seconds="x"),
    ],
)
def test_create_project_validation(client, user1, payload):
    resp = client.post("/api/projects", json=payload, headers=user1)
    assert resp.status_code == 400


# --- Read / list -----------------------------------------------------------
def test_list_projects_scoped_to_owner(client, user1, user2):
    client.post("/api/projects", json=_valid_body(topic="A"), headers=user1)
    client.post("/api/projects", json=_valid_body(topic="B"), headers=user1)
    client.post("/api/projects", json=_valid_body(topic="C"), headers=user2)

    list1 = client.get("/api/projects", headers=user1).get_json()
    assert list1["total"] == 2
    assert {p["topic"] for p in list1["projects"]} == {"A", "B"}

    list2 = client.get("/api/projects", headers=user2).get_json()
    assert list2["total"] == 1
    assert {p["topic"] for p in list2["projects"]} == {"C"}


# --- Update ----------------------------------------------------------------
def test_update_project(client, user1):
    created = client.post("/api/projects", json=_valid_body(), headers=user1).get_json()["project"]
    resp = client.put(
        f"/api/projects/{created['id']}",
        json={"duration_seconds": 120, "video_style": "애니메이션"},
        headers=user1,
    )
    assert resp.status_code == 200
    updated = resp.get_json()["project"]
    assert updated["duration_seconds"] == 120
    assert updated["video_style"] == "애니메이션"
    assert updated["genre"] == "다큐멘터리"  # untouched


def test_update_project_invalid_duration(client, user1):
    created = client.post("/api/projects", json=_valid_body(), headers=user1).get_json()["project"]
    resp = client.put(
        f"/api/projects/{created['id']}", json={"duration_seconds": 15}, headers=user1
    )
    assert resp.status_code == 400


# --- Delete ----------------------------------------------------------------
def test_delete_project(client, user1):
    created = client.post("/api/projects", json=_valid_body(), headers=user1).get_json()["project"]
    resp = client.delete(f"/api/projects/{created['id']}", headers=user1)
    assert resp.status_code == 200
    assert client.get(f"/api/projects/{created['id']}", headers=user1).status_code == 404


# --- Owner isolation -------------------------------------------------------
def test_owner_cannot_access_others_project(client, user1, user2):
    created = client.post("/api/projects", json=_valid_body(), headers=user2).get_json()["project"]

    # user1 must not read user2's project (404, not leak)
    assert client.get(f"/api/projects/{created['id']}", headers=user1).status_code == 404
    # user1 must not update user2's project
    assert (
        client.put(f"/api/projects/{created['id']}", json={"topic": "hijack"}, headers=user1).status_code
        == 404
    )
    # user1 must not delete user2's project
    assert client.delete(f"/api/projects/{created['id']}", headers=user1).status_code == 404
    # still exists for owner
    assert client.get(f"/api/projects/{created['id']}", headers=user2).status_code == 200


# --- Unauthenticated -------------------------------------------------------
def test_projects_require_auth(client):
    assert client.get("/api/projects").status_code == 401
    assert client.post("/api/projects", json=_valid_body()).status_code == 401
