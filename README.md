# PrayerPath

A free prayer programme app for Android and the web, with a separate administration dashboard. The member web app is a PWA that iPhone users can add to their Home Screen. Android users can also install a directly distributed APK.

The product brief is [PROJECT.md](PROJECT.md). See the [build progress tracker](docs/progress.md) for implementation and acceptance status. Foundation, accounts, guide/category management, private PDF uploads, extraction/OCR, review, publication, original-source programme creation and daily reading code are implemented. Programmes preserve prayer wording and source references, with random or balanced arrangement and explicit daily completion. Live-service checks and current frontend builds remain pending. Background programme batches, AI/hybrid generation and exports are next. The AI provider decision is deferred; the adapter contract and manual review path are available. See [Phase 3](docs/phase-3.md) and [Phase 4](docs/phase-4.md).

## Workspace

| Directory                | Purpose                                                           |
| ------------------------ | ----------------------------------------------------------------- |
| `apps/mobile`            | Expo Router app; Android, iOS development and installable web PWA |
| `apps/admin`             | Next.js App Router administration shell                           |
| `packages/api-client`    | Shared typed health/account clients and Node tests                |
| `packages/auth`          | Shared Firebase authentication helpers                            |
| `backend`                | FastAPI, PostgreSQL connectivity, Celery, Python checks           |
| `assets/brand`           | Generated PrayerPath logo and app icon                            |
| `infrastructure/scripts` | Local verification helpers                                        |
| `docs`                   | Architecture, PWA distribution and phase report                   |

## Prerequisites

- Node.js 24 and npm 11.
- Python 3.12 and uv.
- Docker Desktop running Linux containers with Docker Compose 2.24 or newer.
- An Android device/emulator for native verification. iOS native builds require macOS or a remote build service; iPhone users can use the PWA.

On Windows, use Git Bash. Commands below run from the repository root unless a directory is specified.

## First setup

```bash
cp .env.example .env
cp apps/admin/.env.example apps/admin/.env.local
cp apps/mobile/.env.example apps/mobile/.env
npm install
uv sync --locked --project backend
```

Run `npm install` once to resolve the new Phase 1 Firebase/SecureStore dependencies
and update `package-lock.json`. Afterward, use `npm ci` for repeatable installations.
Python dependencies are locked in `backend/uv.lock`.

Follow [Firebase setup](docs/firebase-setup.md) to configure sign-in and create the
first administrator. Health endpoints work without Firebase; account endpoints
require a valid identity and migrated database. There is no mock sign-in or
authentication bypass. Configure private PDF storage using [R2 setup](docs/r2-setup.md). AI configuration is optional for extraction; see [Phase 3 setup](docs/phase-3.md).

## Start with Docker

```bash
docker compose up --build --wait api worker
docker compose run --rm api alembic upgrade head
docker compose --profile monitoring up -d flower
```

This starts PostgreSQL, Redis, the API and Celery worker; the second command starts Flower. Persistent data uses named Docker volumes. `docker compose down` stops services without deleting those volumes.

| Service                  | URL                                       |
| ------------------------ | ----------------------------------------- |
| API liveness             | http://localhost:8000/api/v1/health       |
| API dependency readiness | http://localhost:8000/api/v1/health/ready |
| OpenAPI documentation    | http://localhost:8000/docs                |
| Flower                   | http://localhost:5555                     |

The Compose file is for local development. Database, Redis and Flower ports bind to loopback. Production credentials, TLS and deployment hardening come later.

## Start each application independently

`npm run dev` starts the member PWA on http://localhost:8081. The API runs
separately; account data needs a running API and migrated database. The admin
site redirects signed-out visitors to its sign-in page.

Run these in separate terminals:

```bash
npm run dev:admin
npm run dev:mobile
npm run dev:pwa
```

Admin uses port 3000. Expo mobile and PWA development share Metro on port 8081, so normally run one Expo command and use its terminal shortcuts to open the desired client.

If port 8081 is already occupied, open the existing PrayerPath server or choose
another port:

```bash
npm run dev -- --port 8082
```

For API requests on that port, include `http://localhost:8082` in the
backend's `CORS_ORIGINS` and restart the API.

If Metro stalls on your machine, limit its workers with
`npm run dev -- --port 8082 --max-workers 1`. Phase 0 production exports were verified
with `npm run export --workspace @prayerpath/mobile -- --platform all --max-workers 1`.
For a web-only export with that limit, use
`npm run build:pwa --workspace @prayerpath/mobile -- --max-workers 1`.

To run the backend on the host, start only the dependencies first:

```bash
docker compose up -d postgres redis
cd backend
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second backend terminal:

```bash
uv run celery -A app.workers.celery_app:celery_app worker --loglevel=info
```

On Windows use the Docker worker. `--pool=solo` may be used for a local smoke check, but Windows is not the production worker platform. Do not run the host API and Compose API on the same port simultaneously.

Phase 1 adds migration `0001_accounts_categories`: users, prayer categories,
administrative audit records and ten initial categories. Apply it explicitly with
Alembic before using account endpoints. API startup does not alter the schema.

### Connecting a physical phone

Set `EXPO_PUBLIC_API_BASE_URL` in `apps/mobile/.env` to `http://YOUR_LAN_IP:8000/api/v1`, then restart Expo. `localhost` on a phone refers to that phone. For the Android emulator use `http://10.0.2.2:8000/api/v1`.

For LAN access to the Compose API, start it with `API_BIND_HOST=0.0.0.0 docker compose up -d api`; for the host API use `--host 0.0.0.0`. Allow the development port on your trusted local network. Configure the exact browser origin in `CORS_ORIGINS` if testing the PWA over LAN.

PWA installation and service workers require HTTPS, except on localhost. A physical iPhone test should use a hosted HTTPS preview. See [PWA and APK distribution](docs/pwa-and-apk.md).

## Checks

```bash
npm test
npm run lint
npm run typecheck
npm run format:check
npm run build:admin
npm run build:mobile
npm run check:dependencies --workspace @prayerpath/mobile
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
uv run --project backend pytest backend/tests
```

Backend type checking, from `backend/`:

```bash
uv run mypy app
```

With PostgreSQL, Redis and Celery running:

```bash
RUN_INTEGRATION_TESTS=1 uv run --project backend pytest backend/tests -m integration
python infrastructure/scripts/check_runtime.py
```

The runtime check verifies the expected PrayerPath pages and PWA assets, not
just whether a port responds. For a production web export served on port 8082,
run `python infrastructure/scripts/check_runtime.py --scope clients --pwa-url http://localhost:8082`.
Use `--admin-url` if another project already occupies port 3000, and
`--wait-seconds 30` to allow servers time to start. CI now starts the production
admin and exported PWA for these HTTP smoke checks and checks Flower health too.

`npm test` uses Node's built-in test runner and TypeScript stripping; it can run before dependency installation. Integration tests are explicitly skipped unless enabled. They test a real database query, Redis PING and a queued Celery round trip. A skip is not a successful integration test.

Format changes with `npm run format` and `uv run --project backend ruff format backend`.

## Configuration

Backend `.env`: `APP_ENV`, `APP_NAME`, `API_V1_PREFIX`, `DATABASE_URL`, `REDIS_URL`, `CORS_ORIGINS` (JSON array), `DEPENDENCY_TIMEOUT_SECONDS`. Docker overrides the database and Redis hostnames to its service names. Keep `API_V1_PREFIX=/api/v1` with the supplied Compose health check.

Admin `.env.local`: `NEXT_PUBLIC_API_BASE_URL`. Member `.env`: `EXPO_PUBLIC_API_BASE_URL`. These client values are public and embedded at build time. The backend URL must use HTTPS for hosted clients. Do not put service-account keys, AI credentials or storage credentials in either client.

Firebase variables are documented in [the setup guide](docs/firebase-setup.md).
R2 variables configure private PDF uploads; AI variables configure the optional identification gateway; a vendor-specific provider has not yet been selected. Secrets and local environment files are ignored by Git.
