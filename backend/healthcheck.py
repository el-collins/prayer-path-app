"""Docker HEALTHCHECK for the shared api/worker image.

The api process serves HTTP; the worker process does not, so this probes
whichever applies and exits non-zero only if neither responds.
"""

import subprocess
import sys
import urllib.request


def api_healthy() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health", timeout=2):
            return True
    except Exception:
        return False


def worker_healthy() -> bool:
    try:
        result = subprocess.run(
            [
                "celery",
                "-A",
                "app.workers.celery_app:celery_app",
                "inspect",
                "ping",
                "--timeout",
                "5",
            ],
            capture_output=True,
            timeout=7,
        )
        return result.returncode == 0
    except Exception:
        return False


if __name__ == "__main__":
    sys.exit(0 if (api_healthy() or worker_healthy()) else 1)
