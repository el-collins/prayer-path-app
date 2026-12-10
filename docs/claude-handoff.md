# PrayerPath — handoff to Claude

Prepared: 2026-12-10. This is a continuation brief, not a production-readiness claim.

## Start here

1. Read [progress.md](progress.md), [Phase 8](phase-8.md), and sections 9, 10, 11,
   12 and 13.3 of [PROJECT.md](../PROJECT.md). The blueprint describes the target
   product; phase reports distinguish implemented behavior from remaining work.
2. Inspect the current working tree before editing — and run `git status`/
   `git log` first: `main` now has real commits and a remote
   (`github.com/el-collins/prayer-path-app`), unlike earlier phases.
3. Continue **Phase 8: release** (PROJECT.md's release/hardening concerns).
   Docker healthchecks, base64 Firebase credential support, basic rate
   limiting and request logging are done (see [Phase 8](phase-8.md)); the
   user is deploying directly to Coolify and will report back any errors —
   check for a reply before assuming anything is broken. Still open:
   monitoring/alerting, a documented backup strategy, and PWA/APK device
   acceptance.
4. After each completed increment, update `docs/progress.md` and the relevant
   phase report with implementation, actual check results, skipped checks and
   remaining acceptance work. The user explicitly requested ongoing progress updates.

Workspace: `C:\Users\Collins\Desktop\Personal_Projects\prayergen`.
Use Git Bash at `C:\Program Files\Git\bin\bash.exe` for Windows command execution,
with an explicit shell selector where supported. Give user-facing PowerShell
commands on separate lines; the user's shell may not support `&&`.

## Product decisions to preserve

- App name: **PrayerPath**. Branding and app icons already exist.
- Free application. Distribution target is an installable member PWA, including
  iPhone Home Screen installation, plus a directly downloadable Android APK.
  Store publication is not part of the current plan.
- Separate Expo member app and Next.js admin dashboard; FastAPI, PostgreSQL,
  Redis/Celery, Firebase identity and private Cloudflare R2 document storage.
- The user chose: **build the AI adapter now; choose the provider later**, then
  self-hosted Ollama on their own Coolify infrastructure rather than paying for
  a hosted API. Both extraction (`identifier.py`) and generation
  (`generator.py`) now have a `json_http` adapter (custom gateway contract,
  not a native OpenAI/Anthropic integration) and an `ollama` adapter (native
  Ollama `/api/chat`, `x-api-key` header), selected by `AI_PROVIDER`. No live
  AI test is claimed for either.
- Original programmes select approved source prayers without an LLM. Preserve
  approved wording, original source text, page numbers and scripture references.
- Firebase and storage setup instructions and `.env.example` files already exist.
  The user will supply configuration. Keep private credentials in backend env
  configuration; public web Firebase configuration belongs in the client env files.
- Continue useful implementation when live services are unavailable, while clearly
  recording the acceptance work still required.

## Current implementation

| Area                | Existing behavior                                                                                                | Detail                                                     |
| ------------------- | ---------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| Foundation          | Monorepo, API health, Docker/CI, logo, PWA manifest and informational offline fallback                           | [Phase 0](phase-0.md)                                      |
| Accounts            | Firebase integration, profile, local role authorization, protected admin, bootstrap admin CLI                    | [Phase 1](phase-1.md), [Firebase setup](firebase-setup.md) |
| Library             | Admin guides/categories, private staged PDF uploads, validation, document screens and retries                    | [Phase 2](phase-2.md), [R2 setup](r2-setup.md)             |
| Extraction          | Page-preserving PDF text, OCR fallback, durable document jobs, optional AI identification adapter, manual drafts | [Phase 3](phase-3.md)                                      |
| Review              | Edit display wording, approve/reject, optimistic version checks, publish approved content                        | [Phase 3](phase-3.md)                                      |
| Original programmes | Create, random/balanced selection, snapshots, list, overview, reader, explicit completion/undo                   | [Phase 4](phase-4.md)                                      |
| Programme batches   | Plan/generation split, durable batch jobs, lease/retry, progress APIs, member progress UI                        | [Phase 5](phase-5.md)                                      |
| AI/hybrid programmes | AI-assisted/hybrid generation, json_http/ollama adapters, provenance labels, usage tracking                      | [Phase 6](phase-6.md)                                      |
| Export and history   | PDF/DOCX export jobs, content-version reuse, incomplete-export notes, archive/delete                              | [Phase 7](phase-7.md)                                      |
| Release hardening    | Docker healthchecks, base64 Firebase credentials, rate limiting, request logging                                  | [Phase 8](phase-8.md)                                      |

### Phase 8 boundary (in progress)

Rate limiting is a small dependency-free in-memory limiter
(`app/core/rate_limit.py`), not `slowapi` — that library's route
auto-detection doesn't recognize this FastAPI version's included-router
wrapper and silently rate-limited nothing; see [Phase 8](phase-8.md) for the
full story. It is per-process/per-IP/fixed-window, off by default
(`RATE_LIMIT_ENABLED=false`), and not distributed across multiple instances.
Request logging is a single `key=value`-style line per request (method,
path, status, duration_ms), matching the existing service-layer logging
convention. Firebase's `FIREBASE_SERVICE_ACCOUNT_JSON` now accepts base64 as
well as raw JSON (`parse_service_account` in `identity.py`) — found because
the user's own Coolify deploy used `base64 -w0` to avoid its env-var UI
mangling the raw value. Docker healthchecks were added to all three images
after Coolify reported "Running (no healthcheck)" on a real deploy, then had
to be changed from `localhost` to `127.0.0.1` after the PWA's still failed
live — Alpine/musl can resolve `localhost` to `::1` first, and none of
these images listen on IPv6. Separately, `apps/admin/Dockerfile`'s builder
stage only copied the deps stage's top-level `node_modules`, silently
dropping a nested `apps/admin/node_modules/tailwindcss` that npm creates
when a workspace's dependency version conflicts with what gets hoisted to
the root (confirmed by reading `package-lock.json`'s two separate
`tailwindcss` entries) — fixed by copying the whole deps image. Both bugs
were found only through the user's own live Coolify deploy attempts; Docker's
engine stayed unreachable here all session, so neither was locally
reproduced against a real build. Google sign-in (web-only: PWA + admin,
alongside email/password, not replacing it) was added after the user
enabled the provider in the Firebase console — admin uses `signInWithPopup`,
the PWA uses `signInWithRedirect` (no popup host in an installed/standalone
PWA); see [Phase 8](phase-8.md). The user also found and fixed three more
deploy bugs directly on their own Coolify instance, not through me: admin's
standalone server couldn't write `.next/cache` as the non-root `nextjs` user
(fixed with `--chown`/an explicit `mkdir`+`chown`); the api role's `CMD` now
runs `alembic upgrade head` before `uvicorn` on every boot (single-instance-
safe only); and `session/route.ts`'s same-origin check compared against
`request.nextUrl.origin`, which behind Coolify's proxy is the container's
internal address, not the public hostname — it now trusts
`X-Forwarded-Host`/`X-Forwarded-Proto` (or an explicit `ADMIN_ORIGIN`).
None of these five deploy bugs (two found by me, three by the user) were
catchable by the local test/build/lint suite — check whether all three
resources are now fully up before assuming anything deploy-related is
still broken. No monitoring/alerting, backup strategy, or PWA/APK device
acceptance exists yet.

### Phase 7 boundary

Exports are a new `ProgrammeExport` job table using the exact same
lease/run-token/retry pattern as batches; `Programme.content_version`
(bumped once per batch that actually materializes new content) governs
reuse, so a repeat export request for an unchanged programme is returned
without re-rendering, and a later batch invalidates it. Incomplete-programme
handling (PROJECT.md §11.2) is resolved at worker render time against
whatever is `ready` then, not at queue time, with a note baked into the file
and also returned by the download endpoint. Rendering uses two new
dependencies, `reportlab` (PDF) and `python-docx` (DOCX), both pure Python.
Archive is a soft, reversible flag; delete is a hard delete of the
programme's own rows only, done explicitly in application code (this
codebase has no ORM-level cascade anywhere) — source prayer points and
documents are never touched because a programme only ever references them
by id. No live worker/R2 acceptance is claimed; DOCX has no page numbers
(no high-level API in `python-docx` for that); see [Phase 7](phase-7.md)'s
Scope boundary for the rest.

### Phase 6 boundary

Creation (`create_programme`) and the plan table are completely unchanged
from Phase 5 — the plan is always real, approved source content, regardless
of generation mode. Only `materialize_day` changed: for `ai_assisted` every
slot, and for `hybrid` roughly half (alternating across the whole
programme's slot sequence, not per day), are generated via `get_generator`
instead of copied verbatim; `original` programmes still never call AI at
all. An AI-generated `ProgrammePrayer` carries `content_type="ai_generated"`,
`context_source_point_id` (not `source_point_id`) and provenance
(`ai_provider`/`ai_model`/`prompt_version`); a check constraint enforces the
original/AI shapes are mutually exclusive. No live AI provider test is
claimed; generation was only exercised against a non-network stub in tests.
Regeneration/reshuffling of already-`ready` content and a dedicated content
moderation/safety layer beyond structural validation are not implemented —
see [Phase 6](phase-6.md)'s Scope boundary.

Separately this session, deployment groundwork was added ahead of Phase 8:
`apps/admin/Dockerfile` and `apps/mobile/Dockerfile` (+`nginx.conf`,
`.dockerignore`) exist but are un-build-tested (no local Docker engine); see
[deployment.md](deployment.md).

## Next increment: rest of Phase 8

Rate limiting, request logging, Docker healthchecks and the base64 Firebase
credential fix are done (see [Phase 8](phase-8.md)). The user is deploying
the current images to Coolify directly — check whether they've reported
errors before doing more deploy-adjacent guesswork. Still open: monitoring/
alerting (no code exists), a documented Postgres backup approach (no code,
just a decision + doc), and PWA install / Android APK distribution
acceptance (`docs/pwa-and-apk.md` already exists as a starting point —
verify its instructions still match the current build). A Redis-backed,
multi-instance rate limiter is a reasonable follow-up once/if the deployment
scales past one api container, but is not needed for the single-instance
deployment this phase targets.

## Code entry points

- Programme data/migrations: `backend/app/models.py`,
  `backend/migrations/versions/0005_original_programmes.py`,
  `backend/migrations/versions/0006_programme_batches.py`,
  `backend/migrations/versions/0007_ai_generation.py`,
  `backend/migrations/versions/0008_programme_exports.py`.
- Planning, batching and generation dispatch: `backend/app/services/programmes.py`
  (`create_programme`, `queue_batch`/`queue_next_batch`/`retry_batch`,
  `run_batch`/`materialize_day`/`is_ai_slot`, `queue_export`/`retry_export`/
  `run_export`/`find_reusable_export`/`resolve_export_days`,
  `set_archived`/`delete_programme`).
- AI adapters: `backend/app/services/extraction/identifier.py` (extraction:
  `JsonHttpIdentifier`/`OllamaIdentifier`/`get_identifier`),
  `backend/app/services/generation/generator.py` (generation:
  `JsonHttpGenerator`/`OllamaGenerator`/`get_generator`/`validate_generation`).
- Export rendering: `backend/app/services/export_render.py`
  (`render_pdf`/`render_docx`, `reportlab`/`python-docx`).
- API and schemas: `backend/app/api/v1/programmes.py`,
  `backend/app/schemas/programmes.py`.
- Worker foundation: `backend/app/workers/celery_app.py`,
  `backend/app/workers/tasks.py` (`process_programme_batch`,
  `process_programme_export`), `backend/app/services/extraction/jobs.py` (the
  lease/run-token pattern batches, exports and extraction jobs all reuse).
- Storage: `backend/app/services/storage.py` (`upload_bytes`, new this phase,
  plus the existing `download_url` presigned-GET method reused for exports).
- Shared client: `packages/api-client/src/programmes.ts`.
- Member components: `apps/mobile/src/components/programme-create.tsx`
  (mode/topic picker), `programme-workspace.tsx` (progress, retry,
  generate-next, mode summary, export/archive/delete), `programme-reader.tsx`
  (original/AI labeling), `member-account.tsx`.
- Deployment: `apps/admin/Dockerfile`, `apps/mobile/Dockerfile` +
  `nginx.conf`, root `.dockerignore`, `docs/deployment.md`,
  `backend/healthcheck.py`, `apps/admin/app/api/health/route.ts`.
- Release hardening: `app/core/rate_limit.py` (`RateLimiter`),
  `app/core/logging.py` (`configure_logging`), both wired into
  `app/main.py`'s `create_app`; `app/services/identity.py`'s
  `parse_service_account` (base64 fallback).
- Google sign-in: `packages/auth/src/index.ts` (`GoogleAuthProvider`,
  `signInWithPopup`, `signInWithRedirect`, `getRedirectResult`,
  `authErrorMessage`'s new cases), `apps/admin/components/sign-in-form.tsx`
  (`signInWithGoogle`, popup), `apps/mobile/src/components/auth-form.tsx`
  (`signInWithGoogle`, redirect, web-gated via `Platform.OS`).
- Tests: `backend/tests/test_programmes.py`, `backend/tests/test_generation.py`,
  `backend/tests/test_export_render.py`, `backend/tests/test_migrations.py`,
  `backend/tests/test_identity.py`, `backend/tests/test_rate_limit.py`,
  `packages/api-client/tests/programmes.test.mjs`.

## Verified baseline and blockers

The last full backend run passed **112 tests, with 4 skipped**; since Phase 7
this added `test_identity.py` (**3 tests**: raw-JSON, base64-encoded, and
rejected-garbage Firebase credential parsing) and `test_rate_limit.py`
(**2 tests**: disabled-by-default allows many requests; enabled with a 3/minute
limit returns exactly 3×200 then 2×429 across 5 requests). All **26 JavaScript
tests** passed (unchanged this stretch). Backend Ruff, backend mypy
(40 source files), shared API-client TypeScript, and SQLite migration
upgrade/downgrade and model metadata comparison all passed.

`npm run typecheck` passes for every workspace, `npm run build:admin` and
`npm run build:pwa` both succeed, and `npm test` passes. `npm run lint` runs
and surfaces the same two pre-existing, unrelated findings in
`apps/mobile/metro.config.cjs` and `apps/mobile/tests/secure-storage.test.mjs`
(Node globals ESLint's web config doesn't declare) — still not touched by any
phase so far, not newly introduced; still worth fixing.

Still pending:

- Docker Desktop's engine was not running this session
  (`docker compose up` failed to reach `dockerDesktopLinuxEngine`, and
  `docker build` for the admin/PWA/export-dependent Dockerfiles was never
  attempted locally for the same reason). Recheck availability in the new
  session. SQLite tests and offline SQL do not establish live PostgreSQL
  concurrency, real Celery delivery, or any of the batch/AI-generation/export
  `ALTER TABLE` migrations against Postgres.
- No real AI provider has been exercised end to end — generation was only
  tested against a non-network stub. A real Ollama endpoint
  (`ollama.withhordanso.com`) was confirmed reachable and fast once warm via
  manual `curl` earlier this session, but never wired into an actual
  programme batch run.
- No real export has been rendered and uploaded to R2 — only mocked storage
  in tests. The presigned download URL flow is also unverified live.
- Real Firebase sign-in, R2 upload/privacy/CORS and end-to-end review/publication
  still need live acceptance. The user is deploying the current images to
  Coolify directly and will report back any errors — check for that before
  assuming the deployment is still blocked.
- Local Tesseract was absent; real OCR test was skipped. Docker/CI configuration
  includes OCR dependencies, but that is not evidence of a successful live run.
- The two pre-existing ESLint findings above are unresolved.
- Device/browser acceptance of the programme progress/retry/generate-next UI,
  the generation-mode picker/AI labeling, and the new export/archive/delete
  buttons is unverified; only automated client tests ran.
- The new rate limiter is in-memory/single-process and has not been observed
  under real multi-container load; no monitoring/alerting or backup strategy
  exists yet.

## Useful verification commands

Run from the repository root in Git Bash. Use the backend working directory for
mypy so it loads `backend/pyproject.toml`. The workspace-local uv cache avoids a
previous permission failure in the default Windows cache.

```bash
UV_CACHE_DIR=.cache/uv uv run --no-sync --project backend pytest backend/tests -q -p no:cacheprovider
UV_CACHE_DIR=.cache/uv uv run --no-sync --project backend ruff check backend
(cd backend && UV_CACHE_DIR=../.cache/uv uv run --no-sync mypy app)
npm test
npm run typecheck --workspace @prayerpath/api-client
npm run typecheck
npm run build:admin
npm run build:pwa
```

Use `uv sync --locked --project backend` first if the Python environment is absent.
Frontend checks require successful npm installation. Infrastructure startup and
migration commands are in [README.md](../README.md); credential setup is in the
linked Firebase/R2 guides. Do not copy private env contents into reports.

## Later backlog

Remaining in Phase 8: monitoring/alerting, a documented backup strategy, and
PWA/APK device acceptance. Beyond Phase 8: remaining admin
user/role/settings/job/audit screens. Use the progress tracker for the
maintained backlog; update this handoff if the starting point changes
materially.
