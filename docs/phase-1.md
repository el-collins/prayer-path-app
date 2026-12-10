# Phase 1: authentication and database

Date: 2026-12-09. **Implemented; acceptance verification is incomplete.** The owner
requested continued building after the Phase 0 report. Its outstanding Docker and
mobile lint checks remain open; they are not treated as passed.

## Implemented

- Firebase Admin SDK verification behind an identity-provider interface, including
  revocation checks, fail-closed configuration handling and sanitized errors.
- Automatic provisioning by verified Firebase UID, with duplicate-request handling.
  Roles come from the database, never client input or Firebase role claims.
- `GET /api/v1/me`, `PATCH /api/v1/me`, authenticated category listing and
  `GET /api/v1/admin/overview`. Profile updates allow only the display name.
- Inactive-account rejection and verified-email enforcement for administrator access.
- SQLAlchemy user/category/audit models and Alembic migration
  `0001_accounts_categories`, including ten category seeds.
- One-time local superadmin bootstrap with a transaction lock and audit entry.
- Member sign-in, sign-up, password reset, email verification, profile editing,
  category display and sign-out screens; account-specific query keys.
- Server-protected Next.js administration, a same-origin session endpoint and
  HttpOnly, SameSite cookies (Secure in production). Firebase ID tokens are
  reverified against the API on each protected server render.
- Shared auth helpers and typed account client. Native persistence uses encrypted
  SecureStore chunks so large Firebase sessions do not exceed per-item limits.

## Verification

- Backend: 34 tests passed; three live integration tests skipped explicitly.
- Backend Ruff lint/format and mypy passed (21 source files). Admin ESLint passed.
- JavaScript: 17 tests passed, covering authenticated requests, API errors, PWA
  caching boundaries and native session-storage round trips, write failure, logout ordering and an in-flight administrator token refresh.
- Initial migration upgrade/downgrade and category seeds passed on SQLite; PostgreSQL
  migration SQL generation passed. A live PostgreSQL test checks metadata parity,
  repeated migration application, provisioning and downgrade in a temporary schema.
- Updated client builds/type checks currently await installation of Firebase and
  SecureStore. Registry access is denied in this session. `package-lock.json` still
  needs npm to resolve the newly declared dependencies; do not use `npm ci` until
  that installation has refreshed it.
- Real Firebase tokens, mail delivery, browser/native persistence and end-to-end
  sign-in are unverified because the owner has not created a Firebase project yet.

No live data was migrated and no administrator was promoted during implementation.

## Setup and remaining checks

Follow [Firebase setup](firebase-setup.md). It lists public client variables,
backend credentials, migration commands and the administrator bootstrap process.
Do not expose a service-account key in the clients.

After installation, run the README's type, lint, test and build checks. Run the
integration tests with PostgreSQL, Redis and Celery available. In PowerShell:

```powershell
$env:RUN_INTEGRATION_TESTS = '1'
uv run --project backend pytest backend/tests -m integration
Remove-Item Env:RUN_INTEGRATION_TESTS
```

The PostgreSQL test uses a transaction and a unique temporary schema; it does not
drop application tables. Review dependency audit details in the owner's terminal.
Phase 1 acceptance remains pending. At the owner�s request, Phase 2 guide and
category management has started while external setup is pending; see [Phase 2](phase-2.md).
