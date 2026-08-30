"""Scene model.

A scene is generated from the Story Blueprint + Transformation Blueprint +
Narration Script. Each scene carries production instructions for one shot:

    scene_number / duration / purpose / narration / visual / transformation / video_prompt

``video_prompt`` is a structured object with the ten components used to feed a
text-to-video model:

    subject / environment / action / transformation / motion / camera /
    lighting / material / final_state / consistency
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db

# Keys that make up the structured video prompt.
VIDEO_PROMPT_KEYS = (
    "subject",
    "environment",
    "action",
    "transformation",
    "motion",
    "camera",
    "lighting",
    "material",
    "final_state",
    "consistency",
)


class Scene(db.Model):
    __tablename__ = "scenes"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("video_projects.id"), nullable=False, index=True
    )
    project = db.relationship("VideoProject", back_populates="scenes")

    scene_number = db.Column(db.Integer, nullable=False)
    duration_seconds = db.Column(db.Integer, nullable=False)
    purpose = db.Column(db.String(120), nullable=False, default="")

    narration = db.Column(db.Text, nullable=False, default="")
    visual = db.Column(db.Text, nullable=False, default="")
    transformation = db.Column(db.Text, nullable=False, default="")
    video_prompt = db.Column(db.JSON, nullable=False, default=dict)

    provider = db.Column(db.String(40), nullable=False, default="template")
    model = db.Column(db.String(120), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # --- STEP 7 TTS -------------------------------------------------------
    tts = db.relationship(
        "SceneTTS",
        back_populates="scene",
        uselist=False,
        cascade="all, delete-orphan",
    )

    # --- STEP 8 Video -----------------------------------------------------
    video = db.relationship(
        "SceneVideo",
        back_populates="scene",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "scene_number": self.scene_number,
            "duration_seconds": self.duration_seconds,
            "purpose": self.purpose,
            "narration": self.narration,
            "visual": self.visual,
            "transformation": self.transformation,
            "video_prompt": self.video_prompt or {},
            "provider": self.provider,
            "model": self.model,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<Scene {self.scene_number} project={self.project_id}>"
