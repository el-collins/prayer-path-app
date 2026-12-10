from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(_env_file=None))) as value:
        yield value


def test_liveness_does_not_require_dependencies(client):
    with patch("app.services.health.psycopg.connect") as database:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "PrayerPath"}
    database.assert_not_called()


@pytest.mark.parametrize("database_ok,redis_ok", [(True, True), (False, True), (True, False)])
def test_readiness_reflects_both_dependencies(client, database_ok, redis_ok):
    with (
        patch(
            "app.services.health.HealthService.check_database",
            side_effect=None if database_ok else ConnectionError("private-database-password"),
        ),
        patch(
            "app.services.health.HealthService.check_redis",
            side_effect=None if redis_ok else ConnectionError("private-redis-password"),
        ),
    ):
        response = client.get("/api/v1/health/ready")
    ready = database_ok and redis_ok
    assert response.status_code == (200 if ready else 503)
    assert response.json() == {
        "status": "ready" if ready else "unavailable",
        "checks": {
            "database": "ok" if database_ok else "unavailable",
            "redis": "ok" if redis_ok else "unavailable",
        },
    }
    assert response.headers["cache-control"] == "no-store"
    assert "password" not in response.text


def test_cors_allows_configured_origin(client):
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    response = client.get("/api/v1/health", headers={"Origin": "https://untrusted.example"})
    assert "access-control-allow-origin" not in response.headers
