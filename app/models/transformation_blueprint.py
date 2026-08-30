"""Transformation Blueprint model.

Stage 2 of the pipeline. It takes the Story Blueprint and produces the detailed
narrative of the *transformation* beat — how the protagonist/world shifts from
the problem state to the resolved state. This drives the visual turn in the
video.

``content`` is the narrative; the story/visual/turn guidance is also kept so the
frontend can display both the prose and the structured cards.
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db


class TransformationBlueprint(db.Model):
    __tablename__ = "transformation_blueprints"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("video_projects.id"), nullable=False, unique=True, index=True
    )
    project = db.relationship("VideoProject", back_populates="transformation_blueprint")

    content = db.Column(db.Text, nullable=False, default="")
    # Structured guidance derived from the story blueprint.
    from_state = db.Column(db.Text, nullable=False, default="")
    to_state = db.Column(db.Text, nullable=False, default="")
    turning_point = db.Column(db.Text, nullable=False, default="")
    visual_turn = db.Column(db.Text, nullable=False, default="")

    provider = db.Column(db.String(40), nullable=False, default="template")
    model = db.Column(db.String(120), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "content": self.content,
            "from_state": self.from_state,
            "to_state": self.to_state,
            "turning_point": self.turning_point,
            "visual_turn": self.visual_turn,
            "provider": self.provider,
            "model": self.model,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<TransformationBlueprint project={self.project_id}>"
