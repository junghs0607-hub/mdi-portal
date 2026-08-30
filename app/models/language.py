"""Language model (STEP 12).

A supported output language for localized video versions. Seeded with seven
languages:

    한국어 / English / 日本語 / 中文 / Español / Français / Deutsch

Each language carries its BCP-47 ``locale`` and per-language TTS defaults (the
master project TTS settings are overridden by these when generating a localized
version).
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db

# (code, name, native_name, locale, is_active, is_default)
SUPPORTED_LANGUAGES = (
    ("ko", "Korean", "한국어", "ko-KR", True, True),
    ("en", "English", "English", "en-US", True, False),
    ("ja", "Japanese", "日本語", "ja-JP", True, False),
    ("zh", "Chinese", "中文", "zh-CN", True, False),
    ("es", "Spanish", "Español", "es-ES", True, False),
    ("fr", "French", "Français", "fr-FR", True, False),
    ("de", "German", "Deutsch", "de-DE", True, False),
)

LANGUAGE_CODES = tuple(code for code, *_ in SUPPORTED_LANGUAGES)
DEFAULT_LANGUAGE = "ko"


class Language(db.Model):
    __tablename__ = "languages"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    native_name = db.Column(db.String(60), nullable=False, default="")
    locale = db.Column(db.String(20), nullable=False, default="")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_default = db.Column(db.Boolean, nullable=False, default=False)

    # Per-language TTS defaults (used when building a locale version).
    tts_provider = db.Column(db.String(40), nullable=False, default="local")
    tts_model = db.Column(db.String(120), nullable=False, default="")
    tts_voice = db.Column(db.String(120), nullable=False, default="")
    tts_speed = db.Column(db.Float, nullable=False, default=1.0)
    tts_pitch = db.Column(db.Float, nullable=False, default=1.0)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def tts_defaults(self) -> dict:
        return {
            "provider": self.tts_provider or "local",
            "model": self.tts_model or "",
            "voice": self.tts_voice or "",
            "language": self.code,
            "speed": self.tts_speed or 1.0,
            "pitch": self.tts_pitch or 1.0,
        }

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "native_name": self.native_name,
            "locale": self.locale,
            "is_active": self.is_active,
            "is_default": self.is_default,
            "tts": self.tts_defaults(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<Language {self.code} {self.native_name}>"
