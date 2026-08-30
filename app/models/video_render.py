"""Video Render model — stores a project's Remotion composition + final clip.

A project has one render job (one-to-one). ``manifest_json`` holds the timeline
built by :func:`app.services.composition.build_composition`; ``output_bytes`` is
the rendered final MP4 (or ``None`` until a successful render).
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db

RENDER_STATUS_CHOICES = ("generated", "rendering", "completed", "failed")


class VideoRender(db.Model):
    __tablename__ = "video_renders"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("video_projects.id"), nullable=False, unique=True, index=True
    )
    project = db.relationship("VideoProject", back_populates="render")

    status = db.Column(db.String(20), nullable=False, default="generated")
    fps = db.Column(db.Integer, nullable=False, default=30)
    width = db.Column(db.Integer, nullable=False, default=0)
    height = db.Column(db.Integer, nullable=False, default=0)
    duration_seconds = db.Column(db.Float, nullable=False, default=0.0)
    duration_frames = db.Column(db.Integer, nullable=False, default=0)

    manifest_json = db.Column(db.JSON, nullable=False, default=dict)

    output_format = db.Column(db.String(20), nullable=False, default="mp4")
    output_bytes = db.Column(db.LargeBinary, nullable=True)
    output_width = db.Column(db.Integer, nullable=True)
    output_height = db.Column(db.Integer, nullable=True)

    error = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "status": self.status,
            "fps": self.fps,
            "width": self.width,
            "height": self.height,
            "duration_seconds": self.duration_seconds,
            "duration_frames": self.duration_frames,
            "manifest": self.manifest_json or {},
            "output_format": self.output_format,
            "has_output": bool(self.output_bytes),
            "output_bytes_size": len(self.output_bytes) if self.output_bytes else 0,
            "output_width": self.output_width,
            "output_height": self.output_height,
            "error": self.error,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<VideoRender project={self.project_id} status={self.status}>"
