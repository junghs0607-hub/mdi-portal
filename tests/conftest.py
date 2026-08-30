"""Test fixtures.

To run tests you need a PostgreSQL database. This fixture automatically spins up
a throwaway PostgreSQL instance using the ``pgserver`` package (bundled
PostgreSQL binaries) when no ``DATABASE_URL`` is set. You can alternatively
point the tests at a real PostgreSQL by exporting ``DATABASE_URL``:

    DATABASE_URL=postgresql://user:pass@host:5432/db pytest

``pgserver`` is a *test-only* convenience; it is NOT required at runtime.
"""
import os
import shutil
import tempfile

import pytest


def _ensure_pgserver():
    """Import pgserver or raise a helpful error."""
    try:
        import pgserver
        return pgserver
    except ImportError as exc:  # pragma: no cover - only hit without pgserver
        raise RuntimeError(
            "No DATABASE_URL set and 'pgserver' is not installed. "
            "Install test dependencies (pip install -r requirements-dev.txt) "
            "or export DATABASE_URL to a running PostgreSQL."
        ) from exc


@pytest.fixture(scope="session")
def database_uri():
    """Return a PostgreSQL connection URI for the test database.

    Uses an existing ``DATABASE_URL`` if provided, otherwise provisions a
    throwaway PostgreSQL via pgserver.
    """
    explicit = os.getenv("DATABASE_URL")
    if explicit:
        yield explicit
        return

    pgserver = _ensure_pgserver()
    pgdata = os.path.join(tempfile.gettempdir(), "ai-video-test-pgdata")
    shutil.rmtree(pgdata, ignore_errors=True)
    os.makedirs(pgdata, exist_ok=True)

    server = pgserver.get_server(pgdata, cleanup_mode="stop")
    base_uri = server.get_uri("postgres")

    # Create a dedicated test database (name cannot be 'postgres' for clarity).
    conn_uri_for_create = base_uri
    # pgserver default user is 'postgres' with no password. We operate on the
    # 'postgres' maintenance DB, then point the app at it.
    yield base_uri

    # Cleanup happens when server.stop() is called or process exits.
    try:
        server.stop()
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture(scope="session")
def app(database_uri):
    """Create the Flask app configured against the test database."""
    from app import create_app
    from app.config import TestingConfig

    class _TestConfig(TestingConfig):
        SQLALCHEMY_DATABASE_URI = database_uri

    application = create_app(_TestConfig)
    yield application


@pytest.fixture
def client(app):
    return app.test_client()
