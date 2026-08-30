"""Scene TTS model.

Stores a per-scene text-to-speech generation plus its measured audio length.

Settings (STEP 7):
    provider / model / voice / language / speed / pitch

``audio_bytes`` holds the raw audio payload so the platform can serve it back;
``duration_seconds`` is the *actual* length of the generated audio.
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db

# The six TTS settings.
TTS_SETTINGS_KEYS = ("provider", "model", "voice", "language", "speed", "pitch")


class SceneTTS(db.Model):
    __tablename__ = "scene_tts"

    id = db.Column(db.Integer, primary_key=True)
    scene_id = db.Column(
        db.Integer, db.ForeignKey("scenes.id"), nullable=False, unique=True, index=True
    )
    scene = db.relationship("Scene", back_populates="tts")

    # --- Settings ---------------------------------------------------------
    provider = db.Column(db.String(40), nullable=False, default="local")
    model = db.Column(db.String(120), nullable=False, default="")
    voice = db.Column(db.String(120), nullable=False, default="")
    language = db.Column(db.String(20), nullable=False, default="ko")
    speed = db.Column(db.Float, nullable=False, default=1.0)
    pitch = db.Column(db.Float, nullable=False, default=1.0)

    # --- Audio ------------------------------------------------------------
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

    def to_dict(self, include_audio_size: bool = False) -> dict:
        data = {
            "id": self.id,
            "scene_id": self.scene_id,
            "scene_number": self.scene.scene_number if self.scene else None,
            **self.settings_dict(),
            "audio_format": self.audio_format,
            "audio_bytes_size": len(self.audio_bytes) if self.audio_bytes else 0,
            "has_audio": bool(self.audio_bytes),
            "duration_seconds": self.duration_seconds,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        return data

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<SceneTTS scene={self.scene_id} provider={self.provider}>"
