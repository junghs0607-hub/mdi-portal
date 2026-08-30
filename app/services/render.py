"""Remotion render orchestration (STEP 9).

Given a project, builds the timeline manifest (scene duration synced with TTS
audio timing), materialises the scene video/audio assets into the Remotion
project's ``public/`` folder, then invokes the Remotion CLI to render a final
MP4. If Node/Remotion is not available the job is marked ``failed`` with a clear
message instead of crashing — the platform ships ``scripts/setup_remotion.sh`` to
prepare a machine that *can* render.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import uuid

from ..extensions import db
from ..models import (
    LocaleRender,
    VideoProject,
    VideoRender,
)
from .composition import build_composition, build_locale_composition

# Remotion project lives in <repo>/ai-video/remotion.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REMOTION_ROOT = os.path.join(_REPO_ROOT, "remotion")
PUBLIC_RENDERS_DIR = os.path.join(REMOTION_ROOT, "public", "renders")
OUTPUT_DIR = os.path.join(REMOTION_ROOT, "out")

# Render command timeout (seconds).
RENDER_TIMEOUT = 300


def _extension_for(fmt: str) -> str:
    fmt = (fmt or "").lower()
    return {"apng": "png", "png": "png", "gif": "gif", "mp4": "mp4", "webm": "webm"}.get(fmt, "bin")


def _ensure_render(project: VideoProject) -> VideoRender:
    render = project.render
    if render is None:
        render = VideoRender(project=project)
        db.session.add(render)
    return render


def build_render(project: VideoProject) -> VideoRender:
    """Build the timeline manifest and persist it as a generated render job."""
    manifest = build_composition(project)
    render = _ensure_render(project)
    render.manifest_json = manifest
    render.status = "generated"
    render.fps = manifest["fps"]
    render.width = manifest["width"]
    render.height = manifest["height"]
    render.duration_seconds = manifest["durationSeconds"]
    render.duration_frames = manifest["durationInFrames"]
    render.output_format = "mp4"
    render.error = None
    db.session.commit()
    return render


def _remotion_available() -> tuple[bool, str]:
    """Return (available, reason)."""
    if not shutil.which("node"):
        return False, "Node.js가 설치되어 있지 않습니다."
    pkg = os.path.join(REMOTION_ROOT, "package.json")
    if not os.path.exists(pkg):
        return False, f"Remotion 프로젝트가 없습니다 ({REMOTION_ROOT})."
    if not os.path.isdir(os.path.join(REMOTION_ROOT, "node_modules", "remotion")):
        return False, "Remotion 의존성이 설치되지 않았습니다. scripts/setup_remotion.sh 실행 후 다시 시도하세요."
    return True, ""


def _write_assets(project: VideoProject, run_id: str) -> tuple[str, dict]:
    """Write scene video/audio files into public/renders/<run_id>/ and return (base_url, mapping)."""
    assets_dir = os.path.join(PUBLIC_RENDERS_DIR, run_id)
    os.makedirs(assets_dir, exist_ok=True)
    base_url = f"/renders/{run_id}"
    mapping = {}
    for scene in sorted(project.scenes, key=lambda s: s.scene_number):
        video = scene.video
        if video is not None and video.video_bytes:
            ext = _extension_for(video.video_format)
            name = f"scene-{scene.scene_number}.{ext}"
            with open(os.path.join(assets_dir, name), "wb") as fh:
                fh.write(video.video_bytes)
            mapping[f"video:{scene.scene_number}"] = {"url": f"{base_url}/{name}", "format": video.video_format}
        audio = scene.tts
        if audio is not None and audio.audio_bytes:
            ext = _extension_for(audio.audio_format)
            name = f"scene-{scene.scene_number}.audio.{ext if ext != 'bin' else 'wav'}"
            with open(os.path.join(assets_dir, name), "wb") as fh:
                fh.write(audio.audio_bytes)
            mapping[f"audio:{scene.scene_number}"] = {"url": f"{base_url}/{name}", "format": audio.audio_format}
    return base_url, mapping


def _materialise_manifest(project: VideoProject, run_id: str) -> dict:
    """Build the concrete manifest pointing at the written assets."""
    manifest = build_composition(project)
    base_url, _mapping = _write_assets(project, run_id)
    for scene in manifest["scenes"]:
        n = scene["scene_number"]
        real = next((s for s in project.scenes if s.scene_number == n), None)
        if real is not None and real.video and real.video.video_bytes:
            ext = _extension_for(real.video.video_format)
            scene["videoUrl"] = f"{base_url}/scene-{n}.{ext}"
            scene["videoFormat"] = (real.video.video_format or "apng").lower()
        if real is not None and real.tts and real.tts.audio_bytes:
            ext = _extension_for(real.tts.audio_format)
            scene["audioUrl"] = f"{base_url}/scene-{n}.audio.{ext}"
            scene["audioFormat"] = (real.tts.audio_format or "wav").lower()
    return manifest


def _props_file(run_id: str, manifest: dict) -> str:
    props_dir = os.path.join(REMOTION_ROOT, "out", "props")
    os.makedirs(props_dir, exist_ok=True)
    path = os.path.join(props_dir, f"{run_id}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False)
    return path


def render_project(project: VideoProject) -> VideoRender:
    """Render the project's composition to a final MP4 via Remotion."""
    render = _ensure_render(project)
    run_id = uuid.uuid4().hex[:12]

    available, reason = _remotion_available()
    if not available:
        render.status = "failed"
        render.error = reason
        render.output_bytes = None
        db.session.commit()
        return render

    manifest = _materialise_manifest(project, run_id)
    props_path = _props_file(run_id, manifest)
    out_path = os.path.join(OUTPUT_DIR, f"{run_id}.mp4")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    entry = os.path.join(REMOTION_ROOT, "src", "index.ts")

    render.status = "rendering"
    render.manifest_json = manifest
    render.fps = manifest["fps"]
    render.width = manifest["width"]
    render.height = manifest["height"]
    render.duration_seconds = manifest["durationSeconds"]
    render.duration_frames = manifest["durationInFrames"]
    render.output_bytes = None
    render.output_format = "mp4"
    render.error = None
    db.session.commit()

    cmd = [
        shutil.which("npx") or "npx",
        "remotion", "render", entry, out_path,
        "--props", props_path,
        "--codec", "h264",
    ]
    try:
        proc = subprocess.run(
            cmd,
            cwd=REMOTION_ROOT,
            capture_output=True,
            text=True,
            timeout=RENDER_TIMEOUT,
        )
    except subprocess.TimeoutExpired as exc:
        render.status = "failed"
        render.error = f"렌더링 시간 초과: {exc}"
        db.session.commit()
        return render
    except Exception as exc:  # noqa: BLE001
        render.status = "failed"
        render.error = f"렌더링 실행 오류: {exc}"
        db.session.commit()
        return render

    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or "").splitlines()[-15:]) or (proc.stdout or "")[-500:]
        render.status = "failed"
        render.error = f"Remotion 렌더 실패({proc.returncode}): {tail}"
        db.session.commit()
        return render

    if not os.path.exists(out_path):
        render.status = "failed"
        render.error = "Remotion 렌더가 결과 파일을 생성하지 못했습니다."
        db.session.commit()
        return render

    with open(out_path, "rb") as fh:
        render.output_bytes = fh.read()
    render.output_width = manifest["width"]
    render.output_height = manifest["height"]
    render.status = "completed"
    render.error = None
    db.session.commit()
    return render


def render_payload(project: VideoProject) -> dict:
    render = project.render
    if render is None:
        manifest = build_composition(project)
        return {"status": "none", "manifest": manifest, "has_output": False}
    return render.to_dict()


# =========================================================================
# STEP 12 — per-language render
# =========================================================================
def _ensure_locale_render(locale) -> LocaleRender:
    render = locale.render
    if render is None:
        render = LocaleRender(locale=locale)
        db.session.add(render)
    return render


def _write_locale_assets(locale, run_id: str) -> str:
    """Write a locale's scene audio/video into public/renders/<run_id>/.

    Scene video prefers the locale's own clip, else reuses the master scene
    video. Audio always uses the locale TTS.
    """
    assets_dir = os.path.join(PUBLIC_RENDERS_DIR, run_id)
    os.makedirs(assets_dir, exist_ok=True)
    base_url = f"/renders/{run_id}"
    for row in sorted(locale.scenes, key=lambda r: (r.scene.scene_number if r.scene else 0)):
        n = row.scene.scene_number if row.scene else row.id
        scene = row.scene
        # Video: locale clip first, else master.
        media = None
        if row.video is not None and row.video.video_bytes:
            media = row.video
        elif scene is not None and scene.video is not None and scene.video.video_bytes:
            media = scene.video
        if media is not None:
            ext = _extension_for(media.video_format)
            with open(os.path.join(assets_dir, f"scene-{n}.{ext}"), "wb") as fh:
                fh.write(media.video_bytes)
        # Audio: locale TTS.
        if row.tts is not None and row.tts.audio_bytes:
            ext = _extension_for(row.tts.audio_format)
            name = f"scene-{n}.audio.{ext if ext != 'bin' else 'wav'}"
            with open(os.path.join(assets_dir, name), "wb") as fh:
                fh.write(row.tts.audio_bytes)
    return base_url


def _materialise_locale_manifest(locale, run_id: str) -> dict:
    manifest = build_locale_composition(locale.project, locale)
    base_url = _write_locale_assets(locale, run_id)
    for entry in manifest["scenes"]:
        n = entry["scene_number"]
        row = next((r for r in locale.scenes if (r.scene.scene_number if r.scene else r.id) == n), None)
        if row is None:
            continue
        scene = row.scene
        media = None
        if row.video is not None and row.video.video_bytes:
            media = row.video
        elif scene is not None and scene.video is not None and scene.video.video_bytes:
            media = scene.video
        if media is not None:
            ext = _extension_for(media.video_format)
            entry["videoUrl"] = f"{base_url}/scene-{n}.{ext}"
            entry["videoFormat"] = (media.video_format or "apng").lower()
        if row.tts is not None and row.tts.audio_bytes:
            ext = _extension_for(row.tts.audio_format)
            entry["audioUrl"] = f"{base_url}/scene-{n}.audio.{ext}"
            entry["audioFormat"] = (row.tts.audio_format or "wav").lower()
    return manifest


def render_locale(locale) -> LocaleRender:
    """Render a locale's composition to a final language MP4 via Remotion."""
    project = locale.project
    render = _ensure_locale_render(locale)
    run_id = uuid.uuid4().hex[:12]

    available, reason = _remotion_available()
    if not available:
        render.status = "failed"
        render.error = reason
        render.output_bytes = None
        db.session.commit()
        return render

    manifest = _materialise_locale_manifest(locale, run_id)
    props_path = _props_file(run_id, manifest)
    out_path = os.path.join(OUTPUT_DIR, f"{run_id}.mp4")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    entry = os.path.join(REMOTION_ROOT, "src", "index.ts")

    render.status = "rendering"
    render.manifest_json = manifest
    render.fps = manifest["fps"]
    render.width = manifest["width"]
    render.height = manifest["height"]
    render.duration_seconds = manifest["durationSeconds"]
    render.duration_frames = manifest["durationInFrames"]
    render.output_bytes = None
    render.output_format = "mp4"
    render.error = None
    db.session.commit()

    cmd = [
        shutil.which("npx") or "npx",
        "remotion", "render", entry, out_path,
        "--props", props_path,
        "--codec", "h264",
    ]
    try:
        proc = subprocess.run(cmd, cwd=REMOTION_ROOT, capture_output=True, text=True, timeout=RENDER_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        render.status = "failed"
        render.error = f"렌더링 시간 초과: {exc}"
        db.session.commit()
        return render
    except Exception as exc:  # noqa: BLE001
        render.status = "failed"
        render.error = f"렌더링 실행 오류: {exc}"
        db.session.commit()
        return render

    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or "").splitlines()[-15:]) or (proc.stdout or "")[-500:]
        render.status = "failed"
        render.error = f"Remotion 렌더 실패({proc.returncode}): {tail}"
        db.session.commit()
        return render

    if not os.path.exists(out_path):
        render.status = "failed"
        render.error = "Remotion 렌더가 결과 파일을 생성하지 못했습니다."
        db.session.commit()
        return render

    with open(out_path, "rb") as fh:
        render.output_bytes = fh.read()
    render.output_width = manifest["width"]
    render.output_height = manifest["height"]
    render.status = "completed"
    render.error = None
    db.session.commit()
    return render
