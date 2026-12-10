# PrayerPath — handoff to Claude

Prepared: 2026-12-10. This is a continuation brief, not a production-readiness claim.

## Start here

1. Read [progress.md](progress.md), [Phase 7](phase-7.md), and sections 9, 10, 11,
   12 and 13.3 of [PROJECT.md](../PROJECT.md). The blueprint describes the target
   product; phase reports distinguish implemented behavior from remaining work.
2. Inspect the current working tree before editing. `main` still has no commits;
   the project files are tracked only on disk, not in git. Preserve these files;
   a clean `git diff` does not establish that there are no changes.
3. Continue with **Phase 8: release** (PROJECT.md's release/hardening concerns),
   building on everything through Phase 7. Deployment Dockerfiles exist
   (`apps/admin/Dockerfile`, `apps/mobile/Dockerfile`) but are un-build-tested;
   no security hardening, rate limiting, monitoring or backup strategy exists yet.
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

## Next increment: Phase 8

No release-hardening code exists yet: no rate limiting, no monitoring/alerting,
no backup strategy, and the new admin/PWA Dockerfiles have never been
`docker build`-tested (Docker Desktop's engine was unreachable all session —
recheck first). Likely shape: get the Docker engine working and actually build
all three images (`backend/Dockerfile` ×2 start commands, `apps/admin/Dockerfile`,
`apps/mobile/Dockerfile`), then follow `docs/deployment.md` to stand the stack
up on Coolify against real Postgres/Redis/R2/Firebase; add basic API rate
limiting and request logging; decide and document a Postgres backup approach;
then PWA install and Android APK distribution acceptance (`docs/pwa-and-apk.md`
already exists as a starting point — verify its instructions still match the
current build).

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
  `nginx.conf`, root `.dockerignore`, `docs/deployment.md`.
- Tests: `backend/tests/test_programmes.py`, `backend/tests/test_generation.py`,
  `backend/tests/test_export_render.py`, `backend/tests/test_migrations.py`,
  `packages/api-client/tests/programmes.test.mjs`.

## Verified baseline and blockers

The last full backend run passed **107 tests, with 4 skipped**; the programme
suite passed **32 tests** (including 7 new export/archive/delete cases: full
export completion and content-version reuse, DOCX render and presigned
download, selected-days validation, partial-readiness note, clean failure
with zero ready days, a second batch invalidating a cached export, and
archive/delete) and a new `test_export_render.py` passed **2 tests** exercising
the PDF/DOCX renderers directly. All **26 JavaScript tests** passed. Backend
Ruff, backend mypy (38 source files), shared API-client TypeScript, and
SQLite migration upgrade/downgrade and model metadata comparison (including
the new 0008 migration) all passed.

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
  still need live acceptance. No production deployment has been performed.
- Local Tesseract was absent; real OCR test was skipped. Docker/CI configuration
  includes OCR dependencies, but that is not evidence of a successful live run.
- The two pre-existing ESLint findings above are unresolved.
- Device/browser acceptance of the programme progress/retry/generate-next UI,
  the generation-mode picker/AI labeling, and the new export/archive/delete
  buttons is unverified; only automated client tests ran.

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

After Phase 7: remaining admin user/role/settings/job/audit screens, and
release hardening (rate limits, monitoring, backups, deployment and PWA/APK
acceptance — deployment Dockerfiles exist but are untested; see
[deployment.md](deployment.md)). Use the progress tracker for the maintained
backlog; update this handoff if the starting point changes materially.
