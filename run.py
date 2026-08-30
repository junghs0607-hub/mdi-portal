"""Development entrypoint.

Starts the Flask built-in server bound to ``0.0.0.0`` so it is reachable from
the Arena live-preview host. For production, prefer ``wsgi.py`` + gunicorn.
"""
import os

from app import create_app

# Load config from .env / environment.
from app.config import config_by_name

app = create_app()


def _port():
    return int(os.getenv("APP_PORT", "8000"))


if __name__ == "__main__":
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = _port()
    debug = os.getenv("FLASK_DEBUG", "1") == "1"
    app.run(host=host, port=port, debug=debug)
