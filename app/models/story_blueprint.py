"""Story Blueprint model.

The Story Blueprint is the narrative skeleton built from a Project + its Genre.
It carries seven story beats:

    hook           (후크)         – the opening hook
    question       (질문)         – the question/inciting event
    problem        (문제)         – the central problem
    twist          (반전)         – the twist
    transformation (변환)         – the transformation
    reveal         (폭로)         – the reveal
    conclusion     (결론)         – the conclusion

A project has exactly one Story Blueprint (regenerated overwrites it).
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db

STORY_BEATS = (
    "hook",
    "question",
    "problem",
    "twist",
    "transformation",
    "reveal",
    "conclusion",
)


class StoryBlueprint(db.Model):
    __tablename__ = "story_blueprints"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("video_projects.id"), nullable=False, unique=True, index=True
    )
    project = db.relationship("VideoProject", back_populates="story_blueprint")

    # --- Seven beats ------------------------------------------------------
    hook = db.Column(db.Text, nullable=False, default="")
    question = db.Column(db.Text, nullable=False, default="")
    problem = db.Column(db.Text, nullable=False, default="")
    twist = db.Column(db.Text, nullable=False, default="")
    transformation = db.Column(db.Text, nullable=False, default="")
    reveal = db.Column(db.Text, nullable=False, default="")
    conclusion = db.Column(db.Text, nullable=False, default="")

    # --- Metadata ---------------------------------------------------------
    provider = db.Column(db.String(40), nullable=False, default="template")
    model = db.Column(db.String(120), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def beats_dict(self) -> dict:
        return {beat: (getattr(self, beat) or "") for beat in STORY_BEATS}

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            **self.beats_dict(),
            "provider": self.provider,
            "model": self.model,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<StoryBlueprint project={self.project_id}>"
