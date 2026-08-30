"""System settings model (STEP 11).

Simple key/value store for admin-tunable platform settings (e.g. default
duration, default aspect ratio, feature toggles, brand names). Values are JSON
serialized so booleans/numbers/objects round-trip.
"""

from __future__ import annotations

import json
from datetime import datetime

from ..extensions import db


def _dumps(value) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _loads(raw: str):
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return raw


class SystemSetting(db.Model):
    __tablename__ = "system_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(120), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=False, default="")
    description = db.Column(db.String(255), nullable=False, default="")

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    @property
    def value_json(self):
        return _loads(self.value)

    @value_json.setter
    def value_json(self, value) -> None:
        self.value = _dumps(value)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "key": self.key,
            "value": self.value_json,
            "description": self.description,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<SystemSetting {self.key}>"


def get_setting(key: str, default=None):
    """Read a parsed system setting value (safe for non-admin callers)."""
    row = SystemSetting.query.filter_by(key=key).first()
    if row is None:
        return default
    return row.value_json


def set_setting(key: str, value, description: str = "") -> SystemSetting:
    """Create or update a system setting; commit and return it."""
    row = SystemSetting.query.filter_by(key=key).first()
    if row is None:
        row = SystemSetting(key=key)
        db.session.add(row)
    row.value = _dumps(value)
    if description:
        row.description = description
    db.session.commit()
    return row
