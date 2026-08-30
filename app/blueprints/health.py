"""Health check endpoint.

``GET /api/health`` verifies the application and its PostgreSQL connection and
returns a small JSON payload. This is the primary STEP 1 success signal: the
project runs AND the database connection works.
"""
import time

from flask import Blueprint, current_app, jsonify
from sqlalchemy import text

from ..extensions import db

health_bp = Blueprint("health", __name__)

# Convenient alias used by external load balancers / monit.
health_api = health_bp

_started_at = time.time()


def _check_database():
    """Run a trivial query to confirm the DB connection is alive."""
    result = db.session.execute(text("SELECT 1"))
    value = result.scalar()
    return value == 1


@health_bp.route("/api/health", methods=["GET"])
def health():
    db_ok = False
    db_error = None
    try:
        db_ok = _check_database()
    except Exception as exc:  # noqa: BLE001 - surface any DB failure clearly
        db_error = str(exc)

    status = "ok" if db_ok else "degraded"
    http_code = 200 if db_ok else 503

    return (
        jsonify(
            {
                "status": status,
                "service": "ai-video",
                "version": _version(),
                "uptime_seconds": round(time.time() - _started_at, 2),
                "database": {
                    "connected": db_ok,
                    "dialect": db.engine.dialect.name if db_ok else None,
                    "error": db_error,
                },
            }
        ),
        http_code,
    )


def _version():
    return current_app.config.get("APP_VERSION", "0.1.0")
