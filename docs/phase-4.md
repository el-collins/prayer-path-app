# Phase 4 — Original-source programmes

Updated: 2026-12-10. Implemented; live acceptance is pending.

## Implemented

- Members choose published guides, a name, days, prayers per day and random or
  balanced arrangement. A confirmation screen shows the settings before creation.
- Only approved prayers enter a programme. Normalized duplicate display wording
  or original source wording is excluded across guides. Insufficient distinct
  prayers produce an actionable error without saving a partial programme.
- Balanced arrangement spreads selection across guides, then categories, subject
  to available content. Seeded random arrangement makes no AI calls.
- All selected wording, original text, scripture references, guide/document titles,
  page numbers and category names are saved as snapshots. Later library edits or
  unpublishing do not change existing programmes.
- Creation retries reuse a member-scoped request identifier. Reusing it with
  different settings is rejected. User and source row locks protect creation on
  PostgreSQL; concurrent behavior still needs live PostgreSQL verification.
- Saved programme list, overview, progress, daily reader, prayer/day navigation,
  source attribution and explicit reversible day completion are implemented in
  the member app. Reading alone never marks a day complete.
- Programme APIs enforce ownership. Another member receives a 404 for reads or
  completion writes. Responses are not cached.

## Scope and setup

This phase creates every original-source day in one database transaction, bounded
at 30 days and 10 prayers per day. Environment settings may lower these limits.
[Phase 5](phase-5.md) added durable background programme batches, retries and
generation progress on top of this plan; this report describes the interim
synchronous behavior as implemented at the time, not the current one.
Document extraction jobs from Phase 3 are separate.

Migration `0005_original_programmes` adds programmes, days and prayer snapshots.
With Docker services running, apply migrations from the repository root:

```powershell
docker compose run --rm api alembic upgrade head
npm install
npm run dev
```

Configure Firebase and publish at least one guide containing enough approved,
distinct prayers first. No AI provider key is required for original programmes.
The existing root and client `.env.example` files contain configuration fields.

## Local verification

- Full backend suite: 74 passed, 4 skipped (live PostgreSQL, Redis/worker and OCR).
  Expanded programme suite: 13 passed, including two added cases covering random
  and balanced selection from uneven guides while excluding draft/rejected content.
- JavaScript tests: 20 passed, including authenticated creation retries, source
  shortage handling, response validation and explicit completion requests.
- Shared API client TypeScript check passed.
- Migration upgrade/downgrade and model metadata comparison passed on SQLite.
- Backend Ruff and mypy passed (35 source files). PostgreSQL offline migration
  SQL generated successfully; this does not verify execution against a live server.

## Acceptance still required

- Complete npm dependency installation and lockfile refresh; Firebase workspace
  dependencies and SecureStore are missing in this environment.
- Run current client type checks, production builds and browser/device acceptance.
- Apply migrations to live PostgreSQL and exercise concurrent creation retries.
- Test real Firebase sign-in, published content selection, creation, reopening,
  day reading, completion/undo and isolation between two real accounts.

Programme navigation currently uses screen state. Reopening a saved programme is
supported; persistent reader position and deep links are not implemented. Continue
opens the first incomplete day. Offline programme content, archive/history tools,
PDF/DOCX exports and AI/hybrid programmes remain later work.
