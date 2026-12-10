# PrayerPath — handoff to Claude

Prepared: 2026-12-10. This is a continuation brief, not a production-readiness claim.

## Start here

1. Read [progress.md](progress.md), [Phase 5](phase-5.md), and sections 9, 10 and
   12 of [PROJECT.md](../PROJECT.md). The blueprint describes the target product;
   phase reports distinguish implemented behavior from remaining work.
2. Inspect the current working tree before editing. `main` still has no commits;
   the project files are tracked only on disk, not in git. Preserve these files;
   a clean `git diff` does not establish that there are no changes.
3. Continue with **Phase 6: AI/hybrid programme generation** (PROJECT.md section
   12), building on the Phase 5 batch/day state machine. `materialize_day` in
   `backend/app/services/programmes.py` is the seam to extend for a chosen
   provider; the plan table (`ProgrammePlanPrayer`) will need provider-specific
   generation instructions alongside, or instead of, a final source snapshot.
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
- The user chose: **build the AI adapter now; choose the provider later**.
  The current `json_http` extraction adapter expects a custom gateway contract;
  it is not a native OpenAI/Anthropic integration. No live AI test is claimed.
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

### Phase 5 boundary

Creation still selects and snapshots every day's content in one transaction
(same rules as Phase 4), but now writes it to an immutable plan table and
generates member-visible content through durable, retryable batches (default
5 days, configurable) instead of materializing everything synchronously.
Day state moves `pending → queued → generating → ready`, or `failed`;
completion is independent and only allowed once `ready`.

Creation uses a member-scoped request ID plus payload hash for idempotency, a
stored random seed, ownership checks and database row locks. Selection excludes
unpublished guides, unapproved points and normalized duplicate display/source
wording. Existing programmes survive source edits and unpublishing. Reads never
reshuffle, regenerate or mark days complete.

Member navigation uses local screen state. Saved programmes reopen from the list;
reader position/deep links are not persisted. Continue selects the first incomplete
ready day. Offline programme reading, exports, archive tools and AI/hybrid
generation (Phase 6) are not implemented.

## Next increment: Phase 6

Use PROJECT.md section 12 for requirements. Phase 5 established the
plan/batch/day state machine `run_batch` drives
(`backend/app/services/programmes.py`); Phase 6 replaces the original-source
copy inside `materialize_day` with provider-specific generation for
`ai_assisted`/hybrid programmes, keeping the same batch reliability guarantees
(idempotent days, lease/retry, never duplicating prayers). The `json_http`
extraction adapter from Phase 3 (`backend/app/services/extraction/identifier.py`)
is a gateway-contract pattern to reuse or adapt, not a native provider
integration; no live AI test is claimed for it.

## Code entry points

- Programme data/migrations: `backend/app/models.py`,
  `backend/migrations/versions/0005_original_programmes.py`,
  `backend/migrations/versions/0006_programme_batches.py`.
- Planning, batching and generation: `backend/app/services/programmes.py`
  (`create_programme`, `queue_batch`/`queue_next_batch`/`retry_batch`,
  `run_batch`/`materialize_day`).
- API and schemas: `backend/app/api/v1/programmes.py`,
  `backend/app/schemas/programmes.py`.
- Worker foundation: `backend/app/workers/celery_app.py`,
  `backend/app/workers/tasks.py` (`process_programme_batch`),
  `backend/app/services/extraction/jobs.py` (the lease/run-token pattern this
  phase's batches reuse).
- Shared client: `packages/api-client/src/programmes.ts`.
- Member components: `apps/mobile/src/components/programme-create.tsx`,
  `programme-workspace.tsx` (progress, retry and generate-next UI),
  `programme-reader.tsx`, `member-account.tsx`.
- Tests: `backend/tests/test_programmes.py`, `backend/tests/test_migrations.py`,
  `packages/api-client/tests/programmes.test.mjs`.

## Verified baseline and blockers

The last full backend run passed **83 tests, with 4 skipped**; the programme
suite alone passed **20 tests**, including batch dispatch-failure/retry,
duplicate delivery, partial-failure resumption, stale-lease recovery and
multi-batch sequencing. All **21 JavaScript tests** passed. Backend Ruff,
backend mypy (35 source files), shared API-client TypeScript, SQLite
migration upgrade/downgrade and model metadata comparison (including the new
batches/plan migration), and PostgreSQL offline migration SQL generation all
passed.

**`npm install` succeeded this session** (a prior session's registry `EACCES`
did not recur), refreshing `package-lock.json`. With it: `npm run typecheck`
passes for every workspace, `npm run build:admin` and `npm run build:pwa`
both succeed, and `npm test` passes. `npm run lint` now runs and surfaces two
pre-existing, unrelated findings in `apps/mobile/metro.config.cjs` and
`apps/mobile/tests/secure-storage.test.mjs` (Node globals ESLint's web config
doesn't declare) — not touched by Phase 5, not newly introduced; still worth
fixing.

Still pending:

- Docker Desktop's engine was not running this session
  (`docker compose up` failed to reach `dockerDesktopLinuxEngine`). Recheck
  availability in the new session; past environment failures may change.
  SQLite tests and offline SQL do not establish live PostgreSQL concurrency,
  real Celery delivery, or the batch `ALTER TABLE` migration against Postgres.
- Real Firebase sign-in, R2 upload/privacy/CORS and end-to-end review/publication
  still need live acceptance. No production deployment has been performed.
- Local Tesseract was absent; real OCR test was skipped. Docker/CI configuration
  includes OCR dependencies, but that is not evidence of a successful live run.
- The two pre-existing ESLint findings above are unresolved.
- Device/browser acceptance of the new programme progress/retry/generate-next
  UI is unverified; only automated client tests ran.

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

After Phase 5: AI/hybrid generation with a chosen provider, PDF/DOCX exports,
history/archive, remaining admin user/role/settings/job/audit screens, and release
hardening (rate limits, monitoring, backups, deployment and PWA/APK acceptance).
Use the progress tracker for the maintained backlog; update this handoff if the
starting point changes materially.
