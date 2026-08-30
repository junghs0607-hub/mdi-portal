"""STEP 1 smoke tests: app boots and can talk to PostgreSQL."""

import pytest


def test_index_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "AI Video Platform" in response.get_data(as_text=True)


def test_health_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "ok"
    assert payload["database"]["connected"] is True
    assert payload["database"]["dialect"] == "postgresql"


def test_api_info(client):
    response = client.get("/api/info")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["service"] == "ai-video"
