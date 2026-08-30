"""JWT token blocklist.

Stores revoked (logged-out) token identifiers so that logout is real: after a
token is revoked, it can no longer be used even if it has not expired.
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db


class TokenBlocklist(db.Model):
    __tablename__ = "token_blocklist"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(40), unique=True, nullable=False, index=True)
    token_type = db.Column(db.String(20), nullable=False)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<TokenBlocklist {self.jti}>"
