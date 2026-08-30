"""Localization / multi-language service (STEP 12).

Runs an independent per-language pipeline for a project:

    Master Story → Translation/Localization → Language Script → Language TTS
    → Language Subtitle → Remotion → Language MP4

Each :class:`ProjectLocale` has its own status/progress/error and is retryable
independently. Scene video is reused by default (``reuse_video=True``); when a
language opts into regeneration the locale produces its own scene clips.

Translation uses the default AI provider when configured; otherwise a
deterministic fallback keeps the platform usable offline.
"""

from __future__ import annotations

import os
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from flask import current_app

from ..ai import AIAdapterError, AIChatMessage, get_adapter
from ..extensions import db
from ..models import (
    AIProvider,
    DEFAULT_LANGUAGE,
    LOCALE_STATUS_CHOICES,
    LOCALE_TERMINAL_STATUSES,
    Language,
    LocaleRender,
    LocaleTTS,
    LocaleVideo,
    ProjectLocale,
    Scene,
    SceneLocale,
    VideoProject,
)
from ..tts import TTSAdapterError, TTSSettings, get_tts_adapter
from ..video import VideoAdapterError, VideoSettings, get_video_adapter
from .composition import build_locale_composition, split_caption_chunks
from .render import render_locale

MAX_WORKERS = max(1, int(os.getenv("LOCALE_MAX_WORKERS", "2")))
BLOCKING = os.getenv("LOCALE_BLOCKING", "0") == "1"

# Localization stages in order.
LOCALE_STAGES = (
    ("TRANSLATING", "번역/현지화"),
    ("TRANSLATED", "언어 스크립트"),
    ("TTS", "언어 TTS"),
    ("SUBTITLE", "언어 자막"),
    ("RENDERING", "Remotion 렌더"),
)

# Cumulative progress bands (start, end) per stage.
_LOCALE_PROGRESS = {
    "TRANSLATING": (2, 25),
    "TRANSLATED": (25, 40),
    "TTS": (40, 68),
    "SUBTITLE": (68, 80),
    "RENDERING": (80, 99),
}


def _blocking() -> bool:
    try:
        return bool(current_app.config.get("LOCALE_BLOCKING", BLOCKING))
    except RuntimeError:  # pragma: no cover - outside app context
        return BLOCKING


_executor: ThreadPoolExecutor | None = None


def _get_executor() -> ThreadPoolExecutor:
    global _executor
    if _executor is None:
        _executor = ThreadPoolExecutor(max_workers=MAX_WORKERS, thread_name_prefix="ai-locale")
    return _executor


class LocaleError(Exception):
    """Raised to fail a locale with a clean, user-facing reason."""


class LocaleCancelled(Exception):
    """Internal signal to abort a locale due to cancellation."""


# --- Language helpers -------------------------------------------------------
def supported_languages(active_only: bool = False) -> list[Language]:
    q = db.session.query(Language)
    if active_only:
        q = q.filter(Language.is_active.is_(True))
    return q.order_by(Language.id).all()


def language_by_code(code: str) -> Language | None:
    return db.session.query(Language).filter_by(code=code).first()


# --- Translation ------------------------------------------------------------
def _default_provider() -> AIProvider | None:
    p = db.session.query(AIProvider).filter_by(is_default=True).first()
    if p is None:
        p = db.session.query(AIProvider).filter_by(is_active=True).first()
    if p is not None and not p.is_active:
        return None
    return p


def _ai_translate(text: str, language: Language, provider: AIProvider) -> str | None:
    if not provider or not provider.api_key:
        return None
    model = provider.default_model.name if provider.default_model else ""
    try:
        adapter = get_adapter(
            provider.key, api_key=provider.api_key, base_url=provider.base_url, default_model=model
        )
        resp = adapter.generate(
            [
                AIChatMessage(
                    role="system",
                    content=(
                        "You are a professional video localizer. Translate the given narration "
                        f"into {language.native_name} ({language.locale}). Keep the tone, "
                        "length, and meaning. Output only the translated text."
                    ),
                ),
                AIChatMessage(role="user", content=text),
            ],
            model=model,
            temperature=0.4,
            max_tokens=1024,
        )
        out = (resp.text or "").strip()
        return out or None
    except AIAdapterError:
        return None


def _localize_text(text: str, language: Language) -> str:
    """Translate ``text`` into ``language`` (or deterministic fallback)."""
    text = (text or "").strip()
    if not text:
        return ""
    provider = _default_provider()
    if provider is not None:
        translated = _ai_translate(text, language, provider)
        if translated is not None:
            return translated
    # Deterministic fallback: keep the source for the default language, and
    # otherwise wrap it with the language marker so the localized output is
    # distinct and testable offline. Real translation needs an AI provider.
    if language.code == DEFAULT_LANGUAGE:
        return text
    return f"[{language.native_name}] {text}"


# --- Public API -------------------------------------------------------------
def ensure_locale(project: VideoProject, language_code: str, *, reuse_video: bool = True) -> ProjectLocale:
    """Return (creating if needed) the locale row for ``language_code``."""
    language_code = (language_code or "").strip().lower()
    language = language_by_code(language_code)
    if language is None:
        raise LocaleError(f"지원하지 않는 언어입니다: {language_code}")
    locale = _query_locale(project.id, language_code)
    if locale is None:
        tts = language.tts_defaults()
        locale = ProjectLocale(
            project=project,
            language_code=language_code,
            status="QUEUED",
            stage_label="대기 중",
            progress=0,
            detail="로케일 생성됨.",
            tts_provider=tts["provider"],
            tts_model=tts["model"],
            tts_voice=tts["voice"],
            tts_speed=tts["speed"],
            tts_pitch=tts["pitch"],
            reuse_video=reuse_video,
            attempt=1,
            cancel_requested=False,
        )
        db.session.add(locale)
        db.session.commit()
        db.session.refresh(locale)
    return locale


def enqueue_locale(
    project: VideoProject, language_code: str, *, reuse_video: bool = True, app=None
) -> ProjectLocale:
    """Create a QUEUED locale version and (unless blocking) submit it."""
    locale = ensure_locale(project, language_code, reuse_video=reuse_video)
    if locale.status not in ("QUEUED", "FAILED", "CANCELLED"):
        raise LocaleError("이미 실행 중이거나 완료된 로케일입니다.")

    locale.status = "QUEUED"
    locale.stage = ""
    locale.stage_label = "대기 중"
    locale.progress = 0
    locale.detail = "대기열에 추가되었습니다."
    locale.error = None
    locale.cancel_requested = False
    locale.started_at = None
    locale.finished_at = None
    db.session.commit()

    if _blocking():
        run_locale(project, language_code, app=app)
        db.session.refresh(locale)
        return locale

    app_obj = current_app._get_current_object() if app is None else app
    _get_executor().submit(_run_safe, app_obj, project.id, language_code)
    return locale


def retry_locale(project: VideoProject, locale: ProjectLocale, *, app=None) -> ProjectLocale:
    """Reset a terminal locale (FAILED/CANCELLED) and re-enqueue it."""
    if locale.status not in LOCALE_TERMINAL_STATUSES:
        raise LocaleError("진행 중인 로케일은 재시도할 수 없습니다.")
    if locale.project_id != project.id:
        raise LocaleError("로케일이 프로젝트와 일치하지 않습니다.")

    locale.status = "QUEUED"
    locale.stage = ""
    locale.stage_label = "대기 중"
    locale.progress = 0
    locale.detail = "재시도 요청: 대기열에 추가되었습니다."
    locale.error = None
    locale.cancel_requested = False
    locale.started_at = None
    locale.finished_at = None
    locale.attempt += 1
    db.session.commit()

    if _blocking():
        run_locale(project, locale.language_code, app=app)
        db.session.refresh(locale)
        return locale

    app_obj = current_app._get_current_object() if app is None else app
    _get_executor().submit(_run_safe, app_obj, project.id, locale.language_code)
    return locale


def request_locale_cancel(project: VideoProject, locale: ProjectLocale) -> ProjectLocale:
    """Request cancellation of a queued/running locale (no-op if terminal)."""
    if locale.project_id != project.id:
        raise LocaleError("로케일이 프로젝트와 일치하지 않습니다.")
    if locale.status in LOCALE_TERMINAL_STATUSES:
        raise LocaleError("이미 종료된 로케일입니다.")
    if locale.status == "QUEUED":
        locale.status = "CANCELLED"
        locale.finished_at = datetime.utcnow()
        locale.detail = "실행 전 취소되었습니다."
        locale.error = None
        db.session.commit()
        return locale
    locale.cancel_requested = True
    locale.detail = "취소 요청됨…"
    db.session.commit()
    return locale


# --- Worker -----------------------------------------------------------------
def _run_safe(app, project_id: int, language_code: str) -> None:
    try:
        run_locale_by_id(app, project_id, language_code)
    except Exception:  # noqa: BLE001
        try:
            with app.app_context():
                locale = _query_locale(project_id, language_code)
                if locale is not None and locale.status not in LOCALE_TERMINAL_STATUSES:
                    locale.status = "FAILED"
                    locale.error = traceback.format_exc()
                    locale.finished_at = datetime.utcnow()
                    db.session.commit()
        except Exception:  # noqa: BLE001
            pass


def run_locale_by_id(app, project_id: int, language_code: str) -> None:
    with app.app_context():
        project = db.session.get(VideoProject, project_id)
        if project is None:
            raise LocaleError("프로젝트를 찾을 수 없습니다.")
        run_locale(project, language_code)


def run_locale(project: VideoProject, language_code: str, *, app=None) -> ProjectLocale:
    """Run a locale's pipeline synchronously, updating the locale row."""
    app_obj = current_app._get_current_object() if app is None else app
    with app_obj.app_context():
        # Reload the project in THIS session so all objects stay bound to it.
        project = db.session.get(VideoProject, project.id)
        if project is None:
            raise LocaleError("프로젝트를 찾을 수 없습니다.")
        locale = _query_locale(project.id, language_code)
        if locale is None:
            raise LocaleError("로케일을 찾을 수 없습니다.")
        if locale.status == "CANCELLED":
            return locale
        if locale.status not in ("QUEUED",):
            return locale

        _sync_locale_project(project, locale)
        locale.status = "TRANSLATING"
        locale.started_at = datetime.utcnow()
        db.session.commit()

        cancelled = False
        try:
            for stage_key, _label in LOCALE_STAGES:
                if _is_cancelled(locale.id):
                    cancelled = True
                    break
                _begin_stage(locale, stage_key)
                _dispatch(stage_key, project, locale)
                _end_stage(locale, stage_key)

            if cancelled:
                _cancel_locale(locale)
            else:
                locale.status = "COMPLETED"
                locale.progress = 100
                locale.stage = ""
                locale.stage_label = "완료"
                locale.detail = "로케일 파이프라인이 완료되었습니다."
                locale.error = None
                locale.finished_at = datetime.utcnow()
                db.session.commit()
        except LocaleCancelled:
            _cancel_locale(locale)
        except LocaleError as exc:
            _fail_locale(locale, str(exc))
        except Exception:  # noqa: BLE001
            _fail_locale(locale, traceback.format_exc())

        db.session.refresh(locale)
        return locale


# --- Stage bookkeeping ------------------------------------------------------
def _begin_stage(locale: ProjectLocale, stage: str) -> None:
    locale.status = stage
    locale.stage = stage
    label = _stage_label(stage)
    locale.stage_label = label
    start, _end = _LOCALE_PROGRESS[stage]
    locale.progress = start
    locale.detail = f"{label} 단계 시작"
    db.session.commit()


def _end_stage(locale: ProjectLocale, stage: str) -> None:
    _start, end = _LOCALE_PROGRESS[stage]
    locale.progress = end
    locale.detail = f"{_stage_label(stage)} 단계 완료"
    db.session.commit()


def _update(locale: ProjectLocale, stage: str, fraction: float, detail: str | None = None) -> None:
    start, end = _LOCALE_PROGRESS.get(stage, (0, 100))
    fraction = max(0.0, min(1.0, fraction))
    locale.progress = int(round(start + (end - start) * fraction))
    if detail is not None:
        locale.detail = detail
    db.session.commit()


def _stage_label(key: str) -> str:
    for k, label in LOCALE_STAGES:
        if k == key:
            return label
    return key


def _fail_locale(locale: ProjectLocale, error: str) -> None:
    locale.status = "FAILED"
    locale.error = error
    locale.stage = locale.stage or ""
    locale.finished_at = datetime.utcnow()
    db.session.commit()


def _cancel_locale(locale: ProjectLocale) -> ProjectLocale:
    locale.status = "CANCELLED"
    locale.stage = locale.stage or ""
    locale.stage_label = "취소됨"
    locale.detail = "사용자에 의해 취소되었습니다."
    locale.error = None
    locale.finished_at = datetime.utcnow()
    db.session.commit()
    return locale


def _is_cancelled(locale_id: int) -> bool:
    fresh = db.session.get(ProjectLocale, locale_id)
    return fresh is not None and fresh.cancel_requested is True


def _query_locale(project_id: int, language_code: str) -> ProjectLocale | None:
    return (
        db.session.query(ProjectLocale)
        .filter_by(project_id=project_id, language_code=language_code.lower())
        .first()
    )


def _sync_locale_project(project: VideoProject, locale: ProjectLocale) -> None:
    """Sync locale TTS settings from the language row if the locale has none."""
    language = language_by_code(locale.language_code)
    if language is None:
        return
    if not locale.tts_provider or locale.tts_provider == "local":
        tts = language.tts_defaults()
        locale.tts_provider = tts["provider"]
        locale.tts_model = tts["model"]
        locale.tts_voice = tts["voice"]
        locale.tts_speed = tts["speed"]
        locale.tts_pitch = tts["pitch"]


# --- Stage dispatch ---------------------------------------------------------
def _dispatch(stage: str, project: VideoProject, locale: ProjectLocale) -> None:
    if stage == "TRANSLATING":
        _run_translate(project, locale)
    elif stage == "TRANSLATED":
        _run_script(project, locale)
    elif stage == "TTS":
        _run_tts(project, locale)
    elif stage == "SUBTITLE":
        _run_subtitle(project, locale)
    elif stage == "RENDERING":
        _run_rendering(project, locale)
    else:  # pragma: no cover - defence
        raise LocaleError(f"알 수 없는 단계: {stage}")


def _scene_locales_for(project: VideoProject, locale: ProjectLocale) -> list[SceneLocale]:
    """Return (creating if needed) the SceneLocale rows in scene number order."""
    rows = []
    for scene in sorted(project.scenes, key=lambda s: s.scene_number):
        row = (
            db.session.query(SceneLocale)
            .filter_by(scene_id=scene.id, language_code=locale.language_code)
            .first()
        )
        if row is None:
            row = SceneLocale(scene=scene, locale=locale, language_code=locale.language_code)
            db.session.add(row)
            db.session.flush()
        rows.append(row)
    return rows


def _run_translate(project: VideoProject, locale: ProjectLocale) -> None:
    language = language_by_code(locale.language_code) or Language(code=locale.language_code, name=locale.language_code, native_name=locale.language_code)
    scenes = sorted(project.scenes, key=lambda s: s.scene_number)
    if not scenes:
        raise LocaleError("번역할 Scene이 없습니다.")
    rows = _scene_locales_for(project, locale)
    total = len(scenes)
    for idx, (scene, row) in enumerate(zip(scenes, rows), start=1):
        if _is_cancelled(locale.id):
            raise LocaleCancelled()
        row.narration = _localize_text(scene.narration or "", language)
        db.session.commit()
        _update(locale, "TRANSLATING", idx / total, detail=f"Scene {scene.scene_number}/{total} 번역 완료")
    locale.translation_provider = "ai" if (_default_provider() is not None) else "template"
    db.session.commit()


def _run_script(project: VideoProject, locale: ProjectLocale) -> None:
    rows = sorted(locale.scenes, key=lambda r: (r.scene.scene_number if r.scene else 0))
    parts = [(r.narration or "") for r in rows if (r.narration or "").strip()]
    locale.script = " ".join(parts).strip()
    _update(locale, "TRANSLATED", 1.0, detail=f"언어 스크립트 생성 완료 ({len(parts)} 씬)")


def _run_tts(project: VideoProject, locale: ProjectLocale) -> None:
    rows = sorted(locale.scenes, key=lambda r: (r.scene.scene_number if r.scene else 0))
    total = len(rows)
    if not total:
        raise LocaleError("TTS 단계를 실행할 Scene이 없습니다.")
    tts_settings = TTSSettings(**locale.tts_settings())
    errors: list[str] = []
    for idx, row in enumerate(rows, start=1):
        if _is_cancelled(locale.id):
            raise LocaleCancelled()
        text = (row.narration or "").strip()
        if not text:
            _update(locale, "TTS", (idx - 1) / total, detail=f"Scene {row.scene.scene_number}: 내레이션 없음")
            continue
        try:
            adapter = get_tts_adapter(
                tts_settings.provider,
                api_key=_tts_api_key(tts_settings.provider, project),
                base_url=_tts_base_url(tts_settings.provider, project),
                default_voice=tts_settings.voice,
            )
            audio = adapter.synthesize(text, settings=tts_settings)
            tts = row.tts
            if tts is None:
                tts = LocaleTTS(scene_locale=row)
                db.session.add(tts)
            tts.provider = adapter.provider_key or tts_settings.provider
            tts.model = tts_settings.model or audio.model or ""
            tts.voice = audio.voice or tts_settings.voice or ""
            tts.language = tts_settings.language or locale.language_code
            tts.speed = tts_settings.speed
            tts.pitch = tts_settings.pitch
            tts.audio_format = audio.audio_format or "wav"
            tts.audio_bytes = audio.audio_bytes
            tts.duration_seconds = round(float(audio.duration_seconds or 0.0), 3)
            db.session.commit()
        except TTSAdapterError as exc:
            row.tts = _mark_locale_tts_error(row, str(exc), tts_settings)
            errors.append(f"Scene {row.scene.scene_number}: {exc}")
        _update(locale, "TTS", idx / total, detail=f"Scene {row.scene.scene_number}/{total} TTS 완료")
    _update(locale, "TTS", 1.0, detail=f"TTS 완료" + (f" (오류 {len(errors)}개)" if errors else ""))


def _run_subtitle(project: VideoProject, locale: ProjectLocale) -> None:
    rows = sorted(locale.scenes, key=lambda r: (r.scene.scene_number if r.scene else 0))
    fps = max(1, int(round(project.video_fps or 30)))
    srt_blocks: list[str] = []
    cursor = 0.0
    for idx, row in enumerate(rows, start=1):
        text = (row.narration or "").strip()
        audio_dur = float(row.tts.duration_seconds) if row.tts and row.tts.duration_seconds else 0.0
        scene_dur = float(row.scene.duration_seconds if row.scene else 1.0)
        if not text:
            row.subtitle = ""
            continue
        chunks = split_caption_chunks(text)
        if not chunks:
            row.subtitle = text
            continue
        # Leave a small lead-in, then distribute across the audible window.
        lead_in = min(0.35, max(0.0, audio_dur - 0.3)) if audio_dur > 0 else 0.0
        window = max(0.3, audio_dur - lead_in) if audio_dur > 0 else max(0.3, scene_dur)
        total_chars = sum(len(c) for c in chunks) or len(chunks)
        sub_lines = []
        start = cursor + lead_in
        for chunk in chunks:
            weight = len(chunk) / total_chars
            dur = max(0.4, window * weight)
            srt_blocks.append(f"{len(srt_blocks)+1}\n{_srt_time(start)} --> {_srt_time(start + dur)}\n{chunk}\n")
            sub_lines.append(chunk)
            start += dur
        row.subtitle = "\n".join(sub_lines)
        db.session.commit()
        cursor += max(scene_dur, (audio_dur + lead_in + 0.25) if audio_dur > 0 else scene_dur)
    locale.subtitle_content = "\n".join(srt_blocks).strip()
    _update(locale, "SUBTITLE", 1.0, detail=f"자막 생성 완료 ({len(rows)} 씬)")


def _run_rendering(project: VideoProject, locale: ProjectLocale) -> None:
    # Optionally regenerate per-scene locale video.
    if not locale.reuse_video:
        _regenerate_locale_video(project, locale)
    manifest = build_locale_composition(project, locale)
    _update(locale, "RENDERING", 0.2, detail=f"타임라인 생성 ({manifest.get('durationSeconds', 0):.1f}초)")
    render = render_locale(locale)
    if render.status == "failed":
        raise LocaleError(render.error or "로케일 렌더링에 실패했습니다.")
    _update(locale, "RENDERING", 1.0, detail="언어 MP4 렌더링 완료")


# --- Locale video regeneration ---------------------------------------------
def _regenerate_locale_video(project: VideoProject, locale: ProjectLocale) -> None:
    rows = sorted(locale.scenes, key=lambda r: (r.scene.scene_number if r.scene else 0))
    settings = VideoSettings(
        provider=project.video_provider or "local",
        model=project.video_model or "",
        api_url=project.video_api_url or "",
        api_key=project.video_api_key or "",
        resolution=project.video_resolution or "1920x1080",
        fps=project.video_fps or 30.0,
        aspect_ratio=project.video_aspect_ratio or project.aspect_ratio or "9:16",
    ).normalized()
    for idx, row in enumerate(rows, start=1):
        if _is_cancelled(locale.id):
            raise LocaleCancelled()
        scene = row.scene
        prompt = _locale_video_prompt(scene)
        if not prompt:
            continue
        try:
            adapter = get_video_adapter(
                settings.provider, api_key=settings.api_key, base_url=settings.api_url
            )
            clip = adapter.synthesize(prompt, settings=settings, duration_seconds=scene.duration_seconds)
            video = row.video
            if video is None:
                video = LocaleVideo(scene_locale=row)
                db.session.add(video)
            video.provider = settings.provider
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
        except VideoAdapterError as exc:
            row.video = _mark_locale_video_error(row, str(exc), settings)
        _update(locale, "RENDERING", (idx / len(rows)) * 0.5, detail=f"Scene {scene.scene_number}/{len(rows)} 비디오 재생성")


def _locale_video_prompt(scene: Scene) -> str:
    vp = scene.video_prompt or {}
    keys = ("subject", "environment", "action", "transformation", "motion",
            "camera", "lighting", "material", "final_state", "consistency")
    parts = [f"{k}: {vp[k]}" for k in keys if vp.get(k)]
    if parts:
        return "; ".join(parts)
    return (scene.visual or scene.narration or "").strip()


# --- TTS / video credential helpers ----------------------------------------
def _tts_api_key(provider: str, project: VideoProject) -> str:
    if provider == "local":
        return ""
    p = db.session.query(AIProvider).filter_by(key=provider).first()
    return p.api_key if p else ""


def _tts_base_url(provider: str, project: VideoProject) -> str:
    if provider == "local":
        return ""
    p = db.session.query(AIProvider).filter_by(key=provider).first()
    return p.base_url if p else ""


def _mark_locale_tts_error(row: SceneLocale, error: str, settings: TTSSettings) -> LocaleTTS:
    tts = row.tts
    if tts is None:
        tts = LocaleTTS(scene_locale=row, duration_seconds=0.0)
        db.session.add(tts)
    tts.provider = settings.provider or "local"
    tts.language = settings.language or row.language_code
    tts.duration_seconds = 0.0
    tts.model = f"error: {error}"
    db.session.commit()
    return tts


def _mark_locale_video_error(row: SceneLocale, error: str, settings: VideoSettings) -> LocaleVideo:
    video = row.video
    if video is None:
        video = LocaleVideo(scene_locale=row, duration_seconds=0.0)
        db.session.add(video)
    video.provider = settings.provider or "local"
    video.status = "failed"
    video.error = str(error)
    video.duration_seconds = 0.0
    db.session.commit()
    return video


def _srt_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    ms = int(round((seconds - int(seconds)) * 1000))
    s = int(seconds)
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def locale_payload(project: VideoProject, locale: ProjectLocale) -> dict:
    return {
        "locale": locale.to_dict(include_render=True),
        "scenes": [s.to_dict(include_assets=True) for s in sorted(locale.scenes, key=lambda r: (r.scene.scene_number if r.scene else 0))],
    }
