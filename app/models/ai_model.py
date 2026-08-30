"""AI Model model.

A model belongs to a provider. ``name`` is the machine identifier sent to the
provider; ``display_name`` is human-friendly.
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db


class AIModel(db.Model):
    __tablename__ = "ai_models"

    id = db.Column(db.Integer, primary_key=True)
    provider_id = db.Column(
        db.Integer, db.ForeignKey("ai_providers.id"), nullable=False, index=True
    )
    provider = db.relationship("AIProvider", back_populates="models")

    name = db.Column(db.String(120), nullable=False)
    display_name = db.Column(db.String(160), nullable=False, default="")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_default = db.Column(db.Boolean, nullable=False, default=False)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "provider_id": self.provider_id,
            "provider_key": self.provider.key if self.provider else None,
            "name": self.name,
            "display_name": self.display_name,
            "is_active": self.is_active,
            "is_default": self.is_default,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<AIModel {self.name} provider={self.provider_id}>"
