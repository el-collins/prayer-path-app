# Phase 7 — Export and programme history

Updated: 2026-12-10. Implemented; no live worker/R2 acceptance is claimed.

## Implemented

- New durable job model `ProgrammeExport` (migration `0008_programme_exports`),
  following the exact lease/run-token/retry pattern `ProgrammeBatch` and
  `ExtractionJob` already established: `queued → running → completed`, or
  `failed`, with `run_token`, `lease_until`, `attempt_count` and
  `error_message`. A dedicated table rather than reusing `ProgrammeBatch`
  because an export has its own identity (format, scope, a specific content
  version, a resulting file) distinct from a generation batch.
- `POST /programmes/{id}/exports` (`format`: `pdf`/`docx`, `scope`:
  `full`/`selected_days` with `selected_days`) queues a Celery task
  (`prayerpath.process_programme_export` → `run_export`) exactly as batches
  dispatch today, with the same "mark failed and let the API return 503 if
  the queue is down" fallback. `GET .../exports` lists a programme's export
  history; `GET .../exports/{export_id}` returns status plus a short-lived
  presigned download URL once completed; `POST .../exports/{export_id}/retry`
  re-queues a failed one.
- **Reuse by content version (PROJECT.md §11.3).** `Programme.content_version`
  (new column, starts at 1) increments once per batch run that actually
  materializes any new day — not on every batch, so a duplicate-delivery or
  already-`ready` batch never bumps it. `queue_export` looks for a
  `completed` export with the same programme, format, scope, selected-days
  set and `content_version`; if found, it is returned directly (still a 202,
  same shape) instead of dispatching a new job. A later batch that adds
  content bumps `content_version`, so the next export request for that
  programme builds fresh rather than reusing stale cached output.
- **Incomplete programmes (PROJECT.md §11.2).** `resolve_export_days` is
  evaluated inside the worker, at render time, against the *current* set of
  `ready` days — not at queue time — so an export queued while generation is
  still running reflects whatever became ready by the time it actually
  renders. If some requested days are not ready, the export still completes
  with only the ready ones, and a note ("This export contains only the days
  that were ready when it was generated.") is baked into the rendered file
  itself and also returned by the download endpoint so the UI can show it
  without opening the file. If *no* requested day is ready yet, the export is
  marked `failed` with a clear, retriable message instead of silently
  producing an empty file.
- Rendering (`backend/app/services/export_render.py`): `render_pdf` uses
  `reportlab`'s Platypus layout (`SimpleDocTemplate` + `Paragraph`/`PageBreak`,
  with a page-number footer); `render_docx` uses `python-docx`. Both share the
  same content builder (cover line with day/prayer counts, arrangement,
  generation mode and topic; one heading per day; per prayer, the text, its
  scripture references, and an attribution line that reads "Original
  source · {guide}, {document}, page {page}" or "AI-generated · Inspired by
  {guide}" per `content_type` — matching the reader's own labeling from
  [Phase 6](phase-6.md)). PDF text is XML-escaped before being handed to
  reportlab's markup-aware `Paragraph`; DOCX needs no escaping. Two new pure-
  Python dependencies (`reportlab`, `python-docx`) were added; neither needs
  a system binary, unlike `ocrmypdf`'s Tesseract/Ghostscript dependency from
  Phase 3.
- File storage reuses the existing R2 integration: a new
  `DocumentStorage.upload_bytes(key, data, content_type)` method (the
  existing protocol only had a presigned-PUT upload flow for client-driven
  document uploads; exports are generated server-side by the worker, so they
  write directly) and the existing `download_url` method, unchanged, for the
  short-lived presigned GET link. Export files are stored at
  `programme-exports/{programme_id}/{export_id}.{format}`.
- **Archive and delete (PROJECT.md §10.4).** `PUT /programmes/{id}/archive`
  sets or clears `Programme.archived_at` (soft, reversible); the programme
  list endpoint excludes archived programmes unless `?include_archived=true`
  is passed. `DELETE /programmes/{id}` hard-deletes a programme's own rows
  (`ProgrammePrayer`, `ProgrammePlanPrayer`, `ProgrammeExport`,
  `ProgrammeBatch`, `ProgrammeDay`, then the `Programme` row itself) in
  explicit application code, not a database `ON DELETE CASCADE` — consistent
  with the rest of this codebase, which has no ORM-level `relationship()`
  cascades anywhere. `source_prayer_points` and `source_documents` are never
  touched by this: a programme only ever references them by id, so deleting
  a programme cannot delete shared library content, by construction, with
  nothing extra to enforce.
- Member UI (`programme-workspace.tsx`): "Export as PDF" / "Export as Word
  document" buttons queue an export and poll its status (TanStack Query
  `refetchInterval`, stopping once `completed`/`failed`); a completed export
  shows a "Download export" button that opens the presigned URL via
  `Linking.openURL` (works on both the PWA, where Expo's web shim maps it to
  `window.open`, and native). An "Archive this programme" button and a
  two-tap "Delete this programme" / "Tap again to permanently delete" pair
  (no existing confirm-dialog pattern existed anywhere in this codebase to
  reuse, and `react-native`'s `Alert.alert` does not reliably confirm on web,
  so a plain in-component two-tap state machine was used instead, consistent
  across every target).
- Shared client (`packages/api-client/src/programmes.ts`): `Programme` gained
  `content_version`/`archived_at`; new `ProgrammeExport`/`ExportDownload`
  types and validators; new client methods `exports`, `createExport`,
  `retryExport`, `downloadExport`, `setArchived`, `remove`. The request
  helper's `call()` also now special-cases a `204 No Content` response
  (`DELETE`) instead of calling `.json()` on an empty body.

## Scope boundary

- No live worker/R2/Postgres acceptance is claimed — Docker Desktop's engine
  was unreachable this session, same caveat as Phases 5 and 6. All export
  rendering, reuse-by-content-version, incomplete-export notes and
  archive/delete behavior were verified against SQLite-backed FastAPI
  `TestClient` tests with a mocked storage object (`storage.upload_bytes`/
  `download_url`), never against real R2 or a real Celery worker.
- `DOCX` page numbers are not implemented — `python-docx` has no high-level
  API for a `PAGE` field, only raw-XML field insertion, which was judged out
  of proportion for a format that is reflowable and editable rather than
  fixed-pagination anyway. PDF export does include a page-number footer.
- An export is not automatically invalidated or regenerated when the
  programme's *plan* or settings change — there is currently no code path
  that mutates a programme after creation except batch materialization
  (which does bump `content_version`), so this gap has no way to be
  exercised yet, but it is worth remembering if a future phase adds
  programme editing.
- `expires_at` exists on `ProgrammeExport` (per PROJECT.md §13.3's suggested
  schema) but is not populated or enforced — reuse is governed purely by
  `content_version`, which already satisfies the stated requirement; a
  time-based expiry was judged redundant for this increment and left for a
  retention-policy pass if one is ever needed.
- Deleting a programme does not delete the underlying R2 object(s) its
  exports point to — there is no R2 object-delete method anywhere in this
  codebase yet (not even for documents), so this leaves the same
  already-accepted orphaned-file tradeoff the rest of the app has, not a new
  one introduced here.
- Selected-day export validates that each requested day number exists in the
  programme (422 otherwise) but does not independently cap how many days may
  be selected beyond the schema's `max_length=30` list bound.

## Local verification

- Backend suite: **107 passed, 4 skipped** (same unchanged skip reasons:
  live PostgreSQL, Redis/worker integration ×2, OCR binaries). New coverage:
  7 export/archive/delete integration tests in `test_programmes.py`
  (full-export completion and content-version reuse; DOCX render and
  presigned download; selected-days validation; partial-readiness note;
  clean failure with zero ready days; a second batch invalidating a cached
  export; archive hiding a programme from the default list and delete
  removing its rows while leaving approved source content untouched); 2 new
  direct unit tests in `test_export_render.py` exercising `render_pdf`/
  `render_docx` against constructed model instances (no DB, no network).
- `test_migrations.py` passed, including
  `test_all_migrations_match_model_metadata`, so migration `0008` exactly
  reproduces the new model metadata on SQLite.
- Backend Ruff and mypy (38 source files) passed.
- Shared API client TypeScript check passed; its test suite passed (**26
  tests**, including new cases for export creation/listing/download and
  archive toggling).
- `npm run typecheck` (admin/mobile/api-client/auth), `npm run build:admin`,
  `npm run build:pwa` and `npm test` all passed. `npm run lint` surfaces the
  same two pre-existing, unrelated findings already noted in Phases 5 and 6
  (`apps/mobile/metro.config.cjs`, `apps/mobile/tests/secure-storage.test.mjs`)
  — still not touched by this phase.

## Acceptance still required

- A real export has not been produced end to end against a running worker,
  Postgres and R2 — only mocked storage in tests. Docker Desktop's engine
  was not running this session.
- Device/browser acceptance of the new export buttons, download link,
  archive and delete actions in the member workspace is unverified; only
  automated client tests ran.
- A real downloaded PDF/DOCX file has not been opened and visually reviewed
  for layout quality, print suitability, or correct page breaks beyond what
  the unit tests assert about its structure and text content.
- The two-tap delete confirmation and the archive flow have not been
  reviewed for accessibility (screen reader behavior of the button-label
  change) on a real device.
