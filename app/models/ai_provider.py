"""AI Provider model.

A provider is an external LLM/video-gen service that the platform talks to.
Available provider keys:

    openai / google / anthropic / custom

Each provider may have many ``AIModel`` records. The provider's API key is
stored here. NOTE: this is an internal admin setting; in production you should
store the key encrypted or reference a secret manager.
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db

PROVIDER_KEYS = ("openai", "google", "anthropic", "custom")

# Default providers seeded on first boot with their default models.
DEFAULT_PROVIDERS = {
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-4o", "gpt-4o-mini"],
    },
    "google": {
        "name": "Google",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "models": ["gemini-1.5-pro", "gemini-1.5-flash"],
    },
    "anthropic": {
        "name": "Anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "models": ["claude-3-5-sonnet", "claude-3-5-haiku"],
    },
    "custom": {
        "name": "Custom",
        "base_url": "",
        "models": ["custom-model"],
    },
}


class AIProvider(db.Model):
    __tablename__ = "ai_providers"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    base_url = db.Column(db.String(255), nullable=False, default="")
    api_key = db.Column(db.String(512), nullable=False, default="")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_default = db.Column(db.Boolean, nullable=False, default=False)

    models = db.relationship(
        "AIModel",
        back_populates="provider",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    @property
    def default_model(self) -> "AIModel | None":
        """The active model marked default, else the first active one."""
        models = [m for m in self.models if m.is_active]
        if not models:
            return None
        for m in models:
            if m.is_default:
                return m
        return models[0]

    def to_dict(self, include_key: bool = False) -> dict:
        keys = [(m.name, m.display_name) for m in self.models]
        return {
            "id": self.id,
            "key": self.key,
            "name": self.name,
            "base_url": self.base_url,
            "api_key": self.api_key if include_key else "",
            "has_api_key": bool(self.api_key),
            "is_active": self.is_active,
            "is_default": self.is_default,
            "default_model": self.default_model.name if self.default_model else None,
            "models": [m.to_dict() for m in self.models],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<AIProvider {self.key}>"
