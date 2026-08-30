"""Narration Script model.

Stage 3 of the pipeline. A natural, TTS-ready narration script that fits the
video's target length. We store the target duration and both an estimated and a
target syllable count so the UI can show how closely the script matches the
video length.

Korean TTS speech rate is roughly ``RATE_KOREAN`` syllables per second; the
script generator budgets the narration accordingly.
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db

# Average Korean TTS reading rate (syllables per second) used for budgeting.
# Adjust to taste; a bit conservative so the narration isn't rushed.
RATE_KOREAN_SYLLABLES_PER_SEC = 3.6


class NarrationScript(db.Model):
    __tablename__ = "narration_scripts"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("video_projects.id"), nullable=False, unique=True, index=True
    )
    project = db.relationship("VideoProject", back_populates="narration_script")

    content = db.Column(db.Text, nullable=False, default="")
    duration_seconds = db.Column(db.Integer, nullable=False)
    target_syllables = db.Column(db.Integer, nullable=False, default=0)
    estimated_syllables = db.Column(db.Integer, nullable=False, default=0)
    estimated_seconds = db.Column(db.Integer, nullable=False, default=0)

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
            "duration_seconds": self.duration_seconds,
            "target_syllables": self.target_syllables,
            "estimated_syllables": self.estimated_syllables,
            "estimated_seconds": self.estimated_seconds,
            "provider": self.provider,
            "model": self.model,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<NarrationScript project={self.project_id}>"
