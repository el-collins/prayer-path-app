# Phase 5 — Durable programme batches, retries and progress

Updated: 2026-12-10. Implemented; live worker/PostgreSQL/Redis acceptance is pending.

## Implemented

- Creation now separates **planning** from **generation**. `create_programme`
  still selects and snapshots every day's content in one transaction (same
  selection rules as Phase 4), but writes it to an immutable
  `programme_plan_prayers` table instead of directly populating the member-visible
  `programme_prayers` table. A later source edit, or a crashed/retried batch,
  can never change what was planned.
- `programme_days.generation_status` now starts at `pending` and moves through
  `pending → queued → generating → ready`, or `failed`, tracked per day.
  Completion stays independent of generation status; only a `ready` day can be
  marked complete (`409` otherwise).
- A new `programme_batches` table holds durable job state: day range,
  status, attempt count, run token, lease expiry and the requesting user.
  Creation queues the first batch (default **5 days**, configurable via
  `PROGRAMME_BATCH_SIZE`, stored per-programme as `batch_size`) immediately
  after the plan commits.
- A Celery task (`prayerpath.process_programme_batch`) runs
  `services.programmes.run_batch`, which processes one day at a time: marks it
  `generating`, copies its plan snapshot into `programme_prayers`, marks it
  `ready`, and commits before moving to the next day. A day already `ready` is
  skipped on any retry, so redelivery or a retried batch never duplicates a
  programme's prayers (`programme_prayers` keeps its Phase 4 uniqueness
  constraints).
- Reliability follows the same lease/run-token pattern Phase 3 established for
  document jobs (`services/extraction/jobs.py`): a batch only executes under
  its own `run_token` while `status == "queued"`/`"running"`; a stale lease
  (crashed worker) or an explicit failure can be retried without colliding
  with a still-active attempt.
- If the first batch's dispatch fails (queue down) when the member creates a
  programme, the programme and its plan are **not** rolled back — only that
  batch and its days are marked `failed` with an actionable, non-leaking
  message. This is deliberate: programme creation is idempotent on
  `request_id`, so a failed first dispatch cannot simply be retried by
  resubmitting creation (the idempotent branch would just return the existing
  programme without re-queuing). The member instead retries the batch itself.
- New owned member APIs: `GET /programmes/{id}` now also returns per-status day
  counts, the current unresolved batch (`queued`/`running`/`failed`, or `null`
  once everything is `ready`), and `can_queue_next`; `GET
  /programmes/{id}/batches` lists batch history; `POST
  /programmes/{id}/batches/next` queues the next pending range (a no-op,
  idempotent 202 if one is already unresolved); `POST
  /programmes/{id}/batches/{batch_id}/retry` retries a failed or stale batch,
  re-queuing only its not-yet-`ready` days.
- A failed batch blocks `next`, so the API never has two batches racing over
  the same programme; an administrator-invisible, always-serialized check
  locks the parent `Programme` row before any batch mutation (mirrors the
  per-user lock Phase 4 already used for creation retries).
- Member app (`programme-workspace.tsx`): the programme overview now shows
  ready/waiting/generating/failed counts, the active batch's day range and any
  failure message with a **Retry generation** action, and a **Generate next
  days** action when batches are configured smaller than the whole programme.
  Day buttons show a failed day's message. Pending/queued/generating days
  stay visible (not hidden) but are not selectable until `ready`, matching
  "show every day from creation."
- Migration `0006_programme_batches` adds `programmes.batch_size`,
  `programme_days.error_message` plus its new status check constraint, the two
  new tables, and backfills `programme_plan_prayers` from any pre-existing
  `programme_prayers` rows (every previously-created programme materialized
  synchronously, so its already-`ready` content *is* its plan). No existing
  row's `generation_status` changes; old programmes stay fully `ready`.

## Scope boundary

Generation for `original` programmes is a plan-to-table copy, not an LLM call;
[Phase 6](phase-6.md) (AI/hybrid generation) extends `materialize_day` for
those modes while keeping the same batch/day state machine unchanged.
Regeneration that
*changes* already-ready content (Phase 9.5's "replace ready content with
confirmation") is not implemented — only generation and retry of
not-yet-`ready` days, which is all Phase 5 needs for original-source content
that never has an alternate rendering to switch to.

## Local verification

- Backend suite: **83 passed, 4 skipped** (live PostgreSQL, Redis/worker and
  OCR integration tests, unchanged skip reasons from Phase 4). The programme
  suite specifically: **20 passed**, including new coverage for queued-until-materialized
  creation, dispatch-failure-then-retry recovery, duplicate batch delivery,
  partial mid-batch failure keeping the successful day and resuming only the
  failed one, a stale/crashed-worker lease allowing retry, concurrent
  retry/next-batch requests being idempotent no-ops while a batch is active,
  and multi-batch sequencing when the configured batch size is smaller than
  the programme.
- Backend Ruff and mypy (35 source files) passed.
- `test_migrations.py` passed, including `test_all_migrations_match_model_metadata`,
  so migration `0006` exactly reproduces the new SQLAlchemy model metadata on
  SQLite; this does not verify the batch `ALTER TABLE` statements against a
  live PostgreSQL server.
- Shared API client (`@prayerpath/api-client`) TypeScript check passed; its
  test suite passed (**21 tests**, including a new case for the overview
  progress fields and the next/retry batch client calls).
- **This session's `npm install` succeeded** (prior sessions hit a registry
  `EACCES`), refreshing `package-lock.json`. That had been blocking every
  workspace typecheck and build. With it resolved: `npm run typecheck` passes
  for `@prayerpath/admin`, `@prayerpath/mobile`, `@prayerpath/api-client` and
  `@prayerpath/auth`; `npm run build:admin` and `npm run build:pwa` both
  succeed; `npm test` passes (21 tests). `npm run lint` now runs (previously
  blocked by the same install failure) and surfaces two pre-existing,
  unrelated issues (`apps/mobile/metro.config.cjs` and
  `apps/mobile/tests/secure-storage.test.mjs` use Node globals ESLint's web
  config doesn't declare) — not touched by this phase, not newly introduced.

## Acceptance still required

- Docker Desktop's engine was not running in this session (`docker compose up`
  failed: `dockerDesktopLinuxEngine ... cannot find the file specified`), so
  PostgreSQL/Redis/worker integration tests and live migration execution are
  still unverified against real infrastructure. SQLite round-trips and the
  model-metadata comparison do not establish PostgreSQL `ALTER TABLE`/batch
  behavior or live Celery delivery.
- With a live worker, verify: real queue delivery and redelivery, a worker
  process actually crashing mid-batch (not just a monkeypatched exception),
  and `lease_until` expiry under real wall-clock worker timeouts.
- Real Firebase sign-in and a live device/browser pass of the new overview UI
  (progress counts, retry and generate-next buttons) are unverified; only
  automated client tests ran.
- The two pre-existing ESLint findings above are unresolved (out of this
  phase's scope — unrelated files, not regressed by this work).
