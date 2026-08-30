"""Versioned API blueprint.

STEP 1 exposes a lightweight ``/api/info`` endpoint describing the service.
Further API endpoints (projects, videos, jobs, etc.) will be added in later
steps under this blueprint.
"""
from flask import Blueprint, current_app, jsonify

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/info", methods=["GET"])
def info():
    return jsonify(
        {
            "service": "ai-video",
            "version": current_app.config.get("APP_VERSION", "0.1.0"),
            "environment": current_app.config.get("ENV_LABEL", "development"),
            "description": "AI Video Platform",
        }
    )
