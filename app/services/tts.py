"""TTS service: generate per-scene speech and store the actual audio length.

Each scene's narration is synthesized through a TTS provider adapter. Settings
(provider/model/voice/language/speed/pitch) come from the project defaults,
possibly overridden per request. The *measured* duration of the produced audio
is stored in ``SceneTTS.duration_seconds``.
"""
from __future__ import annotations

from ..extensions import db
from ..models import AIProvider, Scene, SceneTTS, VideoProject
from ..tts import (
    TTSSettings,
    TTSAdapterError,
    get_tts_adapter,
)


def tts_default_settings(project: VideoProject) -> TTSSettings:
    return TTSSettings(
        provider=project.tts_provider or "local",
        model=project.tts_model or "",
        voice=project.tts_voice or "",
        language=project.tts_language or "ko",
        speed=project.tts_speed or 1.0,
        pitch=project.tts_pitch or 1.0,
    )


def _props_to_settings(project: VideoProject, props: dict | None) -> TTSSettings:
    """Build settings from request props, falling back to project defaults."""
    base = tts_default_settings(project)
    props = props or {}
    settings = TTSSettings(
        provider=(props.get("provider") or base.provider or "local"),
        model=props.get("model", base.model),
        voice=props.get("voice", base.voice),
        language=props.get("language", base.language),
        speed=float(props.get("speed", base.speed)),
        pitch=float(props.get("pitch", base.pitch)),
    )
    return settings.normalized()


def _adapter_key_and_creds(provider_key: str, project: VideoProject):
    """Return (adapter_key, api_key, base_url, default_voice).

    Looks up a configured AIProvider matching the TTS provider key so API keys
    set in Settings are reused. Falls back to 'local' (no creds).
    """
    key = (provider_key or "local").lower()
    if key == "local" or key not in ("openai", "google", "anthropic", "custom"):
        return "local", "", "", ""
    provider = db.session.query(AIProvider).filter_by(key=key).first()
    if provider is None or not provider.api_key:
        return "local", "", "", ""
    return key, provider.api_key, provider.base_url, (provider.default_model.name if provider.default_model else "")


def synthesize_scene(
    project: VideoProject,
    scene: Scene,
    props: dict | None = None,
) -> SceneTTS:
    """Synthesize narration for one scene and store the result."""
    settings = _props_to_settings(project, props)
    text = (scene.narration or "").strip()
    if not text:
        raise TTSAdapterError(f"Scene {scene.scene_number}의 내레이션이 비어 있습니다.")

    adapter_key, api_key, base_url, default_voice = _adapter_key_and_creds(settings.provider, project)
    settings.provider = adapter_key
    adapter = get_tts_adapter(
        adapter_key, api_key=api_key, base_url=base_url, default_voice=default_voice
    )

    audio = adapter.synthesize(text, settings=settings)

    tts = scene.tts
    if tts is None:
        tts = SceneTTS(scene=scene)
        db.session.add(tts)
    tts.provider = adapter_key
    tts.model = settings.model or audio.model or ""
    tts.voice = audio.voice or settings.voice or ""
    tts.language = settings.language or "ko"
    tts.speed = settings.speed
    tts.pitch = settings.pitch
    tts.audio_format = audio.audio_format or "wav"
    tts.audio_bytes = audio.audio_bytes
    tts.duration_seconds = round(float(audio.duration_seconds or 0.0), 3)
    db.session.commit()
    return tts


def generate_project_tts(project: VideoProject, props: dict | None = None) -> list[SceneTTS]:
    """Synthesize TTS for every scene that has narration (ordered by number).

    Scenes whose synthesis fails are recorded on the scene's TTS row with a zero
    duration so the UI can surface the error without aborting the whole run.
    """
    results = []
    for scene in sorted(project.scenes, key=lambda s: s.scene_number):
        if not (scene.narration or "").strip():
            continue
        try:
            results.append(synthesize_scene(project, scene, props))
        except TTSAdapterError as exc:
            tts = scene.tts
            if tts is None:
                tts = SceneTTS(scene=scene, duration_seconds=0.0)
                db.session.add(tts)
            tts.provider = (props or {}).get("provider", project.tts_provider or "local")
            tts.duration_seconds = 0.0
            # Surface the error in the model field (transient, not persisted as audio).
            tts.model = f"error: {exc}"
            db.session.commit()
    return results


def _mark_tts_error(scene: Scene, error: str) -> SceneTTS:
    """Record a per-scene TTS failure on the scene row (non-fatal)."""
    tts = scene.tts
    if tts is None:
        tts = SceneTTS(scene=scene, duration_seconds=0.0)
        db.session.add(tts)
    tts.provider = scene.project.tts_provider if scene.project else "local"
    tts.duration_seconds = 0.0
    tts.model = f"error: {error}"
    db.session.commit()
    return tts


def tts_payload(project: VideoProject) -> dict:
    """Return project TTS settings + per-scene results for the API."""
    scenes = []
    for scene in sorted(project.scenes, key=lambda s: s.scene_number):
        item = scene.to_dict()
        item["tts"] = scene.tts.to_dict() if scene.tts else None
        scenes.append(item)
    return {
        "project": project.to_dict(),
        "settings": tts_default_settings(project).normalized().__dict__.copy(),
        "scenes": scenes,
    }
