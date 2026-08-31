"""Smoke tests for the SQLite backend (no PostgreSQL required).

These tests are self-contained: they build the app against a throwaway
SQLite file and never request the PostgreSQL ``database_uri`` / ``app``
fixtures from conftest, so they run without any database server:

    pytest tests/test_sqlite.py
"""
import os
import sqlite3
import tempfile

import pytest


@pytest.fixture()
def sqlite_app():
    """Flask app wired to a fresh throwaway SQLite database file."""
    from app import create_app
    from app.config import TestingConfig

    tmpdir = tempfile.mkdtemp(prefix="aivideo-sqlite-")
    db_path = os.path.join(tmpdir, "test.db")

    class _SqliteConfig(TestingConfig):
        SQLALCHEMY_DATABASE_URI = "sqlite:///" + db_path.replace("\\", "/")
        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "connect_args": {"check_same_thread": False},
        }

    application = create_app(_SqliteConfig)
    application._sqlite_path = db_path  # type: ignore[attr-defined]
    yield application


def _register_and_login(client):
    client.post(
        "/api/auth/register",
        json={"email": "sqlite@test.com", "password": "password123", "name": "S"},
    )
    tok = client.post(
        "/api/auth/login",
        json={"email": "sqlite@test.com", "password": "password123"},
    ).get_json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def _new_project(client, headers, topic="SQLite 주제"):
    r = client.post(
        "/api/projects",
        headers=headers,
        json={
            "genre": "story",
            "topic": topic,
            "duration_seconds": 30,
            "story_style": "드라마",
            "video_style": "리얼리즘",
        },
    )
    assert r.status_code == 201, r.get_json()
    return r.get_json()["project"]["id"]


def test_sqlite_health(sqlite_app):
    c = sqlite_app.test_client()
    r = c.get("/api/health")
    assert r.status_code == 200
    body = r.get_json()
    assert body["status"] == "ok"
    assert body["database"]["connected"] is True
    assert body["database"]["dialect"] == "sqlite"


def test_sqlite_seeds_and_auth(sqlite_app):
    c = sqlite_app.test_client()
    headers = _register_and_login(c)
    assert headers["Authorization"].startswith("Bearer ")
    # Genre seed (16 defaults) is reachable through the projects API flow.
    pid = _new_project(c, headers)
    r = c.get(f"/api/projects/{pid}", headers=headers)
    assert r.status_code == 200
    proj = r.get_json()
    # Newer columns exist with defaults on SQLite.
    assert proj["aspect_ratio"] == "9:16"
    assert proj["tts_provider"] == "local"
    assert proj["video_fps"] == 30.0


def test_sqlite_project_crud(sqlite_app):
    c = sqlite_app.test_client()
    headers = _register_and_login(c)
    pid = _new_project(c, headers, topic="원본")
    assert c.get("/api/projects", headers=headers).get_json()  # list
    r = c.put(
        f"/api/projects/{pid}",
        headers=headers,
        json={"topic": "수정됨"},
    )
    assert r.status_code == 200
    assert c.get(f"/api/projects/{pid}", headers=headers).get_json()["topic"] == "수정됨"
    assert c.delete(f"/api/projects/{pid}", headers=headers).status_code == 200
    assert c.get(f"/api/projects/{pid}", headers=headers).status_code == 404


def test_sqlite_full_job_pipeline(sqlite_app):
    """Full job pipeline on SQLite: script -> scenes -> TTS -> video.

    The final Remotion render requires Node.js; without it the job is
    recorded as FAILED at stage RENDERING (by design). With Remotion set
    up it completes. Either way all DB rows must land in SQLite.
    """
    from app.extensions import db

    c = sqlite_app.test_client()
    headers = _register_and_login(c)
    pid = _new_project(c, headers)

    r = c.post(f"/api/projects/{pid}/jobs", headers=headers, json={})
    assert r.status_code == 202
    job = r.get_json()["job"]
    assert job["status"] in ("COMPLETED", "FAILED")
    if job["status"] == "FAILED":
        assert job["stage"] == "RENDERING", job

    with sqlite_app.app_context():
        scenes = db.session.execute(db.text("SELECT COUNT(*) FROM scenes")).scalar()
        tts = db.session.execute(db.text("SELECT COUNT(*) FROM scene_tts")).scalar()
        videos = db.session.execute(db.text("SELECT COUNT(*) FROM scene_videos")).scalar()
        jobs = db.session.execute(db.text("SELECT COUNT(*) FROM video_jobs")).scalar()
    assert scenes == 3
    assert tts == 3
    assert videos == 3
    assert jobs == 1


def test_sqlite_schema_upgrade_adds_missing_columns(sqlite_app):
    """A pre-existing DB missing newer columns is upgraded on boot."""
    from app import create_app
    from app.config import TestingConfig
    from app.extensions import db

    db_path = sqlite_app._sqlite_path  # type: ignore[attr-defined]
    newer = [
        "aspect_ratio", "tts_provider", "tts_model", "tts_voice",
        "tts_language", "tts_speed", "tts_pitch", "video_provider",
        "video_model", "video_api_url", "video_api_key",
        "video_resolution", "video_fps", "video_aspect_ratio",
    ]
    con = sqlite3.connect(db_path)
    try:
        for col in newer:
            con.execute(f"ALTER TABLE video_projects DROP COLUMN {col}")
        con.commit()
        remaining = {r[1] for r in con.execute("PRAGMA table_info(video_projects)")}
        assert not (set(newer) & remaining)
    finally:
        con.close()

    class _SqliteConfig(TestingConfig):
        SQLALCHEMY_DATABASE_URI = "sqlite:///" + db_path.replace("\\", "/")
        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "connect_args": {"check_same_thread": False},
        }

    create_app(_SqliteConfig)  # re-boot against the same file

    with sqlite_app.app_context():
        cols = {
            r[1]
            for r in db.session.execute(
                db.text("PRAGMA table_info(video_projects)")
            ).fetchall()
        }
    missing = [c for c in newer if c not in cols]
    assert not missing, f"columns not re-added: {missing}"
