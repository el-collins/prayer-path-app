import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

import psycopg
from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.core.config import Settings
from app.schemas.health import DependencyStatus, Readiness

logger = logging.getLogger(__name__)


class HealthService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def check_database(self) -> None:
        # The health probe needs no ORM models or migrations to run SELECT 1.
        dsn = self.settings.database_url.get_secret_value().replace(
            "postgresql+psycopg://", "postgresql://", 1
        )
        timeout = self.settings.dependency_timeout_seconds
        with psycopg.connect(
            dsn, connect_timeout=timeout, options=f"-c statement_timeout={timeout * 1000}"
        ) as connection:
            connection.execute("SELECT 1").fetchone()

    def check_redis(self) -> None:
        with Redis.from_url(
            self.settings.redis_url.get_secret_value(),
            socket_connect_timeout=self.settings.dependency_timeout_seconds,
            socket_timeout=self.settings.dependency_timeout_seconds,
            retry=Retry(NoBackoff(), 0),
            retry_on_timeout=False,
        ) as client:
            if not client.ping():
                raise ConnectionError("Redis did not acknowledge PING")

    @staticmethod
    def _probe(check: Callable[[], None], dependency: str) -> Literal["ok", "unavailable"]:
        try:
            check()
        except Exception:
            # Driver messages may contain credentials or internal hostnames.
            logger.warning("Dependency check failed: %s", dependency)
            return "unavailable"
        return "ok"

    def readiness(self) -> Readiness:
        with ThreadPoolExecutor(max_workers=2) as executor:
            database = executor.submit(self._probe, self.check_database, "database")
            redis = executor.submit(self._probe, self.check_redis, "redis")
            checks = DependencyStatus(database=database.result(), redis=redis.result())
        status: Literal["ready", "unavailable"] = (
            "ready" if checks.database == checks.redis == "ok" else "unavailable"
        )
        return Readiness(status=status, checks=checks)
