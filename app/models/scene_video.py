"""Scene Video model — stores a per-scene AI video generation (STEP 8).

All seven settings (provider / model / api_url / api_key / resolution / fps /
aspect_ratio) snapshot the settings used at generation time. ``video_bytes``
holds the raw clip so the platform can serve it back; ``duration_seconds`` is
the *actual* length of the produced clip.
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db

# Video settings snapshot at generation time (api_key is a credential and is
# stored only at the project level, never per-scene).
VIDEO_SETTINGS_KEYS = ("provider", "model", "api_url", "resolution", "fps", "aspect_ratio")

VIDEO_STATUS_CHOICES = ("idle", "processing", "completed", "failed")


class SceneVideo(db.Model):
    __tablename__ = "scene_videos"

    id = db.Column(db.Integer, primary_key=True)
    scene_id = db.Column(
        db.Integer, db.ForeignKey("scenes.id"), nullable=False, unique=True, index=True
    )
    scene = db.relationship("Scene", back_populates="video")

    # --- Settings (snapshot at generation time) ---------------------------
    provider = db.Column(db.String(40), nullable=False, default="local")
    model = db.Column(db.String(120), nullable=False, default="")
    api_url = db.Column(db.String(255), nullable=False, default="")
    resolution = db.Column(db.String(20), nullable=False, default="1920x1080")
    fps = db.Column(db.Float, nullable=False, default=30.0)
    aspect_ratio = db.Column(db.String(10), nullable=False, default="9:16")

    # --- Clip -------------------------------------------------------------
    video_format = db.Column(db.String(20), nullable=False, default="apng")
    video_bytes = db.Column(db.LargeBinary, nullable=True)
    duration_seconds = db.Column(db.Float, nullable=False, default=0.0)
    width = db.Column(db.Integer, nullable=False, default=0)
    height = db.Column(db.Integer, nullable=False, default=0)
    prompt_text = db.Column(db.Text, nullable=False, default="")

    # --- Lifecycle --------------------------------------------------------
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

    def to_dict(self, include_api_key: bool = False) -> dict:
        return {
            "id": self.id,
            "scene_id": self.scene_id,
            "scene_number": self.scene.scene_number if self.scene else None,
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
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<SceneVideo scene={self.scene_id} provider={self.provider} status={self.status}>"
