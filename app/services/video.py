"""Video service: generate per-scene AI video and store the actual clip.

Each scene's structured ``video_prompt`` is turned into a prompt string and
synthesized through the chosen video provider adapter. Settings
(provider/model/api_url/api_key/resolution/fps/aspect_ratio) come from the
project defaults, possibly overridden per request. The *measured* duration of
the produced clip is stored in ``SceneVideo.duration_seconds``.
"""

from __future__ import annotations

from ..extensions import db
from ..models import (
    AIProvider,
    Scene,
    SceneVideo,
    VIDEO_PROMPT_KEYS,
    VideoProject,
)
from ..video import (
    DEFAULT_ASPECT_RATIO,
    DEFAULT_FPS,
    DEFAULT_RESOLUTION,
    VideoAdapterError,
    VideoSettings,
    get_video_adapter,
)

# Project-level video default columns.
VIDEO_PROJECT_FIELDS = (
    "video_provider", "video_model", "video_api_url", "video_api_key",
    "video_resolution", "video_fps", "video_aspect_ratio",
)

# Map short API keys (as used in /video/settings and generation body) to the
# project storage columns. Accepts both short and "video_" prefixed keys.
SHORT_TO_COLUMN = {
    "provider": "video_provider",
    "model": "video_model",
    "api_url": "video_api_url",
    "api_key": "video_api_key",
    "resolution": "video_resolution",
    "fps": "video_fps",
    "aspect_ratio": "video_aspect_ratio",
}
COLUMN_TO_SHORT = {v: k for k, v in SHORT_TO_COLUMN.items()}

# Allowed short keys for a generation request / settings update.
SETTING_KEYS = set(SHORT_TO_COLUMN.keys())


def video_default_settings(project: VideoProject) -> VideoSettings:
    """Build the project's video defaults as a ""VideoSettings``."""
    return VideoSettings(
        provider=project.video_provider or "local",
        model=project.video_model or "",
        api_url=project.video_api_url or "",
        api_key=project.video_api_key or "",
        resolution=project.video_resolution or DEFAULT_RESOLUTION,
        fps=project.video_fps or DEFAULT_FPS,
        aspect_ratio=project.video_aspect_ratio or project.aspect_ratio or DEFAULT_ASPECT_RATIO,
    )


def _props_to_settings(project: VideoProject, props: dict | None) -> VideoSettings:
    base = video_default_settings(project)
    props = props or {}
    settings = VideoSettings(
        provider=props.get("provider") or base.provider,
        model=props.get("model", base.model),
        api_url=props.get("api_url", base.api_url),
        api_key=props.get("api_key", base.api_key),
        resolution=props.get("resolution", base.resolution),
        fps=float(props.get("fps", base.fps)),
        aspect_ratio=props.get("aspect_ratio", base.aspect_ratio),
    )
    return settings.normalized()


def _resolve_creds(settings: VideoSettings, project: VideoProject):
    """Return (provider_key, api_key, base_url) with fallback to global provider."""
    key = (settings.provider or "local").lower()
    if key not in ("local", "openai", "google", "custom"):
        key = "local"
    api_key = settings.api_key or ""
    api_url = settings.api_url or ""

    if key != "local" and not api_key:
        provider = db.session.query(AIProvider).filter_by(key=key).first()
        if provider is not None:
            api_key = api_key or provider.api_key or ""
            api_url = api_url or provider.base_url or ""
    if key != "local" and not api_key:
        key = "local"
    return key, api_key, api_url


def _compose_prompt(scene: Scene) -> str:
    """Turn the scene's structured video_prompt into a provider-friendly string."""
    vp = scene.video_prompt or {}
    parts = [f"{k}: {vp[k]}" for k in VIDEO_PROMPT_KEYS if vp.get(k)]
    if parts:
        return "; ".join(parts)
    return (scene.visual or scene.narration or "").strip()


def synthesize_scene_video(project: VideoProject, scene: Scene, props: dict | None = None) -> SceneVideo:
    """Generate a video for one scene and persist the result."""
    settings = _props_to_settings(project, props)
    prompt = _compose_prompt(scene)
    if not prompt:
        raise VideoAdapterError(f"Scene {scene.scene_number}의 프롬프트가 비어 있습니다.")

    key, api_key, api_url = _resolve_creds(settings, project)
    settings.provider = key
    settings.api_key = api_key
    settings.api_url = api_url
    adapter = get_video_adapter(key, api_key=api_key, base_url=api_url)
    clip = adapter.synthesize(prompt, settings=settings, duration_seconds=scene.duration_seconds)

    video = scene.video
    if video is None:
        video = SceneVideo(scene=scene)
        db.session.add(video)
    video.provider = key
    video.model = settings.model or clip.model or ""
    video.api_url = settings.api_url or ""
    video.resolution = settings.resolution
    video.fps = settings.fps
    video.aspect_ratio = settings.aspect_ratio
    video.video_format = clip.video_format or "mp4"
    video.video_bytes = clip.video_bytes
    video.duration_seconds = round(float(clip.duration_seconds or 0.0), 3)
    video.width = clip.width
    video.height = clip.height
    video.prompt_text = prompt
    video.status = "completed"
    video.error = None
    db.session.commit()
    return video


def generate_project_videos(project: VideoProject, props: dict | None = None) -> list[SceneVideo]:
    """Generate a video for every scene with a prompt.

    Scenes that fail are recorded with ``status='failed'`` and the error text so
    the UI can surface the problem without aborting the whole run.
    """
    results = []
    for scene in sorted(project.scenes, key=lambda s: s.scene_number):
        if not _compose_prompt(scene):
            continue
        try:
            results.append(synthesize_scene_video(project, scene, props))
        except VideoAdapterError as exc:
            video = scene.video
            if video is None:
                video = SceneVideo(scene=scene, duration_seconds=0.0)
                db.session.add(video)
            video.provider = (props or {}).get("provider", project.video_provider or "local")
            video.status = "failed"
            video.error = str(exc)
            video.duration_seconds = 0.0
            db.session.commit()
    return results


def _mark_video_error(scene: Scene, error: str) -> SceneVideo:
    """Record a per-scene video failure on the scene row (non-fatal)."""
    video = scene.video
    if video is None:
        video = SceneVideo(scene=scene, duration_seconds=0.0)
        db.session.add(video)
    video.provider = scene.project.video_provider if scene.project else "local"
    video.status = "failed"
    video.error = str(error)
    video.duration_seconds = 0.0
    db.session.commit()
    return video


def _settings_to_columns(data: dict) -> dict:
    """Turn request settings (short or 'video_' keys) into (column, value) map."""
    out = {}
    for short, col in SHORT_TO_COLUMN.items():
        if short in data:
            out[col] = data[short]
    for col in VIDEO_PROJECT_FIELDS:
        if col in data:
            out[col] = data[col]
    return out


def _props_from_payload(payload: dict) -> dict:
    return {k: v for k, v in (payload or {}).items() if k in SETTING_KEYS}


def settings_response(project: VideoProject, include_key: bool = True) -> dict:
    """Return the project's video settings with short keys."""
    key = project.video_api_key or ""
    if not include_key:
        key = _mask_key(key)
    return {
        "provider": project.video_provider or "local",
        "model": project.video_model or "",
        "api_url": project.video_api_url or "",
        "api_key": key,
        "has_api_key": bool(project.video_api_key),
        "resolution": project.video_resolution or DEFAULT_RESOLUTION,
        "fps": project.video_fps or DEFAULT_FPS,
        "aspect_ratio": project.video_aspect_ratio or project.aspect_ratio or DEFAULT_ASPECT_RATIO,
    }


def _mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "•" * len(key)
    return f"{key[:4]}••••{key[-4:]}"


def video_payload(project: VideoProject) -> dict:
    """Return project video settings + per-scene results for the API."""
    scenes = []
    for scene in sorted(project.scenes, key=lambda s: s.scene_number):
        item = scene.to_dict()
        item["video"] = scene.video.to_dict() if scene.video else None
        scenes.append(item)
    return {
        "project": project.to_dict(),
        "settings": settings_response(project),
        "scenes": scenes,
    }
