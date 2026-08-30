"""Scene Locale model (STEP 12).

A per-scene localized representation for one language: the translated narration
plus its localized TTS and (optional) localized video. The master ``Scene.video``
is reused unless the locale explicitly regenerates its own video.
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db


class SceneLocale(db.Model):
    __tablename__ = "scene_locales"

    id = db.Column(db.Integer, primary_key=True)
    scene_id = db.Column(
        db.Integer, db.ForeignKey("scenes.id"), nullable=False, index=True
    )
    scene = db.relationship("Scene", foreign_keys=[scene_id])

    locale_id = db.Column(
        db.Integer,
        db.ForeignKey("project_locales.id"),
        nullable=False,
        index=True,
    )
    locale = db.relationship("ProjectLocale", back_populates="scenes", foreign_keys=[locale_id])

    language_code = db.Column(db.String(10), nullable=False)

    # Translated narration for this scene.
    narration = db.Column(db.Text, nullable=False, default="")
    # Per-scene subtitle line (kept for the subtitle stage; full SRT is on locale).
    subtitle = db.Column(db.Text, nullable=False, default="")

    __table_args__ = (
        db.UniqueConstraint("scene_id", "language_code", name="uq_scene_locale_lang"),
    )

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    tts = db.relationship(
        "LocaleTTS", back_populates="scene_locale", uselist=False, cascade="all, delete-orphan"
    )
    video = db.relationship(
        "LocaleVideo", back_populates="scene_locale", uselist=False, cascade="all, delete-orphan"
    )

    def to_dict(self, include_assets: bool = False) -> dict:
        data = {
            "id": self.id,
            "scene_id": self.scene_id,
            "scene_number": self.scene.scene_number if self.scene else None,
            "locale_id": self.locale_id,
            "language_code": self.language_code,
            "narration": self.narration,
            "subtitle": self.subtitle,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_assets:
            data["tts"] = self.tts.to_dict() if self.tts else None
            data["video"] = self.video.to_dict() if self.video else None
        return data

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<SceneLocale scene={self.scene_id} lang={self.language_code}>"
