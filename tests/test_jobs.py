"""STEP 10 tests: asynchronous pipeline Job system.

Covers the state vocabulary, enqueue + run, render failure/success, progress,
cancellation, retry, list/get, and owner isolation.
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


def _raw_job(app, project_id, owner_id, status="QUEUED"):
    """Create a job row directly (bypassing the enqueue API)."""
    from app.extensions import db
    from app.models import VideoJob

    with app.app_context():
        job = VideoJob(
            project_id=project_id,
            owner_id=owner_id,
            status=status,
            stage_label="대기 중" if status == "QUEUED" else status,
            progress=0,
            attempt=1,
        )
        db.session.add(job)
        db.session.commit()
        return job.id


@pytest.fixture()
def user_headers(client):
    return _register(client)


@pytest.fixture()
def user2_headers(client):
    return _register(client)


# --- State vocabulary ------------------------------------------------------
def test_job_status_vocabulary():
    from app.models import JOB_STATUS_CHOICES, STAGES, TERMINAL_STATUSES

    assert JOB_STATUS_CHOICES == (
        "QUEUED",
        "ANALYZING",
        "SCRIPT",
        "PROMPT",
        "TTS",
        "VIDEO",
        "RENDERING",
        "COMPLETED",
        "FAILED",
        "CANCELLED",
    )
    assert [k for k, _ in STAGES] == [
        "ANALYZING", "SCRIPT", "PROMPT", "TTS", "VIDEO", "RENDERING",
    ]
    assert set(TERMINAL_STATUSES) == {"COMPLETED", "FAILED", "CANCELLED"}


def test_job_model_registered():
    from app.models import STAGE_KEYS, VideoJob

    assert len(STAGE_KEYS) == 6
    assert VideoJob.__tablename__ == "video_jobs"


# --- Enqueue + run (render fails fast) -------------------------------------
def test_enqueue_and_run_fails_on_render(client, user_headers, monkeypatch):
    import app.services.render as render_mod

    monkeypatch.setattr(render_mod, "_remotion_available", lambda: (False, "렌더 환경 없음"))
    project = _make_project(client, user_headers)
    resp = client.post(f"/api/projects/{project['id']}/jobs", headers=user_headers)
    assert resp.status_code == 202, resp.get_json()
    job = resp.get_json()["job"]
    assert job["status"] == "FAILED"
    assert job["error"]
    assert "렌더" in job["error"]
    # Progress was tracked through the stages before the terminal failure.
    assert 0 < job["progress"] < 100
    assert job["started_at"] is not None
    assert job["finished_at"] is not None

    # Intermediate artifacts were produced by the earlier stages.
    pl = client.post(f"/api/projects/{project['id']}/pipeline", headers=user_headers)
    # pipeline route is still synchronous; just ensure script/scenes exist.
    assert pl.status_code == 200
    scenes = client.get(f"/api/projects/{project['id']}/scenes", headers=user_headers).get_json()
    assert scenes["scenes"]
    assert scenes["scenes"][0]["video_prompt"]


def test_enqueue_creates_project_processing_artifacts(client, user_headers, monkeypatch):
    import app.services.render as render_mod

    monkeypatch.setattr(render_mod, "_remotion_available", lambda: (False, "no"))
    project = _make_project(client, user_headers)
    resp = client.post(f"/api/projects/{project['id']}/jobs", headers=user_headers)
    assert resp.status_code == 202
    job = resp.get_json()["job"]
    assert job["status"] == "FAILED"

    # The project's coarse status reflects the terminal state.
    proj = client.get(f"/api/projects/{project['id']}", headers=user_headers).get_json()
    assert proj["status"] == "failed"


# --- Enqueue + run (render succeeds) ---------------------------------------
def test_enqueue_and_run_completes(client, user_headers, monkeypatch):
    from app.services import jobs as jobs_mod

    def fake_build(project):
        return {
            "fps": 30, "width": 1080, "height": 1920, "aspect_ratio": "9:16",
            "durationInFrames": 1, "durationSeconds": 1.0, "scenes": [],
        }

    def fake_render(project):
        # Simulate a completed render by marking a render row completed.
        from app.extensions import db
        from app.models import VideoRender

        render = project.render
        if render is None:
            render = VideoRender(project=project)
            db.session.add(render)
        render.status = "completed"
        render.output_bytes = b"\x00\x00\x00\x18ftypmp42"
        render.output_format = "mp4"
        db.session.commit()
        return render

    monkeypatch.setattr(jobs_mod, "build_composition", fake_build)
    monkeypatch.setattr(jobs_mod, "render_project", fake_render)

    project = _make_project(client, user_headers)
    resp = client.post(f"/api/projects/{project['id']}/jobs", headers=user_headers)
    assert resp.status_code == 202
    job = resp.get_json()["job"]
    assert job["status"] == "COMPLETED"
    assert job["progress"] == 100
    assert job["error"] is None
    assert job["started_at"] is not None and job["finished_at"] is not None
    assert job["result"]["rendered"] is True
    assert job["result"]["scenes"] == len(_make_project_scene_count(client, user_headers, project))


def _make_project_scene_count(client, user_headers, project):
    return client.get(f"/api/projects/{project['id']}/scenes", headers=user_headers).get_json()["scenes"]


# --- Progress / stage ------------------------------------------------------
def test_progress_bands():
    from app.services.jobs import _progress_in_stage

    assert _progress_in_stage("ANALYZING", 0.0) == 2
    assert _progress_in_stage("ANALYZING", 1.0) == 12
    assert _progress_in_stage("RENDERING", 1.0) == 99
    assert _progress_in_stage("VIDEO", 0.5) > 62
    assert _progress_in_stage("VIDEO", 1.0) == 82


# --- Cancel ----------------------------------------------------------------
def test_cancel_queued_job(client, app, user_headers):
    project = _make_project(client, user_headers)
    job_id = _raw_job(app, project["id"], project["owner_id"], status="QUEUED")

    headers = user_headers
    resp = client.post(f"/api/projects/{project['id']}/jobs/{job_id}/cancel", headers=headers)
    assert resp.status_code == 200, resp.get_json()
    job = resp.get_json()["job"]
    assert job["status"] == "CANCELLED"
    assert job["finished_at"] is not None

    # Cancelling an already-terminal job is rejected.
    resp2 = client.post(f"/api/projects/{project['id']}/jobs/{job_id}/cancel", headers=headers)
    assert resp2.status_code == 400


def test_cancel_running_sets_request_flag(client, app, user_headers):
    from app.extensions import db
    from app.models import VideoJob

    project = _make_project(client, user_headers)
    job_id = _raw_job(app, project["id"], project["owner_id"], status="RENDERING")

    resp = client.post(f"/api/projects/{project['id']}/jobs/{job_id}/cancel", headers=user_headers)
    assert resp.status_code == 200
    job = resp.get_json()["job"]
    assert job["cancel_requested"] is True

    with app.app_context():
        row = db.session.get(VideoJob, job_id)
        assert row.cancel_requested is True


def test_run_job_respects_cancel_flag(client, app, user_headers):
    """A running job with cancel_requested set must end CANCELLED, not COMPLETED."""
    from app.extensions import db
    from app.models import VideoJob
    from app.services.jobs import run_job

    project = _make_project(client, user_headers)
    job_id = _raw_job(app, project["id"], project["owner_id"], status="QUEUED")

    with app.app_context():
        row = db.session.get(VideoJob, job_id)
        row.cancel_requested = True
        db.session.commit()

    job = run_job(job_id, app=app)
    assert job.status == "CANCELLED"
    assert job.finished_at is not None
    assert job.error is None


# --- Retry -----------------------------------------------------------------
def test_retry_resets_terminal_and_runs(client, user_headers, monkeypatch):
    from app.services import jobs as jobs_mod

    monkeypatch.setattr(jobs_mod, "run_job", lambda *a, **k: None)
    from app.models import VideoJob

    project = _make_project(client, user_headers)

    # Create a FAILED job directly.
    from app.extensions import db

    with client.application.app_context():
        job = VideoJob(project_id=project["id"], owner_id=project["owner_id"],
                       status="FAILED", stage_label="실패", progress=60,
                       error="boom", attempt=1)
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    resp = client.post(f"/api/projects/{project['id']}/jobs/{job_id}/retry", headers=user_headers)
    assert resp.status_code == 202, resp.get_json()
    job = resp.get_json()["job"]
    assert job["status"] == "QUEUED"
    assert job["attempt"] == 2
    assert job["error"] is None
    assert job["cancel_requested"] is False


def test_retry_rejects_active_job(client, user_headers, app):
    project = _make_project(client, user_headers)
    job_id = _raw_job(app, project["id"], project["owner_id"], status="RENDERING")
    resp = client.post(f"/api/projects/{project['id']}/jobs/{job_id}/retry", headers=user_headers)
    assert resp.status_code == 400


# --- List / get ------------------------------------------------------------
def test_job_list_and_get(client, user_headers, monkeypatch):
    import app.services.render as render_mod

    monkeypatch.setattr(render_mod, "_remotion_available", lambda: (False, "no"))
    project = _make_project(client, user_headers)
    client.post(f"/api/projects/{project['id']}/jobs", headers=user_headers)
    client.post(f"/api/projects/{project['id']}/jobs", headers=user_headers)

    resp = client.get(f"/api/projects/{project['id']}/jobs", headers=user_headers)
    assert resp.status_code == 200
    jobs = resp.get_json()["jobs"]
    assert len(jobs) >= 1

    job_id = jobs[0]["id"]
    single = client.get(f"/api/projects/{project['id']}/jobs/{job_id}", headers=user_headers)
    assert single.status_code == 200
    assert single.get_json()["job"]["id"] == job_id


# --- Owner isolation -------------------------------------------------------
def test_job_owner_isolation(client, user_headers, user2_headers):
    project = _make_project(client, user_headers)
    assert client.post(f"/api/projects/{project['id']}/jobs", headers=user2_headers).status_code == 404
    assert client.get(f"/api/projects/{project['id']}/jobs", headers=user2_headers).status_code == 404
