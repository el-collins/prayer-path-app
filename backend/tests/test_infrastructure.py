import os

import pytest

from app.core.config import Settings
from app.services.health import HealthService

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_INTEGRATION_TESTS") != "1",
        reason="Set RUN_INTEGRATION_TESTS=1 with PostgreSQL, Redis and worker running",
    ),
]


def test_live_database_and_redis():
    result = HealthService(Settings()).readiness()
    assert result.status == "ready", result.model_dump()


def test_live_worker_round_trip():
    from app.workers.celery_app import celery_app

    result = celery_app.send_task("prayerpath.ping")
    try:
        assert result.get(timeout=20) == "pong"
    finally:
        result.forget()
