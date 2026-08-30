"""Project Locale model (STEP 12).

One row per (project, enabled language) — the state machine for a localized
video version. The pipeline runs independently per locale:

    Master Story → Translation/Localization → Language Script → Language TTS
    → Language Subtitle → Remotion → Language MP4

``status`` transitions through:
    QUEUED → TRANSLATING → TRANSLATED → SCRIPT → TTS → SUBTITLE → RENDERING → COMPLETED
(turn ``FAILED`` / ``CANCELLED`` terminal).

Each locale is independently retryable (``attempt`` increments) and can either
reuse the master scene video (``reuse_video=True``) or regenerate it.
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db

LOCALE_STATUS_CHOICES = (
    "QUEUED",
    "TRANSLATING",
    "TRANSLATED",
    "SCRIPT",
    "TTS",
    "SUBTITLE",
    "RENDERING",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
)

LOCALE_TERMINAL_STATUSES = ("COMPLETED", "FAILED", "CANCELLED")


class ProjectLocale(db.Model):
    __tablename__ = "project_locales"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("video_projects.id"), nullable=False, index=True
    )
    project = db.relationship("VideoProject", back_populates="locales")

    language_code = db.Column(db.String(10), nullable=False, index=True)
    __table_args__ = (
        db.UniqueConstraint("project_id", "language_code", name="uq_project_locale"),
    )

    # --- Pipeline state ---------------------------------------------------
    status = db.Column(db.String(20), nullable=False, default="QUEUED")
    stage = db.Column(db.String(20), nullable=False, default="")
    stage_label = db.Column(db.String(80), nullable=False, default="")
    progress = db.Column(db.Integer, nullable=False, default=0)
    detail = db.Column(db.String(255), nullable=False, default="")

    # --- Language output --------------------------------------------------
    script = db.Column(db.Text, nullable=False, default="")
    subtitle_content = db.Column(db.Text, nullable=False, default="")  # SRT
    translation_provider = db.Column(db.String(40), nullable=False, default="template")

    # --- Per-language overrides ------------------------------------------
    tts_provider = db.Column(db.String(40), nullable=False, default="local")
    tts_model = db.Column(db.String(120), nullable=False, default="")
    tts_voice = db.Column(db.String(120), nullable=False, default="")
    tts_speed = db.Column(db.Float, nullable=False, default=1.0)
    tts_pitch = db.Column(db.Float, nullable=False, default=1.0)

    # --- Video reuse / regeneration --------------------------------------
    reuse_video = db.Column(db.Boolean, nullable=False, default=True)

    # --- Retry / error bookkeeping ---------------------------------------
    attempt = db.Column(db.Integer, nullable=False, default=1)
    error = db.Column(db.Text, nullable=True)
    cancel_requested = db.Column(db.Boolean, nullable=False, default=False)

    started_at = db.Column(db.DateTime, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # --- Relationships ----------------------------------------------------
    scenes = db.relationship(
        "SceneLocale",
        back_populates="locale",
        cascade="all, delete-orphan",
    )
    render = db.relationship(
        "LocaleRender",
        back_populates="locale",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def tts_settings(self) -> dict:
        return {
            "provider": self.tts_provider or "local",
            "model": self.tts_model or "",
            "voice": self.tts_voice or "",
            "language": self.language_code,
            "speed": self.tts_speed or 1.0,
            "pitch": self.tts_pitch or 1.0,
        }

    def to_dict(self, include_render: bool = False) -> dict:
        data = {
            "id": self.id,
            "project_id": self.project_id,
            "language_code": self.language_code,
            "status": self.status,
            "stage": self.stage,
            "stage_label": self.stage_label,
            "progress": self.progress,
            "detail": self.detail,
            "script": self.script,
            "subtitle_content": self.subtitle_content,
            "has_subtitle": bool(self.subtitle_content),
            "translation_provider": self.translation_provider,
            "tts": self.tts_settings(),
            "reuse_video": self.reuse_video,
            "attempt": self.attempt,
            "error": self.error,
            "cancel_requested": self.cancel_requested,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_render:
            data["render"] = self.render.to_dict() if self.render else None
        return data

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<ProjectLocale project={self.project_id} lang={self.language_code} status={self.status}>"
