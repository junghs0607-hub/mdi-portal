"""Locale TTS model (STEP 12).

Per-scene, per-language text-to-speech generation. Mirrors ``SceneTTS`` but is
keyed to a ``SceneLocale`` so multiple languages coexist per scene.
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db


class LocaleTTS(db.Model):
    __tablename__ = "locale_tts"

    id = db.Column(db.Integer, primary_key=True)
    scene_locale_id = db.Column(
        db.Integer,
        db.ForeignKey("scene_locales.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    scene_locale = db.relationship("SceneLocale", back_populates="tts")

    provider = db.Column(db.String(40), nullable=False, default="local")
    model = db.Column(db.String(120), nullable=False, default="")
    voice = db.Column(db.String(120), nullable=False, default="")
    language = db.Column(db.String(20), nullable=False, default="ko")
    speed = db.Column(db.Float, nullable=False, default=1.0)
    pitch = db.Column(db.Float, nullable=False, default=1.0)

    audio_format = db.Column(db.String(20), nullable=False, default="wav")
    audio_bytes = db.Column(db.LargeBinary, nullable=True)
    duration_seconds = db.Column(db.Float, nullable=False, default=0.0)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def settings_dict(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "voice": self.voice,
            "language": self.language,
            "speed": self.speed,
            "pitch": self.pitch,
        }

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "scene_locale_id": self.scene_locale_id,
            "scene_id": self.scene_locale.scene_id if self.scene_locale else None,
            "scene_number": self.scene_locale.scene.scene_number if self.scene_locale and self.scene_locale.scene else None,
            **self.settings_dict(),
            "audio_format": self.audio_format,
            "audio_bytes_size": len(self.audio_bytes) if self.audio_bytes else 0,
            "has_audio": bool(self.audio_bytes),
            "duration_seconds": self.duration_seconds,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<LocaleTTS scene_locale={self.scene_locale_id} lang={self.language}>"
