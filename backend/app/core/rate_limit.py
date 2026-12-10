import time
from threading import Lock


class RateLimiter:
    """Fixed-window per-key limiter, in memory for a single process.

    A dependency such as slowapi was tried first, but its route-introspection
    does not recognize this FastAPI version's included-router wrapper and
    silently exempts every route; a small dependency-free limiter avoids that
    fragility. Single-process only: a multi-instance deployment would need a
    shared store (e.g. Redis) instead.
    """

    def __init__(self, limit: int, window_seconds: float = 60.0):
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = {}
        self._lock = Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            hits = self._hits.setdefault(key, [])
            while hits and hits[0] < cutoff:
                hits.pop(0)
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True
