# Phase 8 — Release hardening

Updated: 2026-12-10. In progress; this report covers only what has landed so
far (Docker healthchecks, basic rate limiting and request logging, a Firebase
credential fix found during deployment). Security, monitoring, backups and
device/APK acceptance remain open — see Acceptance still required.

## Implemented

- **Docker healthchecks**, added after Coolify reported "Running (no
  healthcheck)" for the PWA on a real deploy attempt:
  - `backend/Dockerfile`: `backend/healthcheck.py` probes the api's
    `/api/v1/health` liveness endpoint first, and falls back to
    `celery inspect ping` if that fails — one script works for both the api
    and worker resources (same image, different start command), so Coolify
    needs no extra per-resource healthcheck configuration.
  - `apps/admin/Dockerfile`: a new unauthenticated
    `GET /api/health` route (`apps/admin/app/api/health/route.ts`), probed
    with a plain Node `http.get` (no extra dependency).
  - `apps/mobile/Dockerfile` (PWA): a new `GET /healthz` location in
    `nginx.conf` returning a plain `200 ok`, probed with `wget` (already in
    the `nginx:alpine` base image).
- **Firebase service-account parsing now accepts base64**
  (`app/services/identity.py`'s new `parse_service_account`): found while the
  user was deploying to Coolify and base64-encoded
  `FIREBASE_SERVICE_ACCOUNT_JSON` (`base64 -w0`) to avoid Coolify's env-var UI
  mangling a raw multiline JSON value. The code previously only accepted raw
  JSON (`json.loads` directly); it now tries raw JSON first and falls back to
  base64-decoding, so either form works without the deployer needing to know
  which one the backend expects.
- **Rate limiting**: `RateLimiter` (`app/core/rate_limit.py`), a small,
  dependency-free, in-memory fixed-window limiter keyed by client IP, wired
  into `create_app()` as a middleware when `RATE_LIMIT_ENABLED=true`
  (default `false`, so existing behavior and every prior test is unchanged
  unless explicitly turned on). `slowapi` was tried first and removed: its
  `SlowAPIMiddleware` auto-detects the current route by walking `app.routes`
  and checking `hasattr(route, "endpoint")`, but this project's installed
  FastAPI version wraps included routers in a different internal object
  (`_IncludedRouter`) that has no `.endpoint` attribute — so slowapi silently
  treated every request as unmatched and exempt, enforcing nothing. A plain
  custom limiter avoids depending on FastAPI's routing internals at all.
  Single-process only (in-memory): documented as a known limitation, not a
  bug, since there is no shared store (Redis) wired in for it yet.
- **Request logging**: a middleware in `create_app()` logs
  `method`, `path`, `status` and `duration_ms` for every request via a new
  `app.request` logger, in the same `key=value` single-line style the
  service layer already uses (e.g. `programme_batch_failed batch_id=...`).
  `app/core/logging.py`'s `configure_logging(settings)` sets the root
  logger's level and format from the new `LOG_LEVEL` setting (default
  `INFO`); it is called once per `create_app()`, and is itself idempotent
  (`logging.basicConfig` no-ops once a handler exists, though the level is
  still re-applied on every call).
- New settings: `LOG_LEVEL`, `RATE_LIMIT_ENABLED`, `RATE_LIMIT_PER_MINUTE`
  (`.env.example` updated to match).

## Scope boundary

- Rate limiting is per-process, per-IP, fixed-window — not distributed. A
  Coolify deployment scaled to more than one api container would let each
  instance enforce its own independent limit rather than one shared one.
  Moving to a Redis-backed limiter (the broker is already there) would close
  this gap, but was judged unnecessary for a single-instance deployment,
  which is what this phase actually targets.
- No endpoint has its own stricter limit yet — one global
  `RATE_LIMIT_PER_MINUTE` applies to every route uniformly. Tightening
  specific expensive endpoints (export/batch creation, document upload)
  individually is not implemented.
- Request logging is unstructured text (`key=value` pairs in one line), not
  JSON — matches the existing service-layer logging convention rather than
  introducing a second format. No log shipping/aggregation is configured.
- No monitoring/alerting, backup strategy, or additional security hardening
  (beyond what Phases 0–7 already had) exists yet; these remain open, see
  below.

## Local verification

- Backend suite: **112 passed, 4 skipped** (same unchanged skip reasons).
  New coverage: `test_identity.py` (3 tests: raw JSON, base64-encoded JSON,
  and a rejected garbage value) and `test_rate_limit.py` (2 tests: disabled
  by default allows many requests; enabled with a limit of 3/minute returns
  exactly 3×200 then 2×429 across 5 requests).
- Backend Ruff and mypy (40 source files) passed.
- `npm run build:admin` passed, confirming the new `/api/admin/health` route
  compiles and is listed in the build's route table.

## Acceptance still required

- The user is deploying the current images to Coolify directly and will
  report back any errors; no `docker build`/deploy has been run from this
  session itself.
- No live healthcheck has been observed passing in Coolify yet — only the
  underlying HTTP/process checks were verified to return the right status
  locally (`curl`-equivalent checks were not run against a built image, since
  Docker's engine is still unreachable here).
- Monitoring/alerting, a documented Postgres backup approach, and
  PWA/APK device acceptance are all still outstanding from Phase 8's scope
  per `docs/progress.md`.
- A per-endpoint or Redis-backed rate limit has not been built; only the
  single global in-memory limit described above.
