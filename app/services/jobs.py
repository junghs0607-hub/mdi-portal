"""Pipeline job engine (STEP 10).

Turns the *entire* platform pipeline into a single asynchronous job:

    QUEUED → ANALYZING → SCRIPT → PROMPT → TTS → VIDEO → RENDERING → COMPLETED

with terminal ``FAILED`` / ``CANCELLED`` states. The engine:

    * writes live ``progress`` (0–100), ``stage`` and ``detail`` to the job row,
    * cooperatively honours cancellation (set via ``VideoJob.cancel_requested``),
    * records per-scene errors without aborting the whole run,
    * records a fatal error and transitions to ``FAILED`` on unexpected exceptions,
    * supports ``retry`` (re-runs a terminal job from the start).

The worker runs on a lazily-created ``ThreadPoolExecutor``. In tests (or with
``JOBS_BLOCKING=1``) jobs run synchronously so behaviour is deterministic.
"""

from __future__ import annotations

import os
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from flask import current_app

from ..extensions import db
from ..models import (
    JOB_STATUS_CHOICES,
    STAGE_KEYS,
    STAGE_LABELS,
    STAGE_PROGRESS,
    TERMINAL_STATUSES,
    VideoJob,
    VideoProject,
)
from ..tts import TTSAdapterError
from ..video import VideoAdapterError
from . import pipeline as pipeline_service
from . import tts as tts_service
from . import video as video_service
from .composition import build_composition
from .render import render_project
from .tts import synthesize_scene
from .video import synthesize_scene_video

MAX_WORKERS = max(1, int(os.getenv("JOB_MAX_WORKERS", "2")))
BLOCKING = os.getenv("JOBS_BLOCKING", "0") == "1"


def _blocking() -> bool:
    """Whether jobs run synchronously (app config wins over the env default)."""
    try:
        return bool(current_app.config.get("JOBS_BLOCKING", BLOCKING))
    except RuntimeError:  # pragma: no cover - outside an app context
        return BLOCKING

_executor: ThreadPoolExecutor | None = None


def _get_executor() -> ThreadPoolExecutor:
    global _executor
    if _executor is None:
        _executor = ThreadPoolExecutor(
            max_workers=MAX_WORKERS, thread_name_prefix="aivideo-job"
        )
    return _executor


class JobError(Exception):
    """Raised to fail a job with a clean, user-facing reason."""


# --- Public API ------------------------------------------------------------
def enqueue_job(project: VideoProject, *, app=None) -> VideoJob:
    """Create a QUEUED job for ``project`` and (unless blocking) submit it."""
    job = VideoJob(
        project=project,
        owner_id=project.owner_id,
        status="QUEUED",
        stage="",
        stage_label="대기 중",
        progress=0,
        detail="대기열에 추가되었습니다.",
        attempt=1,
        cancel_requested=False,
    )
    db.session.add(job)
    project.status = "processing"
    db.session.commit()

    if _blocking():
        # Deterministic path (tests / local debugging): run synchronously now.
        run_job(job.id, app=app)
        db.session.refresh(job)
        return job

    if app is None:
        app_obj = current_app._get_current_object()
    else:
        app_obj = app
    _get_executor().submit(_run_safe, app_obj, job.id)
    return job


def retry_job(project: VideoProject, job: VideoJob, *, app=None) -> VideoJob:
    """Reset a terminal job (FAILED/CANCELLED) and re-enqueue it."""
    if job.status not in TERMINAL_STATUSES:
        raise JobError("활성(진행 중) Job은 재시도할 수 없습니다.")
    if job.project_id != project.id:
        raise JobError("Job이 프로젝트와 일치하지 않습니다.")

    job.status = "QUEUED"
    job.stage = ""
    job.stage_label = "대기 중"
    job.progress = 0
    job.detail = "재시도 요청: 대기열에 추가되었습니다."
    job.error = None
    job.result = None
    job.cancel_requested = False
    job.started_at = None
    job.finished_at = None
    job.attempt += 1
    project.status = "processing"
    db.session.commit()

    if _blocking():
        run_job(job.id, app=app)
        db.session.refresh(job)
        return job

    app_obj = current_app._get_current_object() if app is None else app
    _get_executor().submit(_run_safe, app_obj, job.id)
    return job


def request_cancel(project: VideoProject, job: VideoJob) -> VideoJob:
    """Request cancellation of a queued/running job; no-op if already terminal."""
    if job.project_id != project.id:
        raise JobError("Job이 프로젝트와 일치하지 않습니다.")
    if job.status in TERMINAL_STATUSES:
        raise JobError("이미 종료된 Job입니다.")
    if job.status == "QUEUED":
        # Never started -> cancel immediately.
        job.status = "CANCELLED"
        job.finished_at = datetime.utcnow()
        job.detail = "실행 전 취소되었습니다."
        job.error = None
        project.status = "draft"
        db.session.commit()
        return job
    # Running -> ask the worker to stop at the next checkpoint.
    job.cancel_requested = True
    job.detail = "취소 요청됨…"
    db.session.commit()
    return job


# --- Worker ----------------------------------------------------------------
def _run_safe(app, job_id: int) -> None:
    """Worker entrypoint: never lets an exception escape the thread."""
    try:
        run_job(job_id, app=app)
    except Exception:  # noqa: BLE001 - final safety net
        try:
            with app.app_context():
                job = db.session.get(VideoJob, job_id)
                if job is not None and job.status not in TERMINAL_STATUSES:
                    job.status = "FAILED"
                    job.error = traceback.format_exc()
                    job.finished_at = datetime.utcnow()
                    job.progress = _max_progress(job.progress)
                    db.session.commit()
        except Exception:  # noqa: BLE001
            pass


def _max_progress(progress: int) -> int:
    return min(100, max(0, progress))


def run_job(job_id: int, *, app=None) -> VideoJob:
    """Execute a job's pipeline synchronously, updating the job row.

    May be called from the worker thread (pass ``app``) or directly (from within
    an app context). Returns the final :class:`VideoJob`.
    """
    app_obj = current_app._get_current_object() if app is None else app
    with app_obj.app_context():
        job = db.session.get(VideoJob, job_id)
        if job is None:
            raise JobError(f"Job을 찾을 수 없습니다: {job_id}")
        if job.status == "CANCELLED":
            return job
        if job.status not in ("QUEUED",):
            # Already running or terminal; only QUEUED may be executed.
            return job

        project = db.session.get(VideoProject, job.project_id)
        if project is None:
            job.status = "FAILED"
            job.error = "프로젝트를 찾을 수 없습니다."
            job.finished_at = datetime.utcnow()
            db.session.commit()
            return job

        job.status = "ANALYZING"
        job.started_at = datetime.utcnow()
        db.session.commit()

        cancelled = False
        try:
            for stage in STAGE_KEYS:
                if _is_cancelled(job.id):
                    cancelled = True
                    break
                _begin_stage(job, stage)
                _dispatch(stage, project, job)
                _end_stage(job, stage)

            if cancelled:
                _cancel_job(job)
            else:
                # Completed.
                job.status = "COMPLETED"
                job.progress = 100
                job.stage = ""
                job.stage_label = "완료"
                job.detail = "전체 파이프라인이 완료되었습니다."
                job.error = None
                job.finished_at = datetime.utcnow()
                job.result = _result_summary(project)
                project.status = "completed"
                db.session.commit()
        except JobCancelled:
            _cancel_job(job)
        except JobError as exc:
            _fail(job, str(exc), project)
        except Exception:  # noqa: BLE001 - record and fail
            _fail(job, traceback.format_exc(), project)

        # Commit expires the instance; reload so callers can read it detached.
        db.session.refresh(job)
        return job


# --- Stage bookkeeping ------------------------------------------------------
def _begin_stage(job: VideoJob, stage: str) -> None:
    job.status = stage
    job.stage = stage
    job.stage_label = STAGE_LABELS[stage]
    start, _end = STAGE_PROGRESS[stage]
    job.progress = start
    job.detail = f"{job.stage_label} 단계 시작"
    db.session.commit()


def _end_stage(job: VideoJob, stage: str) -> None:
    _start, end = STAGE_PROGRESS[stage]
    job.progress = end
    job.detail = f"{job.stage_label} 단계 완료"
    db.session.commit()


def _progress_in_stage(stage: str, fraction: float) -> int:
    """Map a 0..1 fraction within a stage to an overall progress percent."""
    start, end = STAGE_PROGRESS[stage]
    fraction = max(0.0, min(1.0, fraction))
    return int(round(start + (end - start) * fraction))


def _update(job: VideoJob, progress: int | None = None, detail: str | None = None) -> None:
    if progress is not None:
        job.progress = _max_progress(progress)
    if detail is not None:
        job.detail = detail
    db.session.commit()


def _fail(job: VideoJob, error: str, project: VideoProject) -> None:
    job.status = "FAILED"
    job.error = error
    job.stage = job.stage or ""
    job.finished_at = datetime.utcnow()
    project.status = "failed"
    db.session.commit()


def _cancel_job(job: VideoJob) -> VideoJob:
    job.status = "CANCELLED"
    job.stage = job.stage or ""
    job.stage_label = "취소됨"
    job.detail = "사용자에 의해 취소되었습니다."
    job.error = None
    job.finished_at = datetime.utcnow()
    project = db.session.get(VideoProject, job.project_id)
    if project is not None:
        project.status = "draft"
    db.session.commit()
    return job


def _is_cancelled(job_id: int) -> bool:
    fresh = db.session.get(VideoJob, job_id)
    return fresh is not None and fresh.cancel_requested is True


def _result_summary(project: VideoProject) -> dict:
    jobs_done = len(project.scenes)
    tts_count = sum(1 for s in project.scenes if s.tts is not None and s.tts.duration_seconds > 0)
    video_count = sum(1 for s in project.scenes if s.video is not None and s.video.duration_seconds > 0)
    rendered = project.render is not None and project.render.status == "completed"
    return {
        "scenes": jobs_done,
        "tts_generated": tts_count,
        "videos_generated": video_count,
        "rendered": rendered,
        "final_url": f"/api/projects/{project.id}/final" if rendered else None,
    }


# --- Stage dispatch ---------------------------------------------------------
def _dispatch(stage: str, project: VideoProject, job: VideoJob) -> None:
    if stage == "ANALYZING":
        _run_analyzing(project, job)
    elif stage == "SCRIPT":
        _run_script(project, job)
    elif stage == "PROMPT":
        _run_prompt(project, job)
    elif stage == "TTS":
        _run_tts(project, job)
    elif stage == "VIDEO":
        _run_video(project, job)
    elif stage == "RENDERING":
        _run_rendering(project, job)
    else:  # pragma: no cover - defence
        raise JobError(f"알 수 없는 단계: {stage}")


def _run_analyzing(project: VideoProject, job: VideoJob) -> None:
    """Resolve project inputs; surface missing required fields early."""
    if not (project.genre or "").strip():
        raise JobError("장르(genre)가 비어 있습니다.")
    if not (project.topic or "").strip():
        raise JobError("주제(topic)가 비어 있습니다.")
    genre = pipeline_service.resolve_genre(project)
    _update(job, progress=_progress_in_stage("ANALYZING", 0.5),
            detail=f"장르 분석: {genre.name if genre else project.genre or '미설정'}")
    _update(job, progress=_progress_in_stage("ANALYZING", 1.0),
            detail=f"프로젝트 #{project.id} 분석 완료")


def _run_script(project: VideoProject, job: VideoJob) -> None:
    pipeline_service.generate_story_blueprint(project)
    _update(job, progress=_progress_in_stage("SCRIPT", 0.33), detail="Story Blueprint 생성 완료")
    pipeline_service.generate_transformation_blueprint(project)
    _update(job, progress=_progress_in_stage("SCRIPT", 0.66), detail="Transformation 생성 완료")
    pipeline_service.generate_narration_script(project)
    _update(job, progress=_progress_in_stage("SCRIPT", 1.0), detail="Narration Script 생성 완료")


def _run_prompt(project: VideoProject, job: VideoJob) -> None:
    pipeline_service.generate_scenes(project)
    _update(job, progress=_progress_in_stage("PROMPT", 1.0),
            detail=f"Scene {len(project.scenes)}개 + Video Prompt 생성 완료")


def _run_tts(project: VideoProject, job: VideoJob) -> None:
    scenes = sorted(project.scenes, key=lambda s: s.scene_number)
    if not scenes:
        raise JobError("TTS 단계를 실행할 Scene이 없습니다.")
    total = len(scenes)
    generated = 0
    errors: list[str] = []
    for idx, scene in enumerate(scenes, start=1):
        if _is_cancelled(job.id):
            raise JobCancelled()
        if not (scene.narration or "").strip():
            _update(job, progress=_progress_in_stage("TTS", (idx - 1) / total),
                    detail=f"Scene {scene.scene_number}: 내레이션 없음")
            continue
        scene.tts = None
        db.session.flush()
        try:
            tts = synthesize_scene(project, scene)
            generated += 1
        except TTSAdapterError as exc:
            errors.append(f"Scene {scene.scene_number}: {exc}")
            scene.tts = tts_service._mark_tts_error(scene, str(exc))
        _update(job, progress=_progress_in_stage("TTS", idx / total),
                detail=f"Scene {scene.scene_number}/{total} TTS 완료")
    _update(job, detail=f"TTS 완료 ({generated}개" + (f", 오류 {len(errors)}개" if errors else "") + ")")


def _run_video(project: VideoProject, job: VideoJob) -> None:
    scenes = sorted(project.scenes, key=lambda s: s.scene_number)
    if not scenes:
        raise JobError("VIDEO 단계를 실행할 Scene이 없습니다.")
    total = len(scenes)
    generated = 0
    errors: list[str] = []
    for idx, scene in enumerate(scenes, start=1):
        if _is_cancelled(job.id):
            raise JobCancelled()
        if not (scene.video_prompt or {}):
            _update(job, progress=_progress_in_stage("VIDEO", (idx - 1) / total),
                    detail=f"Scene {scene.scene_number}: 프롬프트 없음")
            continue
        scene.video = None
        db.session.flush()
        try:
            video = synthesize_scene_video(project, scene)
            generated += 1
        except VideoAdapterError as exc:
            errors.append(f"Scene {scene.scene_number}: {exc}")
            scene.video = video_service._mark_video_error(scene, str(exc))
        _update(job, progress=_progress_in_stage("VIDEO", idx / total),
                detail=f"Scene {scene.scene_number}/{total} 비디오 완료")
    _update(job, detail=f"비디오 완료 ({generated}개" + (f", 오류 {len(errors)}개" if errors else "") + ")")


def _run_rendering(project: VideoProject, job: VideoJob) -> None:
    manifest = build_composition(project)
    _update(job, progress=_progress_in_stage("RENDERING", 0.2),
            detail=f"타임라인 생성 ({manifest['durationSeconds']:.1f}초)")
    render = render_project(project)
    if render.status == "failed":
        raise JobError(render.error or "렌더링에 실패했습니다.")
    _update(job, progress=_progress_in_stage("RENDERING", 1.0),
            detail="최종 MP4 렌더링 완료")


class JobCancelled(Exception):
    """Internal signal to abort a running job due to cancellation."""


#: Re-export for callers that want the full status vocabulary.
JOB_STATUSES = JOB_STATUS_CHOICES
