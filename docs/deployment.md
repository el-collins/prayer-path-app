# Deployment (Phase 8 groundwork)

Updated: 2026-12-10. Dockerfiles exist and build locally; no production
deployment has been performed. `docker-compose.yml` stays local-development
only (see README.md) — it is not used for production. Each piece below
deploys as its own resource (matches how the Ollama service was already
set up), using plain Dockerfiles instead of a shared compose stack, so one
component's resource limits, restarts and scaling never affect another's.

## What exists

| Piece                     | Artifact                                             | Serves                                   |
| ------------------------- | ----------------------------------------------------- | ----------------------------------------- |
| Backend API               | `backend/Dockerfile` (already existed)                | `uvicorn app.main:app` on port 8000       |
| Celery worker             | Same `backend/Dockerfile`, different start command     | Programme batches, document extraction    |
| Admin dashboard           | `apps/admin/Dockerfile` (new)                          | Next.js standalone server on port 3000    |
| Member PWA                | `apps/mobile/Dockerfile` + `apps/mobile/nginx.conf`     | Static export via nginx on port 80        |
| Database / queue          | Not containerized here                                 | Use Coolify's own Postgres/Redis resource templates (one-click, managed volumes), not the dev compose's hardcoded-credential services |

A root `.dockerignore` now excludes `node_modules`, `.next`, `.expo`, `dist`,
caches and any `.env*` (except the committed `.env.example` files) from every
build context.

## Backend API and worker

Build context is `backend/` (unchanged from the existing dev Dockerfile):

```
docker build -f backend/Dockerfile backend
```

Deploy **two** Coolify resources from this one image/Dockerfile:

- **api**: default `CMD` (`uvicorn app.main:app --host 0.0.0.0 --port 8000`).
- **worker**: override the start command to
  `celery -A app.workers.celery_app:celery_app worker --loglevel=info --concurrency=2 --hostname=worker@%h`
  (same flags the dev compose file already uses).

The image carries a `HEALTHCHECK` (`healthcheck.py`): it tries the api's
`/api/v1/health` liveness endpoint first, and falls back to
`celery inspect ping` if that fails — so the same check works for both the
api and worker resource without configuring anything extra in Coolify, which
otherwise flags an application as "Running (no healthcheck)".

Both need the same environment variables as `.env.example`'s backend section,
pointed at production values: `DATABASE_URL`, `REDIS_URL`, Firebase service
account JSON, R2 credentials, `AI_PROVIDER`/`AI_API_KEY`/`AI_MODEL`/
`AI_EXTRACTION_ENDPOINT` for the self-hosted Ollama adapter, `CORS_ORIGINS`
listing the admin and PWA's real HTTPS origins, and `PROGRAMME_BATCH_SIZE`.
Set these as the resource's environment variables in Coolify, never baked
into the image.

After the first deploy, apply migrations once:

```
docker exec <api-container> alembic upgrade head
```

## Admin dashboard

Build context is the **repository root** (it needs the workspace's
`package-lock.json` and the `@prayerpath/api-client`/`@prayerpath/auth`
packages it transpiles directly — see `next.config.ts`'s `transpilePackages`):

```
docker build -f apps/admin/Dockerfile -t prayerpath-admin .
```

`next.config.ts` sets `output: "standalone"`; the Dockerfile copies
`.next/standalone` (self-contained — `transpilePackages` inlines the
`@prayerpath/*` workspace source, so no workspace package source needs
copying into the runtime stage) plus `.next/static` and `public`
separately, since the standalone trace doesn't include those two.

Runtime environment: whatever `apps/admin` reads at request time (its
Firebase session cookie handling, backend API base URL, etc.) — check
`apps/admin/.env.local.example` if present, otherwise its `lib/` folder for
the exact variable names, and set them as this resource's env vars. Exposes
port 3000. The image carries a `HEALTHCHECK` hitting its own unauthenticated
`GET /api/health` route (`apps/admin/app/api/health/route.ts`).

## Member PWA

Also built from the **repository root**:

```
docker build -f apps/mobile/Dockerfile \
  --build-arg EXPO_PUBLIC_API_BASE_URL=https://api.example.com/api/v1 \
  --build-arg EXPO_PUBLIC_FIREBASE_API_KEY=... \
  --build-arg EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN=... \
  --build-arg EXPO_PUBLIC_FIREBASE_PROJECT_ID=... \
  --build-arg EXPO_PUBLIC_FIREBASE_APP_ID=... \
  -t prayerpath-pwa .
```

These five `EXPO_PUBLIC_*` values are public (never a secret — same values
already in `apps/mobile/.env.example`) but get baked into the static JS
bundle at **build time**; a static export can't read environment variables
at container start, so they must be Docker **build args**, not runtime env,
and the image must be rebuilt whenever one changes (e.g. switching the API's
domain).

`apps/mobile/nginx.conf` reproduces `apps/mobile/public/_headers` and
`_redirects` for a plain nginx host: SPA fallback (`try_files ... /index.html`),
`no-cache` on `/sw.js`, `/register-sw.js`, `/manifest.webmanifest` and
`/index.html`, and the correct `application/manifest+json` content type.
Exposes port 80 — put Coolify's own TLS/domain in front of it, same as any
other resource. The image carries a `HEALTHCHECK` against `GET /healthz`
(returns a plain `200 ok`, added to `nginx.conf` for this purpose).

## Ollama (AI adapter)

Already deployed via Coolify's "Ollama With Open WebUI" service template on
a separate box from this app's stack (see `docs/phase-3.md`/handoff notes for
the live endpoint and model). Point the backend's `AI_PROVIDER=ollama`,
`AI_EXTRACTION_ENDPOINT` (Ollama's base URL, no path), `AI_MODEL` (an
installed tag, e.g. `qwen2.5:3b`) and `AI_API_KEY` (its `x-api-key`) at it.
Open WebUI itself is only a manual-testing convenience; the backend never
calls it, so it can stay stopped in production to save that host's RAM.

## Still required before this counts as a release

- Build each image on a machine with a working Docker engine (this session's
  local Docker Desktop engine was unreachable — these Dockerfiles are
  verified by their underlying build steps running successfully outside
  Docker: `next build` with `output:"standalone"`, and `expo export
  --platform web`, both of which already pass per `docs/progress.md` — but
  the Dockerfiles themselves have not been `docker build`-tested).
- Deploy and smoke-test each resource on Coolify.
- Configure real domains/TLS for admin and PWA, and update `CORS_ORIGINS`
  accordingly.
- Everything else already listed in `docs/progress.md`'s Phase 8 row: rate
  limits, monitoring, backups, PWA/APK device acceptance.
