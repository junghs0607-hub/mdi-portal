"""Composition / timeline builder (STEP 9 — Remotion).

Builds a Remotion-ready timeline from a project's scenes, automatically
**synchronising each scene's display duration with its TTS audio timing** and
producing per-scene subtitle (caption) timing.

The returned manifest is JSON that the Remotion project (``remotion/``) renders
into a final MP4. Duration is expressed in frames so scene and audio stay in
lockstep with the same ``fps``.
"""

from __future__ import annotations

import math
import re

from ..models import Scene, SceneTTS, SceneVideo, VideoProject
from ..video import DEFAULT_RESOLUTION, normalize_resolution, resolution_to_wh

# Breathing gaps around each scene's narration so captions don't get clipped.
DEFAULT_LEAD_IN = 0.35   # seconds of silence before narration
DEFAULT_LEAD_OUT = 0.25  # seconds of silence after narration
MIN_CAPTION_FRAMES = 4
MAX_CAPTION_CHARS = 28

# Canonical resolutions for common aspect ratios, used when the project still
# carries the generic default resolution.
_ASPECT_CANON = {
    "9:16": "1080x1920",
    "16:9": "1920x1080",
    "1:1": "1080x1080",
    "4:5": "1080x1350",
    "5:4": "1350x1080",
    "4:3": "1440x1080",
    "3:4": "1080x1440",
    "21:9": "2520x1080",
}


def _composition_resolution(project: VideoProject) -> str:
    """Resolution for the final frame: honour the configured one, otherwise
    fall back to a canonical resolution matching the project's aspect ratio."""
    res = normalize_resolution(project.video_resolution)
    if not res:
        return _ASPECT_CANON.get(project.aspect_ratio or "9:16", DEFAULT_RESOLUTION)
    # Generic default (1920x1080) with a portrait aspect -> orient correctly.
    if res == DEFAULT_RESOLUTION and (project.aspect_ratio or project.video_aspect_ratio):
        return _ASPECT_CANON.get(project.aspect_ratio or project.video_aspect_ratio, res)
    return res

# Sentence / clause delimiters for subtitle chunking.
_SENTENCE_END = "。．.!?！？…"
_CLAUSE_SPLIT = re.compile(r"([,.、，;；:：\s]+)")


def _scene_audio_duration(scene: Scene) -> float:
    """Return the actual timed audio length for a scene (TTS or fallback)."""
    tts: SceneTTS | None = scene.tts
    if tts is not None and tts.audio_bytes and float(tts.duration_seconds or 0) > 0:
        return float(tts.duration_seconds)
    # No generated audio yet: fall back to the scene duration (narration estimate).
    return float(scene.duration_seconds or 0)


def _scene_video_info(scene: Scene) -> dict:
    vid: SceneVideo | None = scene.video
    if vid is None or not vid.video_bytes:
        return {"has_video": False, "duration_seconds": float(scene.duration_seconds or 0)}
    return {"has_video": True, "duration_seconds": float(vid.duration_seconds or scene.duration_seconds or 0)}


def split_caption_chunks(text: str, max_chars: int = MAX_CAPTION_CHARS) -> list[str]:
    """Split narration into short subtitle chunks (sentence/word aware)."""
    text = (text or "").strip()
    if not text:
        return []

    # First break on hard sentence endings.
    hard = []
    buf = ""
    for ch in text:
        buf += ch
        if ch in _SENTENCE_END:
            hard.append(buf.strip())
            buf = ""
    if buf.strip():
        hard.append(buf.strip())

    chunks = []
    for sentence in hard:
        if not sentence:
            continue
        if len(sentence) <= max_chars:
            chunks.append(sentence)
            continue
        # Break a long sentence into clause/word chunks.
        pieces = [p for p in _CLAUSE_SPLIT.split(sentence) if p and p.strip()]
        current = ""
        for piece in pieces:
            candidate = current + piece
            if len(candidate.strip()) <= max_chars or not current.strip():
                current = candidate
            else:
                chunks.append(current.strip())
                current = piece
        if current.strip():
            chunks.append(current.strip())

    return [c for c in chunks if c]


def build_captions(scene: Scene, audio_duration: float, fps: int, lead_in: float) -> list[dict]:
    """Distribute the narration across the audible window as timed captions."""
    text = (scene.narration or "").strip()
    if not text:
        return []

    chunks = split_caption_chunks(text)
    if not chunks:
        return []

    if audio_duration <= 0:
        frames = max(1, int(round((scene.duration_seconds or 1.0) * fps)))
        return [{"from": 0, "durationInFrames": frames, "text": text}]

    audible = max(0.3, audio_duration - lead_in)
    total_chars = sum(len(c) for c in chunks) or len(chunks)

    captions = []
    start = lead_in
    for chunk in chunks:
        weight = len(chunk) / total_chars if total_chars else 1.0 / len(chunks)
        dur = audible * weight
        from_frame = int(round(start * fps))
        dur_frames = max(MIN_CAPTION_FRAMES, int(round(dur * fps)))
        captions.append({"from": from_frame, "durationInFrames": dur_frames, "text": chunk})
        start += dur
    return captions


def build_composition(project: VideoProject) -> dict:
    """Build the full Remotion timeline manifest for a project.

    Each scene's display duration is synced to its TTS audio timing: the scene
    lasts at least its own length but extends so the narration finishes and has
    breathing room. Captions are timed to the audio.
    """
    fps = max(1, int(round(project.video_fps or 30)))
    width, height = resolution_to_wh(_composition_resolution(project))

    scenes = sorted(project.scenes, key=lambda s: s.scene_number)
    timeline = []
    cursor_frames = 0
    total_seconds = 0.0

    for scene in scenes:
        audio_dur = _scene_audio_duration(scene)
        vid = _scene_video_info(scene)

        lead_in = DEFAULT_LEAD_IN
        lead_out = DEFAULT_LEAD_OUT
        display = max(
            scene.duration_seconds or audio_dur,
            (audio_dur + lead_in + lead_out) if audio_dur > 0 else scene.duration_seconds,
        )
        display = max(display, 0.5)

        from_frame = cursor_frames
        duration_frames = max(1, int(round(display * fps)))
        captions = build_captions(scene, audio_dur, fps, lead_in)

        timeline.append(
            {
                "scene_number": scene.scene_number,
                "from": from_frame,
                "durationInFrames": duration_frames,
                "durationSeconds": round(display, 3),
                "videoDurationSeconds": round(vid["duration_seconds"], 3),
                "hasVideo": vid["has_video"],
                "audioDurationSeconds": round(audio_dur, 3),
                "hasAudio": audio_dur > 0,
                "audioLeadInSeconds": round(lead_in, 3),
                "audioLeadOutSeconds": round(lead_out, 3),
                "captions": captions,
                # Placeholders filled by the render orchestrator (asset URLs).
                "videoUrl": f"/renders/scene-{scene.scene_number}.mp4",
                "audioUrl": f"/renders/scene-{scene.scene_number}.wav",
            }
        )
        cursor_frames += duration_frames
        total_seconds += display

    return {
        "fps": fps,
        "width": width,
        "height": height,
        "aspect_ratio": project.video_aspect_ratio or project.aspect_ratio or "9:16",
        "durationInFrames": cursor_frames,
        "durationSeconds": round(total_seconds, 3),
        "scenes": timeline,
    }


def timing_summary(manifest: dict) -> dict:
    """A compact human-readable timing summary for the UI/API."""
    scenes = []
    for s in manifest.get("scenes", []):
        scenes.append(
            {
                "scene_number": s["scene_number"],
                "start_seconds": round(s["from"] / manifest["fps"], 3),
                "duration_seconds": s["durationSeconds"],
                "audio_seconds": s["audioDurationSeconds"],
                "caption_count": len(s.get("captions", [])),
            }
        )
    return {
        "fps": manifest["fps"],
        "total_seconds": manifest["durationSeconds"],
        "total_frames": manifest["durationInFrames"],
        "pipelines": manifest.get("durationInFrames", 0),
        "scenes": scenes,
    }


def narration_text(project: VideoProject) -> str:
    return " ".join((s.narration or "") for s in sorted(project.scenes, key=lambda s: s.scene_number)).strip()


# =========================================================================
# STEP 12 — per-language composition
# =========================================================================
def _locale_audio_duration(scene_locale) -> float:
    """Actual timed language audio for a SceneLocale (TTS or fallback)."""
    tts = scene_locale.tts
    if tts is not None and tts.audio_bytes and float(tts.duration_seconds or 0) > 0:
        return float(tts.duration_seconds)
    scene = scene_locale.scene
    return float(scene.duration_seconds if scene else 0)


def _locale_video_info(scene_locale) -> dict:
    """Video for a locale: the locale's own clip if present, else the master."""
    scene = scene_locale.scene
    if scene_locale.video is not None and scene_locale.video.video_bytes:
        vid = scene_locale.video
        return {"has_video": True, "duration_seconds": float(vid.duration_seconds or (scene.duration_seconds if scene else 0))}
    if scene is not None and scene.video is not None and scene.video.video_bytes:
        return {"has_video": True, "duration_seconds": float(scene.video.duration_seconds or scene.duration_seconds or 0)}
    return {"has_video": False, "duration_seconds": float(scene.duration_seconds if scene else 0)}


def _locale_captions(scene_locale, audio_duration: float, fps: int, lead_in: float) -> list[dict]:
    """Timed captions in the language, from the locale narration."""
    text = (scene_locale.narration or "").strip()
    if not text:
        return []
    chunks = split_caption_chunks(text)
    if not chunks:
        return []
    scene = scene_locale.scene
    scene_dur = float(scene.duration_seconds if scene else 1.0)
    if audio_duration <= 0:
        frames = max(1, int(round(scene_dur * fps)))
        return [{"from": 0, "durationInFrames": frames, "text": text}]
    audible = max(0.3, audio_duration - lead_in)
    total_chars = sum(len(c) for c in chunks) or len(chunks)
    captions = []
    start = lead_in
    for chunk in chunks:
        weight = len(chunk) / total_chars if total_chars else 1.0 / len(chunks)
        dur = audible * weight
        from_frame = int(round(start * fps))
        dur_frames = max(MIN_CAPTION_FRAMES, int(round(dur * fps)))
        captions.append({"from": from_frame, "durationInFrames": dur_frames, "text": chunk})
        start += dur
    return captions


def build_locale_composition(project: VideoProject, locale) -> dict:
    """Build the Remotion timeline manifest for a localized version.

    Reuses the master scene video (unless the locale generated its own), and
    drives timing/captions from the language TTS + narration.
    """
    fps = max(1, int(round(project.video_fps or 30)))
    width, height = resolution_to_wh(_composition_resolution(project))

    rows = sorted(locale.scenes, key=lambda r: (r.scene.scene_number if r.scene else 0))
    timeline = []
    cursor_frames = 0
    total_seconds = 0.0

    for row in rows:
        scene = row.scene
        audio_dur = _locale_audio_duration(row)
        vid = _locale_video_info(row)

        lead_in = DEFAULT_LEAD_IN
        lead_out = DEFAULT_LEAD_OUT
        scene_dur = float(scene.duration_seconds if scene else audio_dur)
        display = max(scene_dur, (audio_dur + lead_in + lead_out) if audio_dur > 0 else scene_dur)
        display = max(display, 0.5)

        from_frame = cursor_frames
        duration_frames = max(1, int(round(display * fps)))
        captions = _locale_captions(row, audio_dur, fps, lead_in)

        timeline.append(
            {
                "scene_number": scene.scene_number if scene else row.id,
                "from": from_frame,
                "durationInFrames": duration_frames,
                "durationSeconds": round(display, 3),
                "videoDurationSeconds": round(vid["duration_seconds"], 3),
                "hasVideo": vid["has_video"],
                "audioDurationSeconds": round(audio_dur, 3),
                "hasAudio": audio_dur > 0,
                "audioLeadInSeconds": round(lead_in, 3),
                "audioLeadOutSeconds": round(lead_out, 3),
                "captions": captions,
                "language": locale.language_code,
            }
        )
        cursor_frames += duration_frames
        total_seconds += display

    return {
        "fps": fps,
        "width": width,
        "height": height,
        "aspect_ratio": project.video_aspect_ratio or project.aspect_ratio or "9:16",
        "durationInFrames": cursor_frames,
        "durationSeconds": round(total_seconds, 3),
        "language": locale.language_code,
        "scenes": timeline,
    }
