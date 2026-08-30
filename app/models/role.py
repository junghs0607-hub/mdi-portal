"""Role model.

STEP 2 introduces two roles: USER and ADMIN. A user belongs to exactly one
role. Role names are persisted uppercase and used as the JWT ``role`` claim.
"""
from __future__ import annotations

from ..extensions import db


class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=False, default="")

    users = db.relationship("User", back_populates="role", lazy="dynamic")

    ROLE_USER = "USER"
    ROLE_ADMIN = "ADMIN"

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<Role {self.name}>"

    @staticmethod
    def default_names() -> list[str]:
        return [Role.ROLE_USER, Role.ROLE_ADMIN]
