"""STEP 2 tests: authentication + authorization (USER / ADMIN).

Uses a throwaway PostgreSQL (via conftest) and exercises the full auth flow.
The database is shared across the session, so every test uses a unique email to
keep cases independent. The default ADMIN (seeded at app creation) is used to
prove authorization.
"""
import uuid

import pytest

PASSWORD = "Password123"


def _unique_email(prefix="u"):
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


def _register(client, email=None, password=PASSWORD, role_hint=None):
    email = email or _unique_email()
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": "Test User", "password": password},
    )
    return email, resp


@pytest.fixture()
def auth_client(client):
    """A registered USER plus an authenticated header for that user."""
    email, resp = _register(client)
    assert resp.status_code == 201, resp.get_json()
    token = resp.get_json()["access_token"]
    return client, {"Authorization": f"Bearer {token}"}


# --- Registration ----------------------------------------------------------
def test_register_success(client):
    email, resp = _register(client)
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["user"]["role"] == "USER"
    assert data["access_token"]
    assert data["refresh_token"]


def test_register_duplicate(client):
    email, first = _register(client)
    assert first.status_code == 201
    dup = client.post(
        "/api/auth/register",
        json={"email": email, "password": "Another123"},
    )
    assert dup.status_code == 409


def test_register_invalid_email(client):
    resp = client.post("/api/auth/register", json={"email": "not-an-email", "password": PASSWORD})
    assert resp.status_code == 400


def test_register_short_password(client):
    resp = client.post("/api/auth/register", json={"email": _unique_email(), "password": "short"})
    assert resp.status_code == 400


# --- Login -----------------------------------------------------------------
def test_login_success(client):
    email, _ = _register(client)
    resp = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert resp.status_code == 200
    assert resp.get_json()["access_token"]


def test_login_wrong_password(client):
    email, _ = _register(client)
    resp = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert resp.status_code == 401


# --- Refresh / Logout ------------------------------------------------------
def test_refresh(client):
    _, resp = _register(client)
    refresh_token = resp.get_json()["refresh_token"]
    r = client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {refresh_token}"})
    assert r.status_code == 200
    assert r.get_json()["access_token"]


def test_logout_revokes_token(client):
    _, resp = _register(client)
    token = resp.get_json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/profile", headers=h).status_code == 200
    assert client.post("/api/auth/logout", headers=h).status_code == 200
    # Now the same token must be rejected.
    assert client.get("/api/auth/profile", headers=h).status_code == 401


# --- Profile ---------------------------------------------------------------
def test_profile_get_and_update(client, auth_client):
    cli, headers = auth_client
    resp = cli.get("/api/auth/profile", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["role"] == "USER"

    upd = cli.put(
        "/api/auth/profile",
        headers=headers,
        json={"full_name": "변경된 이름", "email": _unique_email("changed")},
    )
    assert upd.status_code == 200
    assert upd.get_json()["user"]["full_name"] == "변경된 이름"


# --- Password change -------------------------------------------------------
def test_change_password(client):
    email, resp = _register(client)
    token = resp.get_json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}

    bad = cli_put_password(client, h, "wrong", "NewSecret456")
    assert bad.status_code == 400

    ok = cli_put_password(client, h, PASSWORD, "NewSecret456")
    assert ok.status_code == 200

    old = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert old.status_code == 401
    new = client.post("/api/auth/login", json={"email": email, "password": "NewSecret456"})
    assert new.status_code == 200


def cli_put_password(client, headers, current_password, new_password):
    return client.put(
        "/api/auth/password",
        headers=headers,
        json={"current_password": current_password, "new_password": new_password},
    )


# --- Authorization: USER vs ADMIN -----------------------------------------
def test_user_cannot_access_admin(client, auth_client):
    cli, headers = auth_client
    resp = cli.get("/api/admin/users", headers=headers)
    assert resp.status_code == 403


def test_admin_can_access_admin(client):
    from app.config import Config

    login = client.post(
        "/api/auth/login",
        json={"email": Config.INITIAL_ADMIN_EMAIL, "password": Config.INITIAL_ADMIN_PASSWORD},
    )
    assert login.status_code == 200, login.get_json()
    token = login.get_json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/api/admin/users", headers=headers)
    assert resp.status_code == 200
    roles = {u["role"] for u in resp.get_json()["users"]}
    assert "ADMIN" in roles
    assert "USER" in roles


def test_admin_can_change_role(client):
    from app.config import Config

    _, resp = _register(client)
    user_id = resp.get_json()["user"]["id"]

    login = client.post(
        "/api/auth/login",
        json={"email": Config.INITIAL_ADMIN_EMAIL, "password": Config.INITIAL_ADMIN_PASSWORD},
    )
    token = login.get_json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    change = client.put(
        f"/api/admin/users/{user_id}/role",
        headers=headers,
        json={"role": "ADMIN"},
    )
    assert change.status_code == 200
    assert change.get_json()["user"]["role"] == "ADMIN"
