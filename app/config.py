"""Application configuration, read from environment variables.

Values come from:
    1. Real environment variables (highest priority)
    2. A `.env` file in the project root (loaded by python-dotenv)

A single ``DATABASE_URL`` is the source of truth for PostgreSQL. If you would
rather configure the database piece by piece (host/port/name/user/password),
those individual variables are supported too and are assembled into a URI.
"""
import os
from datetime import timedelta

from dotenv import load_dotenv

# Load `.env` from the project root (one directory above this package).
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_BASE_DIR, ".env"))


def _sqlite_uri(path: str) -> str:
    """Build a SQLAlchemy ``sqlite:///`` URI from a filesystem path.

    Relative paths are anchored at the project root so the database file
    location does not depend on the current working directory. The parent
    directory is created if missing.
    """
    if not os.path.isabs(path):
        path = os.path.abspath(os.path.join(_BASE_DIR, path))
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    # Normalize to forward slashes:
    #   POSIX:   /var/x.db      -> sqlite:////var/x.db
    #   Windows: C:/x/y.db      -> sqlite:///C:/x/y.db
    return "sqlite:///" + path.replace("\\", "/")


def _build_database_uri() -> str:
    """Build the database URI from the environment.

    Supported backends: PostgreSQL (default) and SQLite (file, no server).

    Priority:
        1. DATABASE_URL  (explicit, recommended; ``postgresql://`` or ``sqlite://``)
        2. SQLITE_PATH   (file path; a ``sqlite:///`` URI is built from it)
        3. Assembled from DB_HOST / DB_PORT / DB_NAME / DB_USER / DB_PASSWORD
    """
    explicit = os.getenv("DATABASE_URL")
    if explicit:
        return explicit

    sqlite_path = os.getenv("SQLITE_PATH")
    if sqlite_path:
        return _sqlite_uri(sqlite_path)

    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "aivideo")
    user = os.getenv("DB_USER", "aivideo")
    password = os.getenv("DB_PASSWORD", "aivideo_password")

    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


def _engine_options(uri: str) -> dict:
    """Dialect-appropriate SQLAlchemy engine options.

    SQLite: no server-side pool tuning; connections must be shareable across
    Flask/worker threads. PostgreSQL: bounded queue pool + pre-ping.
    """
    if uri.startswith("sqlite"):
        return {
            "pool_pre_ping": True,
            "connect_args": {"check_same_thread": False},
        }
    return {
        "pool_pre_ping": True,
        "pool_size": 5,
        "max_overflow": 5,
        "pool_timeout": 10,
    }


class Config:
    """Base configuration."""

    # --- Application ------------------------------------------------------
    # >= 32 bytes so the HMAC-SHA256 key meets the recommended length.
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me-0123456789abcdef")
    APP_VERSION = os.getenv("APP_VERSION", "0.2.0")
    ENV_LABEL = os.getenv("FLASK_ENV", "development")
    JSON_SORT_KEYS = False

    # --- Authentication (JWT) ----------------------------------------------
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_EXPIRES_MINUTES", "30"))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv("JWT_REFRESH_EXPIRES_DAYS", "7"))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"
    JWT_IDENTITY_CLAIM = "sub"

    # --- Initial admin (seeded only if no admin exists) --------------------
    INITIAL_ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@example.com")
    INITIAL_ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
    INITIAL_ADMIN_NAME = os.getenv("ADMIN_NAME", "관리자")

    # --- Jobs (STEP 10) ---------------------------------------------------
    # If JOBS_BLOCKING=1 (or the env var), jobs run synchronously in the
    # request thread instead of on a worker pool. Tests enable this for
    # deterministic assertions.
    JOBS_BLOCKING = os.getenv("JOBS_BLOCKING", "0") == "1"
    JOBS_MAX_WORKERS = max(1, int(os.getenv("JOB_MAX_WORKERS", "2")))

    # --- Database ---------------------------------------------------------
    # PostgreSQL by default; SQLite (file) is supported via DATABASE_URL or
    # SQLITE_PATH (see _build_database_uri / _sqlite_uri).
    SQLALCHEMY_DATABASE_URI = _build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Fail loudly rather than silently masking connection problems in STEP 1.
    SQLALCHEMY_ENGINE_OPTIONS = _engine_options(SQLALCHEMY_DATABASE_URI)


class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True


class ProductionConfig(Config):
    """Production configuration."""
    DEBUG = False


class TestingConfig(Config):
    """Test configuration (uses a throwaway PostgreSQL database)."""
    TESTING = True
    DEBUG = False
    # Run jobs synchronously so tests are deterministic (no worker threads).
    JOBS_BLOCKING = True
    # Run locale jobs synchronously too (STEP 12).
    LOCALE_BLOCKING = True


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
