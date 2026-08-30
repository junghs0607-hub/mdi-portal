"""STEP 7 tests: TTS provider adapter + per-scene generation + actual audio length."""

import io
import uuid
import wave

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


def _read_wav_duration(data):
    with wave.open(io.BytesIO(data), "rb") as w:
        return w.getnframes() / w.getframerate()


@pytest.fixture()
def user_headers(client):
    return _register(client)


@pytest.fixture()
def user2_headers(client):
    return _register(client)


# --- Adapter structure -----------------------------------------------------
def test_tts_adapter_registry():
    from app.tts import get_tts_adapter, list_tts_adapters, tts_adapter_classes
    from app.tts.local_adapter import LocalAdapter
    from app.tts.openai_adapter import OpenAIAdapter

    assert list_tts_adapters() == ["local", "openai", "google", "custom"]
    assert tts_adapter_classes["local"] is LocalAdapter
    assert tts_adapter_classes["openai"] is OpenAIAdapter
    a = get_tts_adapter("openai", api_key="x")
    assert isinstance(a, OpenAIAdapter)
    with pytest.raises(ValueError):
        get_tts_adapter("nope")


def test_local_adapter_produces_measurable_wav():
    from app.tts import TTSSettings, get_tts_adapter
    from app.tts.audio import measure_audio

    adapter = get_tts_adapter("local")
    audio = adapter.synthesize("안녕하세요. 여러분.", settings=TTSSettings(speed=1.0, pitch=1.0))
    assert audio.audio_format == "wav"
    assert audio.duration_seconds > 0.5
    # The stored duration must match the real WAV header length.
    assert abs(measure_audio(audio.audio_bytes, "wav") - audio.duration_seconds) < 0.01


def test_local_adapter_speed_shortens_duration():
    from app.tts import TTSSettings, get_tts_adapter

    adapter = get_tts_adapter("local")
    slow = adapter.synthesize("긴 문장을 읽는 테스트입니다", settings=TTSSettings(speed=0.5, pitch=1.0))
    fast = adapter.synthesize("긴 문장을 읽는 테스트입니다", settings=TTSSettings(speed=2.0, pitch=1.0))
    assert fast.duration_seconds < slow.duration_seconds


# --- Per-scene generation via API ------------------------------------------
def test_generate_tts_for_scenes(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)

    resp = client.post(f"/api/projects/{project['id']}/tts", headers=user_headers)
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()
    assert data["project"]["tts_provider"] == "local"
    assert data["scenes"]
    for s in data["scenes"]:
        tts = s["tts"]
        assert tts is not None, s["scene_number"]
        assert tts["duration_seconds"] > 0, s["scene_number"]
        assert tts["has_audio"] is True
        assert tts["audio_bytes_size"] > 0
        assert tts["provider"] == "local"
        assert tts["language"] == "ko"
        assert tts["speed"] > 0
        assert tts["pitch"] > 0


# --- Settings (provider/model/voice/language/speed/pitch) ------------------
def test_tts_settings_defaults(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.get(f"/api/projects/{project['id']}/tts/settings", headers=user_headers)
    assert resp.status_code == 200
    s = resp.get_json()["settings"]
    for key in ("provider", "model", "voice", "language", "speed", "pitch"):
        assert key in s, key
    assert s["provider"] == "local"
    assert s["language"] == "ko"


def test_update_tts_settings(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.put(
        f"/api/projects/{project['id']}/tts/settings",
        headers=user_headers,
        json={"provider": "local", "voice": "cheerful", "speed": 1.2, "pitch": 0.9, "language": "en"},
    )
    assert resp.status_code == 200
    s = resp.get_json()["settings"]
    assert s["voice"] == "cheerful"
    assert s["speed"] == 1.2
    assert s["pitch"] == 0.9
    assert s["language"] == "en"


def test_generation_uses_project_settings(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    # Set a custom voice/language, then generate.
    client.put(
        f"/api/projects/{project['id']}/tts/settings",
        headers=user_headers,
        json={"voice": "anna", "language": "en", "speed": 1.5},
    )
    data = client.post(f"/api/projects/{project['id']}/tts", headers=user_headers).get_json()
    tts = data["scenes"][0]["tts"]
    assert tts["voice"] == "anna"
    assert tts["language"] == "en"
    assert tts["speed"] == 1.5


# --- Audio serving ---------------------------------------------------------
def test_serve_scene_audio(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    data = client.post(f"/api/projects/{project['id']}/tts", headers=user_headers).get_json()
    scene = data["scenes"][0]
    scene_id = scene["id"]

    resp = client.get(f"/api/projects/{project['id']}/scenes/{scene_id}/audio", headers=user_headers)
    assert resp.status_code == 200
    assert resp.mimetype == "audio/wav"
    assert _read_wav_duration(resp.data) > 0


# --- Owner isolation -------------------------------------------------------
def test_tts_owner_isolation(client, user_headers, user2_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    # user2 cannot generate/read TTS on user1's project.
    assert client.post(f"/api/projects/{project['id']}/tts", headers=user2_headers).status_code == 404
    assert client.get(f"/api/projects/{project['id']}/tts", headers=user2_headers).status_code == 404
    assert client.put(
        f"/api/projects/{project['id']}/tts/settings", headers=user2_headers, json={"speed": 2}
    ).status_code == 404


# --- Single-scene synthesis route ------------------------------------------
def test_synthesize_single_scene(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    data = client.post(f"/api/projects/{project['id']}/tts", headers=user_headers).get_json()
    scene_id = data["scenes"][0]["id"]

    resp = client.post(
        f"/api/projects/{project['id']}/scenes/{scene_id}/tts",
        headers=user_headers,
        json={"voice": "solo", "speed": 1.1},
    )
    assert resp.status_code == 200
    tts = resp.get_json()["tts"]
    assert tts["voice"] == "solo"
    assert tts["speed"] == 1.1
    assert tts["duration_seconds"] > 0


def test_synthesize_single_scene_404_if_not_owned(client, user_headers, user2_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    data = client.post(f"/api/projects/{project['id']}/tts", headers=user_headers).get_json()
    scene_id = data["scenes"][0]["id"]
    resp = client.post(
        f"/api/projects/{project['id']}/scenes/{scene_id}/tts", headers=user2_headers, json={}
    )
    assert resp.status_code == 404


def test_audio_404_when_no_tts(client, user_headers):
    project = _make_project(client, user_headers)
    _run_pipeline(client, project, user_headers)
    scene_id = client.get(f"/api/projects/{project['id']}/scenes", headers=user_headers).get_json()["scenes"][0]["id"]
    resp = client.get(f"/api/projects/{project['id']}/scenes/{scene_id}/audio", headers=user_headers)
    assert resp.status_code == 404


# --- Settings clamping -----------------------------------------------------
def test_settings_clamp_speed_pitch(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.put(
        f"/api/projects/{project['id']}/tts/settings",
        headers=user_headers,
        json={"speed": 10, "pitch": 0},
    )
    assert resp.status_code == 200
    s = resp.get_json()["settings"]
    assert s["speed"] == 3.0
    assert s["pitch"] == 0.25


def test_settings_accepts_tts_prefixed_keys(client, user_headers):
    project = _make_project(client, user_headers)
    resp = client.put(
        f"/api/projects/{project['id']}/tts/settings",
        headers=user_headers,
        json={"tts_voice": "aria", "tts_speed": 1.4},
    )
    assert resp.status_code == 200
    s = resp.get_json()["settings"]
    assert s["voice"] == "aria"
    assert s["speed"] == 1.4


# --- OpenAI adapter request shape (mocked) ---------------------------------
def test_openai_adapter_builds_request(monkeypatch):
    import app.tts.openai_adapter as mod
    from app.tts import TTSSettings

    captured = {}

    def fake_post(url, json=None, headers=None, timeout=None, **kw):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        class R:
            status_code = 200
            content = b"RIFF"  # placeholder; duration handled separately
        return R()

    monkeypatch.setattr(mod.requests, "post", fake_post)
    adapter = mod.OpenAIAdapter(api_key="sk-key", base_url="https://api.openai.com/v1", default_voice="nova")
    with pytest.raises(Exception):
        # We only assert the request shape; duration parsing of bad bytes raises.
        adapter.synthesize("hello", settings=TTSSettings(provider="openai", model="tts-1", voice="nova", speed=1.0, pitch=1.0))
    assert captured["headers"]["Authorization"] == "Bearer sk-key"
    assert captured["json"]["model"] == "tts-1"
    assert captured["json"]["voice"] == "nova"
    assert captured["json"]["input"] == "hello"
    assert captured["url"].endswith("/audio/speech")
