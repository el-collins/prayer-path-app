from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_rate_limit_disabled_by_default_allows_many_requests():
    with TestClient(create_app(Settings(_env_file=None))) as client:
        for _ in range(10):
            assert client.get("/api/v1/health").status_code == 200


def test_rate_limit_enabled_returns_429_after_the_configured_limit():
    settings = Settings(_env_file=None, rate_limit_enabled=True, rate_limit_per_minute=3)
    with TestClient(create_app(settings)) as client:
        statuses = [client.get("/api/v1/health").status_code for _ in range(5)]
        assert statuses.count(200) == 3
        assert statuses.count(429) == 2
