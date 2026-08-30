"""Admin system log model (STEP 11).

Records auditable events (job lifecycle, admin CRUD, render failures) so an ADM
dashboard can show recent activity. Writes are fire-and-forget: a failed write
never breaks the caller.
"""

from __future__ import annotations

from datetime import datetime

from ..extensions import db

# Log levels.
LOG_LEVELS = ("info", "warning", "error")


class AdminLog(db.Model):
    __tablename__ = "admin_logs"

    id = db.Column(db.Integer, primary_key=True)
    level = db.Column(db.String(20), nullable=False, default="info")
    scope = db.Column(db.String(80), nullable=False, default="system")
    message = db.Column(db.Text, nullable=False, default="")

    # Actor (nullable — system events have no actor).
    actor_id = db.Column(db.Integer, nullable=True)
    actor_email = db.Column(db.String(255), nullable=False, default="")

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "level": self.level,
            "scope": self.scope,
            "message": self.message,
            "actor_id": self.actor_id,
            "actor_email": self.actor_email,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<AdminLog {self.level} {self.scope}>"


def log_admin_event(
    message: str,
    *,
    level: str = "info",
    scope: str = "system",
    actor_id: int | None = None,
    actor_email: str = "",
) -> None:
    """Best-effort append of an audit log entry. Never raises."""
    try:
        if level not in LOG_LEVELS:
            level = "info"
        db.session.add(
            AdminLog(
                level=level,
                scope=scope[:80] or "system",
                message=message[:2000] or "",
                actor_id=actor_id,
                actor_email=actor_email[:255] or "",
            )
        )
        db.session.commit()
    except Exception:  # noqa: BLE001 - logs must never break the caller
        try:
            db.session.rollback()
        except Exception:  # noqa: BLE001
            pass
