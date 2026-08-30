"""Scene World model — shared consistency settings applied to ALL scenes.

Every scene in a project uses the same:

    character / location / object / material / color / lighting / camera / visual_style

This guarantees visual consistency across scenes. It is one-to-one with a
project and derived automatically from the project's genre settings + video
style, but can be overridden.
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db

# The eight consistency dimensions applied to all scenes.
WORLD_KEYS = (
    "character",
    "location",
    "object",
    "material",
    "color",
    "lighting",
    "camera",
    "visual_style",
)


class SceneWorld(db.Model):
    __tablename__ = "scene_worlds"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("video_projects.id"), nullable=False, unique=True, index=True
    )
    project = db.relationship("VideoProject", back_populates="scene_world")

    character = db.Column(db.String(255), nullable=False, default="")
    location = db.Column(db.String(255), nullable=False, default="")
    object = db.Column(db.String(255), nullable=False, default="")
    material = db.Column(db.String(255), nullable=False, default="")
    color = db.Column(db.String(255), nullable=False, default="")
    lighting = db.Column(db.String(255), nullable=False, default="")
    camera = db.Column(db.String(255), nullable=False, default="")
    visual_style = db.Column(db.String(255), nullable=False, default="")

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def world_dict(self) -> dict:
        return {key: (getattr(self, key) or "") for key in WORLD_KEYS}

    def to_dict(self) -> dict:
        return {"project_id": self.project_id, **self.world_dict()}

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<SceneWorld project={self.project_id}>"
