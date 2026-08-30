"""Video pipeline job model (STEP 10).

A job runs the *entire* pipeline asynchronously:

    QUEUED → ANALYZING → SCRIPT → PROMPT → TTS → VIDEO → RENDERING → COMPLETED

Terminal states: ``COMPLETED`` / ``FAILED`` / ``CANCELLED``.

Each job belongs to one project (and thus, transitively, to its owner). The job
row carries live progress (``progress`` 0–100), the current ``stage``, a
human-readable ``detail``, and on failure/cancellation the ``error`` text. Jobs
can be cancelled (cooperatively) and retried.
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db

# Ordered pipeline stage labels (Korean) used for display.
STAGES = (
    ("ANALYZING", "프로젝트 분석"),
    ("SCRIPT", "스토리/대본"),
    ("PROMPT", "Scene/프롬프트"),
    ("TTS", "TTS 음성"),
    ("VIDEO", "AI 비디오"),
    ("RENDERING", "최종 렌더링"),
)
STAGE_KEYS = tuple(key for key, _ in STAGES)
STAGE_LABELS = dict(STAGES)

# All valid job statuses (the exact set requested for STEP 10).
JOB_STATUS_CHOICES = (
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

# Statuses that mean the job is no longer progressing.
TERMINAL_STATUSES = ("COMPLETED", "FAILED", "CANCELLED")

# Cumulative progress bands (percent) for each stage: (start, end).
STAGE_PROGRESS = {
    "ANALYZING": (2, 12),
    "SCRIPT": (12, 32),
    "PROMPT": (32, 48),
    "TTS": (48, 62),
    "VIDEO": (62, 82),
    "RENDERING": (82, 99),
}


class VideoJob(db.Model):
    __tablename__ = "video_jobs"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("video_projects.id"), nullable=False, index=True
    )
    project = db.relationship("VideoProject", back_populates="jobs")

    # Denormalised owner id for quick ownership filtering.
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    status = db.Column(db.String(20), nullable=False, default="QUEUED")
    stage = db.Column(db.String(20), nullable=False, default="")
    stage_label = db.Column(db.String(80), nullable=False, default="")
    progress = db.Column(db.Integer, nullable=False, default=0)
    detail = db.Column(db.String(255), nullable=False, default="")

    error = db.Column(db.Text, nullable=True)
    result = db.Column(db.JSON, nullable=True)

    # Retry bookkeeping.
    attempt = db.Column(db.Integer, nullable=False, default=1)
    cancel_requested = db.Column(db.Boolean, nullable=False, default=False)

    started_at = db.Column(db.DateTime, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "owner_id": self.owner_id,
            "status": self.status,
            "stage": self.stage,
            "stage_label": self.stage_label,
            "progress": self.progress,
            "detail": self.detail,
            "error": self.error,
            "result": self.result,
            "attempt": self.attempt,
            "cancel_requested": self.cancel_requested,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<VideoJob {self.id} project={self.project_id} status={self.status}>"
