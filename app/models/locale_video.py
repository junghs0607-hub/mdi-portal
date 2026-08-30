"""Locale Video model (STEP 12).

Per-scene, per-language video clip. Only created when a locale version opts to
**regenerate** its scene video (``ProjectLocale.reuse_video=False``); otherwise
the master ``Scene.video`` is reused unchanged.
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db

LOCALE_VIDEO_STATUS_CHOICES = ("idle", "processing", "completed", "failed")


class LocaleVideo(db.Model):
    __tablename__ = "locale_videos"

    id = db.Column(db.Integer, primary_key=True)
    scene_locale_id = db.Column(
        db.Integer,
        db.ForeignKey("scene_locales.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    scene_locale = db.relationship("SceneLocale", back_populates="video")

    provider = db.Column(db.String(40), nullable=False, default="local")
    model = db.Column(db.String(120), nullable=False, default="")
    api_url = db.Column(db.String(255), nullable=False, default="")
    resolution = db.Column(db.String(20), nullable=False, default="1920x1080")
    fps = db.Column(db.Float, nullable=False, default=30.0)
    aspect_ratio = db.Column(db.String(10), nullable=False, default="9:16")

    video_format = db.Column(db.String(20), nullable=False, default="apng")
    video_bytes = db.Column(db.LargeBinary, nullable=True)
    duration_seconds = db.Column(db.Float, nullable=False, default=0.0)
    width = db.Column(db.Integer, nullable=False, default=0)
    height = db.Column(db.Integer, nullable=False, default=0)
    prompt_text = db.Column(db.Text, nullable=False, default="")

    status = db.Column(db.String(20), nullable=False, default="idle")
    error = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def settings_dict(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "api_url": self.api_url,
            "resolution": self.resolution,
            "fps": self.fps,
            "aspect_ratio": self.aspect_ratio,
        }

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "scene_locale_id": self.scene_locale_id,
            "scene_id": self.scene_locale.scene_id if self.scene_locale else None,
            "scene_number": self.scene_locale.scene.scene_number if self.scene_locale and self.scene_locale.scene else None,
            **self.settings_dict(),
            "video_format": self.video_format,
            "video_bytes_size": len(self.video_bytes) if self.video_bytes else 0,
            "has_video": bool(self.video_bytes),
            "duration_seconds": self.duration_seconds,
            "width": self.width,
            "height": self.height,
            "prompt_text": self.prompt_text,
            "status": self.status,
            "error": self.error,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<LocaleVideo scene_locale={self.scene_locale_id} status={self.status}>"
