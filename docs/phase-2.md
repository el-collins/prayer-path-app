# Phase 2 — prayer library (in progress)

## Implemented

- Admin-only guide list and detail API, with paginated lists (20 by default, at
  most 100 per request).
- Create and edit guide title, description, category, publisher and publication
  date. Guides can be drafts or archived. Publication is now available through
  the approval workflow added in [Phase 3](phase-3.md).
- Category creation and editing, including display order and activation. Inactive
  categories disappear from member category lists; existing references remain.
- Category deletion (added in Phase 8): `DELETE /admin/categories/{id}` returns
  409 while any `PrayerGuide` still references it ("Reassign or delete those
  guides first, or deactivate the category instead."), otherwise deletes the
  row and records a `category.deleted` audit entry. Deactivation (`is_active`)
  remains the way to retire a category still in use.
- Combined guide creation and PDF upload (added in Phase 8, in response to an
  admin's direct UX complaint that the two-step flow — create the guide, then
  hunt for it in the list below to attach a PDF — was unnecessarily long):
  `CreateGuideForm` creates the guide via a new `createGuide` server action,
  then renders the existing `DocumentUpload` component inline in the same
  card immediately on success, with no navigation or list-scrolling needed.
  The underlying two network calls (create guide, then start/track the R2
  upload) are unchanged — the presigned-PUT-with-progress upload mechanism
  still needs a real `guide_id` to exist first and still runs client-side for
  progress/resume, so there was no way to collapse it into a single request;
  what changed is that the admin now sees it happen in one uninterrupted
  screen instead of two separate ones.
- `GuideRead` (admin API) and the admin `/library` page now show
  `approved_point_count`/`total_point_count` next to Publish/Unpublish and in
  each guide's summary line — added because an admin reported clicking
  "Publish approved prayers" with no visible indication of whether anything
  was actually approved. The publish gate itself (409 unless at least one
  point is approved) is unchanged; this only makes its state visible.
- Backend checks administrator role and verified email on every operation.
- Changes and their actor are recorded in the audit trail in the same transaction.
  Updates lock their target row; duplicate category slugs return a conflict.
- `/library` administration page with create/edit forms, pending and error states,
  pagination, and a dashboard link. Requests use the server's HttpOnly session
  cookie through Next.js server actions; the API independently verifies access.
- Migrations `0002_prayer_guides` and `0003_source_documents`; category seeds are preserved.
- Private PDF upload tickets, size/type/header checks, conditional copy to private originals,
  idempotent completion and short-lived administrator download links.
- Document list/detail screens, transfer progress, cancellation, upload retries and
  verification retries. Configure storage using [R2 setup](r2-setup.md).

## Configure Firebase

The example files contain comments explaining where each Firebase value comes
from. Copy only missing environment files; preserve any existing values:

| Template                   | Local destination       | Contents                                                   |
| -------------------------- | ----------------------- | ---------------------------------------------------------- |
| `.env.example`             | `.env`                  | Backend Firebase project ID and private server credentials |
| `apps/admin/.env.example`  | `apps/admin/.env.local` | Public Firebase Web app configuration                      |
| `apps/mobile/.env.example` | `apps/mobile/.env`      | Same public configuration for Expo and the PWA             |

Follow [Firebase setup](firebase-setup.md) for Email/Password enablement, credentials
and first-administrator creation. Restart the API and clients after configuration.

## Run the migration

With the database available, from the repository root in PowerShell:

```powershell
Push-Location backend
uv run alembic upgrade head
Pop-Location
```

For the Docker API, use `docker compose run --rm api alembic upgrade head` after
rebuilding the API image. Open the admin dashboard, sign in as a verified
administrator and select **Manage prayer library**.

## Verification and remaining work

- Backend: 50 tests passed; three live infrastructure tests skipped.
- Ruff lint/format and mypy passed (26 application source files).
- JavaScript: 17 existing tests passed; admin ESLint passed.
- All migrations upgrade/downgrade on SQLite; PostgreSQL offline migration SQL
  generation passed. No live database migration was applied.
- Admin type checking was attempted: it reports the missing `@prayerpath/auth`
  workspace installation and a related implicit callback type. No production
  build or browser verification is claimed for this increment.

Backend tests cover permissions, duplicate slugs, category deactivation without
losing guide references, guide editing/archiving, invalid references, rejection of
premature publication, audit records, pagination and migration upgrade/downgrade.
A later test (added in Phase 8, see `docs/progress.md` for current totals) covers
category deletion: blocked with 409 while a guide references it, then succeeding
once that reference is cleared.
Upload tests also cover failed verification, storage outages, duplicate completion,
role revocation, signed request parameters, and conditional copy when a staging
object changes.
SQLite tests do not establish PostgreSQL row-lock or production migration behavior.

The admin source passes ESLint. A current production build and interactive form
check remain blocked by the missing Firebase workspace dependencies. Run
`npm install` from the project root to install the declared packages and refresh
the lockfile. Live Firebase and PostgreSQL checks are still outstanding.
The latest installation retry also failed with npm registry `EACCES`; the owner
must run `npm install` from their terminal before frontend build verification.

Phase 2 code is implemented; acceptance remains incomplete until a real PDF can
be uploaded and downloaded with the configured private R2 bucket and a live
Firebase administrator session. R2 tests use mocks; bucket privacy, browser CORS
and staging cleanup have not been verified against a real account. Upload checks
validate the PDF header, not its full structure or safety. Extraction and content review have since been implemented in [Phase 3](phase-3.md),
with live acceptance still pending. Member programme generation and exports remain
subsequent work. Nothing has been deployed to production.
