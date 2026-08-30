"""STEP 8 tests: video provider adapter + per-scene AI video + DB storage."""

import base64
import io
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


def _run_pipeline(client, project, headers):
    resp = client.post(f"/api/projects/{project['id']}/pipeline", headers=headers)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def _open_apng(data):
    from PIL import Image

    im = Image.open(io.BytesIO(data))
    return im


@pytest.fixture()
def user_headers(client):
    return _register(client)


@pytest.fixture()
def user2_headers(client):
    return _register(client)


# --- Adapter structure -----------------------------------------------------
def test_video_adapter_registry():
    from app.video import get_video_adapter, list_video_adapters, video_adapter_classes
    from app.video.local_adapter import LocalAdapter
    from app.video.openai_adapter import OpenAIAdapter

    assert list_video_adapters() == ["local", "openai", "google", "custom"]
    assert video_adapter_classes["local"] is LocalAdapter
    assert video_adapter_classes["openai"] is OpenAIAdapter
    a = get_video_adapter("local")
    assert isinstance(a, LocalAdapter)
    with pytest.raises(ValueError):
        get_video_adapter("nope")


def test_local_adapter_produces_measurable_apng():
    from app.video import VideoSettings, get_video_adapter
    from app.video.apng import apng_info

    adapter = get_video_adapter("local")
    clip = adapter.synthesize("블랙홀의 비밀, 시네마틱", settings=VideoSettings(), duration_seconds=3.0)
    assert clip.video_format == "apng"
    assert clip.duration_seconds > 0
    assert clip.width > 0 and clip.height > 0
    info = apng_info(clip.video_bytes)
    assert abs(info["duration_seconds"] - clip.duration_seconds) < 0.01
    assert info["width"] == clip.width
    assert info["height"] == clip.height


def test_local_adapter_duration_matches_target():
    from app.video import VideoSettings, get_video_adapter

    adapter = get_video_adapter("local")
    for target in (3.0, 4.0, 30.0, 60.0, 90.0):
        clip = adapter.synthesize("프롬프트", settings=VideoSettings(fps=30), duration_seconds=target)
        assert abs(clip.duration_seconds - target) < 0.05, (target, clip.duration_seconds)


def test_local_adapter_scales_resolution():
    from app.video import VideoSettings, get_video_adapter

    adapter = get_video_adapter("local")
    clip_hd = adapter.synthesize("p", settings=VideoSettings(resolution="1920x1080"), duration_seconds=2.0)
    clip_v = adapter.synthesize("p", settings=VideoSettings(resolution="1080x1920"), duration_seconds=2.0)
    # Rendered to a small canvas, preserving portrait orientation.
    assert (clip_hd.width, clip_hd.height) == (96, 54)
    assert (clip_v.width, clip_v.height) == (54, 96)


def test_normalize_resolution():
    from app.video import normalize_resolution

    assert normalize_resolution("1920x1080") == "1920x1080"
    assert normalize_resolution("invalid") == ""
    assert normalize_resolution("0x10") == ""
    assert normalize_resolution("100x200") == "100x200"


# --- Per-scene generation via API ------------------------------------------
def test_generate_video_for_scenes(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)

    resp = client.post(f"/api/projects/{project['id']}/video", headers=user_headers)
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()
    assert data["project"]["video_provider"] == "local"
    assert data["scenes"]
    for s in data["scenes"]:
        vid = s["video"]
        assert vid is not None, s["scene_number"]
        assert vid["duration_seconds"] > 0, s["scene_number"]
        assert vid["has_video"] is True, s["scene_number"]
        assert vid["video_bytes_size"] > 0, s["scene_number"]
        assert vid["provider"] == "local"
        assert vid["resolution"] == "1920x1080"
        assert vid["aspect_ratio"] == "9:16"
        # Measured duration should match the scene length.
        assert abs(vid["duration_seconds"] - s["duration_seconds"]) < 0.05


# --- Settings (provider/model/api_url/api_key/resolution/fps/aspect_ratio) --
def test_video_settings_defaults(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.get(f"/api/projects/{project['id']}/video/settings", headers=user_headers)
    assert resp.status_code == 200
    s = resp.get_json()["settings"]
    for key in ("provider", "model", "api_url", "api_key", "resolution", "fps", "aspect_ratio"):
        assert key in s, key
    assert s["provider"] == "local"
    assert s["resolution"] == "1920x1080"
    assert s["aspect_ratio"] == "9:16"


def test_update_video_settings(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.put(
        f"/api/projects/{project['id']}/video/settings",
        headers=user_headers,
        json={
            "provider": "local",
            "model": "demo",
            "api_url": "https://demo.example.com/v1",
            "api_key": "sk-demo",
            "resolution": "1080x1920",
            "fps": 24,
            "aspect_ratio": "16:9",
        },
    )
    assert resp.status_code == 200, resp.get_json()
    s = resp.get_json()["settings"]
    assert s["provider"] == "local"
    assert s["model"] == "demo"
    assert s["api_url"] == "https://demo.example.com/v1"
    assert s["api_key"] == "sk-demo"
    assert s["resolution"] == "1080x1920"
    assert s["fps"] == 24
    assert s["aspect_ratio"] == "16:9"


def test_generation_uses_project_settings(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    client.put(
        f"/api/projects/{project['id']}/video/settings",
        headers=user_headers,
        json={"resolution": "1280x720", "fps": 30, "aspect_ratio": "16:9"},
    )
    data = client.post(f"/api/projects/{project['id']}/video", headers=user_headers).get_json()
    vid = data["scenes"][0]["video"]
    assert vid["resolution"] == "1280x720"
    assert vid["fps"] == 30
    assert vid["aspect_ratio"] == "16:9"


def test_fps_and_resolution_are_coerced(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.put(
        f"/api/projects/{project['id']}/video/settings",
        headers=user_headers,
        json={"fps": 120, "resolution": "not-a-res"},
    )
    assert resp.status_code == 200
    s = resp.get_json()["settings"]
    assert s["fps"] == 60.0
    assert s["resolution"] == "1920x1080"  # invalid -> default (unchanged)


def test_settings_accepts_video_prefixed_keys(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.put(
        f"/api/projects/{project['id']}/video/settings",
        headers=user_headers,
        json={"video_provider": "openai", "video_fps": 20, "video_resolution": "720x1280"},
    )
    assert resp.status_code == 200
    s = resp.get_json()["settings"]
    assert s["provider"] == "openai"
    assert s["fps"] == 20
    assert s["resolution"] == "720x1280"


# --- Video file serving ----------------------------------------------------
def test_serve_scene_video(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    data = client.post(f"/api/projects/{project['id']}/video", headers=user_headers).get_json()
    scene = data["scenes"][0]
    scene_id = scene["id"]

    resp = client.get(f"/api/projects/{project['id']}/scenes/{scene_id}/file", headers=user_headers)
    assert resp.status_code == 200
    assert resp.mimetype == "image/apng"
    im = _open_apng(resp.data)
    assert im.n_frames >= 1


def test_file_404_when_no_video(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    scene_id = client.get(f"/api/projects/{project['id']}/scenes", headers=user_headers).get_json()["scenes"][0]["id"]
    resp = client.get(f"/api/projects/{project['id']}/scenes/{scene_id}/file", headers=user_headers)
    assert resp.status_code == 404


# --- Owner isolation -------------------------------------------------------
def test_video_owner_isolation(client, user_headers, user2_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    assert client.post(f"/api/projects/{project['id']}/video", headers=user2_headers).status_code == 404
    assert client.get(f"/api/projects/{project['id']}/video", headers=user2_headers).status_code == 404
    assert client.put(
        f"/api/projects/{project['id']}/video/settings", headers=user2_headers, json={"fps": 30}
    ).status_code == 404


# --- Single-scene synthesis ------------------------------------------------
def test_synthesize_single_scene(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    data = client.post(f"/api/projects/{project['id']}/video", headers=user_headers).get_json()
    scene_id = data["scenes"][0]["id"]

    resp = client.post(
        f"/api/projects/{project['id']}/scenes/{scene_id}/video",
        headers=user_headers,
        json={"resolution": "640x360", "fps": 15},
    )
    assert resp.status_code == 200
    vid = resp.get_json()["video"]
    assert vid["resolution"] == "640x360"
    assert vid["fps"] == 15
    assert vid["duration_seconds"] > 0


def test_synthesize_single_scene_404_if_not_owned(client, user_headers, user2_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    data = client.post(f"/api/projects/{project['id']}/video", headers=user_headers).get_json()
    scene_id = data["scenes"][0]["id"]
    resp = client.post(
        f"/api/projects/{project['id']}/scenes/{scene_id}/video", headers=user2_headers, json={}
    )
    assert resp.status_code == 404


# --- OpenAI adapter request shape (mocked) ---------------------------------
def test_openai_adapter_builds_request(monkeypatch):
    import app.video.openai_adapter as mod
    from app.video import VideoSettings

    captured = {}

    def fake_post(url, json=None, headers=None, params=None, timeout=None, **kw):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        b64 = base64.b64encode(b"FAKEVIDEO").decode()

        class R:
            status_code = 200
            content = b'{"data":[{"b64_json":"' + b64.encode() + b'"}]}'

            def json(self):
                import json as _json
                return _json.loads(self.content)

        return R()

    monkeypatch.setattr(mod.requests, "post", fake_post)
    adapter = mod.OpenAIAdapter(api_key="sk-key", base_url="https://api.openai.com/v1")
    clip = adapter.synthesize("hello world", settings=VideoSettings(api_key="sk-key", model="sora-1"), duration_seconds=4.0)
    assert captured["headers"]["Authorization"] == "Bearer sk-key"
    assert captured["json"]["model"] == "sora-1"
    assert captured["json"]["prompt"] == "hello world"
    assert captured["json"]["size"] == "1920x1080"
    assert captured["url"].endswith("/videos/generations")
    assert clip.video_bytes == b"FAKEVIDEO"
    assert clip.video_format == "mp4"


def test_openai_adapter_requires_api_key():
    from app.video import VideoAdapterError, VideoSettings
    from app.video.openai_adapter import OpenAIAdapter

    adapter = OpenAIAdapter()
    with pytest.raises(VideoAdapterError):
        adapter.synthesize("hello", settings=VideoSettings())
