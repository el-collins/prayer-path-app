"""Check running Phase 0 services without installing additional dependencies."""

import argparse
import json
import sys
import time
from collections.abc import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import urlopen


def read_url(url: str) -> bytes:
    with urlopen(url, timeout=5) as response:
        return response.read()


def check_api(base: str) -> None:
    liveness = json.loads(read_url(f"{base}/health"))
    readiness = json.loads(read_url(f"{base}/health/ready"))
    if liveness.get("status") != "ok" or readiness != {
        "status": "ready",
        "checks": {"database": "ok", "redis": "ok"},
    }:
        raise ValueError("API or dependencies are not ready")


def check_admin(base: str) -> None:
    html = read_url(base).decode()
    if (
        "PrayerPath" not in html
        or "Sign in with your administrator account" not in html
    ):
        raise ValueError("Expected PrayerPath administration page")


def check_pwa(base: str) -> None:
    html = read_url(base).decode()
    if "PrayerPath" not in html or "manifest.webmanifest" not in html:
        raise ValueError("Expected PrayerPath PWA HTML and manifest link")
    manifest = json.loads(read_url(urljoin(base, "/manifest.webmanifest")))
    if manifest.get("name") != "PrayerPath" or manifest.get("display") != "standalone":
        raise ValueError("Expected installable PrayerPath manifest")
    if not manifest.get("icons"):
        raise ValueError("PWA manifest has no icons")
    for icon in manifest["icons"]:
        data = read_url(urljoin(base, icon["src"]))
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("PWA icon did not return a PNG")
    if b"addEventListener" not in read_url(urljoin(base, "/sw.js")):
        raise ValueError("Service worker is not served as JavaScript")
    if b"offline" not in read_url(urljoin(base, "/offline.html")).lower():
        raise ValueError("Offline page is missing")


def run_check(name: str, check: Callable[[], None], wait_seconds: int) -> bool:
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            check()
            print(f"{name}: passed")
            return True
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as error:
            if time.monotonic() >= deadline:
                print(f"{name}: failed ({error})")
                return False
            time.sleep(1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=("all", "api", "clients"), default="all")
    parser.add_argument("--api-url", default="http://localhost:8000/api/v1")
    parser.add_argument("--admin-url", default="http://localhost:3000")
    parser.add_argument("--pwa-url", default="http://localhost:8081")
    parser.add_argument("--wait-seconds", type=int, default=0)
    args = parser.parse_args()
    checks: dict[str, Callable[[], None]] = {}
    if args.scope in {"all", "api"}:
        checks["API, PostgreSQL and Redis"] = lambda: check_api(
            args.api_url.rstrip("/")
        )
    if args.scope in {"all", "clients"}:
        checks["Admin"] = lambda: check_admin(args.admin_url)
        checks["Member PWA"] = lambda: check_pwa(args.pwa_url)
    results = [
        run_check(name, check, args.wait_seconds) for name, check in checks.items()
    ]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
