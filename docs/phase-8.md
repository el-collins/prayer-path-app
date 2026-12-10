# Phase 8 — Release hardening

Updated: 2026-12-10. In progress; this report covers only what has landed so
far (Docker healthchecks, basic rate limiting and request logging, a Firebase
credential fix found during deployment, two Docker build bugs found during a
real Coolify deploy, and Google sign-in on the web clients). Security,
monitoring, backups and device/APK acceptance remain open — see Acceptance
still required.

## Implemented

- **Docker healthchecks**, added after Coolify reported "Running (no
  healthcheck)" for the PWA on a real deploy attempt:
  - `backend/Dockerfile`: `backend/healthcheck.py` probes the api's
    `/api/v1/health` liveness endpoint first, and falls back to
    `celery inspect ping` if that fails — one script was meant to work for
    both the api and worker resources (same image, different start command)
    with no extra per-resource healthcheck configuration. **Correction, found
    live on Coolify after the worker resource was actually deployed**: a
    worker container kept getting marked unhealthy and rolled back even
    though Celery itself was running fine and successfully processing
    `process_document` tasks. Two real problems, both now fixed:
    - `worker_healthy()`'s `celery ... inspect ping` call used
      `-A app.workers.celery_app` with no explicit `:celery_app` — missing
      the attribute name every other invocation uses (`docker-compose.yml`'s
      worker healthcheck, the retry command above). Confirmed locally that
      Celery can still resolve the app this way via its own fallback
      discovery, so this wasn't a hard failure, but it was an unintentional
      inconsistency depending on Celery-internal behavior instead of being
      explicit — now pinned to `app.workers.celery_app:celery_app`
      everywhere.
    - More importantly: `api_healthy()` (3s) plus `worker_healthy()` (10s)
      could together take close to, or over, the Dockerfile `HEALTHCHECK`'s
      own `--timeout=10s` for the *whole* script — on a worker-only
      container, `api_healthy()` always fails first (nothing listens on
      port 8000), so every probe paid both costs back to back. If Docker's
      own per-probe timeout fires before the script returns, that probe
      counts as failed regardless of what the script would have reported,
      which stacks up to `--retries=3` and triggers Coolify's "not healthy,
      rolling back" behavior — independent of whether Celery is actually
      fine. Tightened to 2s + 7s (9s total, under the 10s ceiling).
    - **Workaround already applied in production** (this was the actual fix
      that got the live worker resource staying up, before the above code
      fix existed): Coolify's own dashboard Healthcheck, set to check type
      **Container command** running `celery -A
      app.workers.celery_app:celery_app inspect ping` directly — bypassing
      `healthcheck.py` and its `api_healthy()` branch entirely for this
      resource. This is fine to leave in place even with the script fixed;
      it's one less moving part for a container that's never going to serve
      HTTP.
  - `apps/admin/Dockerfile`: a new unauthenticated
    `GET /api/health` route (`apps/admin/app/api/health/route.ts`), probed
    with a plain Node `http.get` (no extra dependency).
  - `apps/mobile/Dockerfile` (PWA): a new `GET /healthz` location in
    `nginx.conf` returning a plain `200 ok`, probed with `wget` (already in
    the `nginx:alpine` base image).
- **Firebase service-account parsing now accepts base64**
  (`app/services/identity.py`'s new `parse_service_account`): found while the
  user was deploying to Coolify and base64-encoded
  `FIREBASE_SERVICE_ACCOUNT_JSON` (`base64 -w0`) to avoid Coolify's env-var UI
  mangling a raw multiline JSON value. The code previously only accepted raw
  JSON (`json.loads` directly); it now tries raw JSON first and falls back to
  base64-decoding, so either form works without the deployer needing to know
  which one the backend expects.
- **Rate limiting**: `RateLimiter` (`app/core/rate_limit.py`), a small,
  dependency-free, in-memory fixed-window limiter keyed by client IP, wired
  into `create_app()` as a middleware when `RATE_LIMIT_ENABLED=true`
  (default `false`, so existing behavior and every prior test is unchanged
  unless explicitly turned on). `slowapi` was tried first and removed: its
  `SlowAPIMiddleware` auto-detects the current route by walking `app.routes`
  and checking `hasattr(route, "endpoint")`, but this project's installed
  FastAPI version wraps included routers in a different internal object
  (`_IncludedRouter`) that has no `.endpoint` attribute — so slowapi silently
  treated every request as unmatched and exempt, enforcing nothing. A plain
  custom limiter avoids depending on FastAPI's routing internals at all.
  Single-process only (in-memory): documented as a known limitation, not a
  bug, since there is no shared store (Redis) wired in for it yet.
- **Request logging**: a middleware in `create_app()` logs
  `method`, `path`, `status` and `duration_ms` for every request via a new
  `app.request` logger, in the same `key=value` single-line style the
  service layer already uses (e.g. `programme_batch_failed batch_id=...`).
  `app/core/logging.py`'s `configure_logging(settings)` sets the root
  logger's level and format from the new `LOG_LEVEL` setting (default
  `INFO`); it is called once per `create_app()`, and is itself idempotent
  (`logging.basicConfig` no-ops once a handler exists, though the level is
  still re-applied on every call).
- New settings: `LOG_LEVEL`, `RATE_LIMIT_ENABLED`, `RATE_LIMIT_PER_MINUTE`
  (`.env.example` updated to match).
- **Two real Docker build/runtime bugs**, found on the user's own Coolify
  deploy attempts, not locally (Docker's engine stayed unreachable all
  session):
  - PWA/admin/backend healthchecks all probed `http://localhost/...`;
    Alpine/musl can resolve `localhost` to `::1` first, and none of these
    images listen on IPv6, so the probe hit a dead socket and Coolify marked
    the container unhealthy. All three now probe `127.0.0.1` explicitly.
  - `apps/admin/Dockerfile`'s builder stage copied only
    `/repo/node_modules` out of the deps stage. `package-lock.json` hoists a
    stray `tailwindcss@3.4.19` (pulled in transitively by something else in
    the workspace) to the repo root and nests admin's real
    `tailwindcss@4.3.5` under `apps/admin/node_modules` to avoid the clash —
    ordinary npm workspace dedup behavior. The partial copy silently dropped
    that nested directory, so `@tailwindcss/postcss` resolved the wrong
    major (or nothing) and the build failed with
    `Can't resolve 'tailwindcss'`. Fixed by copying the whole deps image
    instead of just its top-level `node_modules`. `next.config.ts` also now
    sets `turbopack.root` explicitly to the repo root; this did not turn out
    to be the actual fix, but is a reasonable thing to pin down explicitly
    in a monorepo regardless.
- **Google sign-in**, web only (PWA + admin dashboard), added alongside the
  existing email/password form, not replacing it — per the user's explicit
  choice. No native Android/iOS support: that needs a separate OAuth client
  per platform and a dev-client rebuild, out of scope here.
  - `packages/auth/src/index.ts` now re-exports `GoogleAuthProvider`,
    `signInWithPopup`, `signInWithRedirect` and `getRedirectResult` from
    `firebase/auth`, and `authErrorMessage` gained cases for
    `auth/popup-closed-by-user`, `auth/popup-blocked` and
    `auth/account-exists-with-different-credential`.
  - Admin (`sign-in-form.tsx`) uses `signInWithPopup` — it only ever runs in
    a desktop browser tab, where a popup is reliable.
  - The PWA (`auth-form.tsx`, shared with the native RN tree but gated
    behind `Platform.OS === "web"`) uses `signInWithRedirect` instead: an
    installed/standalone PWA has no browser chrome to host a popup, so
    redirect is the reliable choice there. A `useEffect` calls
    `getRedirectResult(auth)` once on mount to surface any error from a
    completed redirect (a successful sign-in is already picked up by the
    existing `onIdTokenChanged`-based `useAuthState` hook without this call).
  - The buttons carry the standard multi-color Google "G" mark (inline SVG,
    no new dependency). Admin renders it directly; the PWA uses a
    `google-icon.web.tsx`/`google-icon.tsx` platform split — the mobile/
    native build has no SVG renderer installed (no `react-native-svg`
    dependency), but the button itself is already web-only, so the native
    file just returns `null` and is never actually invoked.
  - Requires the Google provider enabled in the Firebase console (the user
    did this already) and every deployed hostname — PWA and admin — listed
    under Authentication's authorized domains, or the redirect/popup fails;
    see [Firebase setup](firebase-setup.md).
- **Three more deploy bugs, found and fixed by the user directly against
  their live Coolify instance** (not by me — recorded here per the usual
  practice of tracking what's actually true of the deployed system):
  - `apps/admin/Dockerfile`: the three final `COPY --from=builder` layers
    gained `--chown=nextjs:nextjs`, and a `.next/cache` directory is now
    created and chowned to `nextjs` before `USER nextjs` takes over. Next's
    standalone server writes to `.next/cache` at runtime; without the
    chown, those files were root-owned and the non-root `nextjs` user
    couldn't write to them.
  - `backend/Dockerfile`: the api role's default `CMD` now runs
    `alembic upgrade head` before starting `uvicorn`, so every deploy
    migrates the database automatically. The worker resource overrides
    `CMD` entirely (per `docs/deployment.md`) and is unaffected. This is
    single-instance-safe only — if the api resource is ever scaled to more
    than one replica, concurrent containers would race running the
    migration together; not a concern at the current scale, but worth
    revisiting before scaling api horizontally.
  - `apps/admin/app/api/session/route.ts`: the same-origin check compared
    the request's `Origin` header against `request.nextUrl.origin`, which
    behind Coolify's reverse proxy resolves to the container's *internal*
    address (`http://0.0.0.0:3000`, from `HOSTNAME=0.0.0.0`) rather than the
    public hostname — so the check failed for every request. It now prefers
    an explicit `ADMIN_ORIGIN` env var if set, else reconstructs the
    expected origin from `X-Forwarded-Host`/`X-Forwarded-Proto` (falling
    back to plain `Host`/the request's own protocol). Trusting those
    forwarded headers is safe only because Coolify's proxy is the sole
    entry point in front of this container; it would not be if the
    container were ever reachable directly from the public internet.
- **Category hard-delete**: prayer categories previously could only be
  deactivated (`is_active`), never removed — the admin noticed there was no
  delete action in the library UI. `DELETE /admin/categories/{id}`
  (`library.py`) 404s if missing, 409s ("still has prayer guides...") if any
  `PrayerGuide.category_id` still references it, otherwise deletes the row
  and records a `category.deleted` audit entry — matching the user's choice
  to block rather than cascade or auto-deactivate. `library-form.tsx` adds a
  two-tap "Delete this category" button (same pattern as the mobile
  programme workspace's delete) next to the existing save button, shown
  only when editing an existing category.
- **Guide-creation and review UX**, all in response to one admin's reported
  friction after actually using the library day to day:
  - Create-guide and PDF upload merged into one screen: `CreateGuideForm`
    creates the guide, then renders `DocumentUpload` inline immediately —
    no more creating the guide, then hunting for it in the list below to
    attach a PDF.
  - The library's draft-guide rows and the upload card now show whether a
    PDF is already attached ("No PDF yet" / "PDF upload pending" / "PDF
    uploaded") instead of always rendering a blank upload form.
  - `GuideRead` gained `approved_point_count`/`total_point_count`, shown
    next to Publish/Unpublish and in each guide's summary line — the admin
    had no way to tell whether "Publish approved prayers" had anything to
    actually publish.
  - AI-identified prayer points are now approved automatically on creation
    instead of needing one-by-one admin approval — see the Phase 8 note in
    [phase-3.md](phase-3.md#implemented-in-the-requested-order) for the full rationale and
    what's unaffected (manually-added points still default to draft).
  - Identify now auto-chains right after Extract finishes (same note in
    phase-3.md), instead of needing a second manual click every time — only
    when an AI adapter is configured; otherwise it's a silent no-op and
    manual review keeps working exactly as before.
  - Identification's literal-match check is now whitespace-insensitive —
    found running real identification against a self-hosted Ollama model,
    which reliably collapses a page's line breaks/spacing when quoting text
    back (not inventing wording, just reformatting it), which previously
    failed the whole page. See the Phase 8 note in
    [phase-3.md](phase-3.md#implemented-in-the-requested-order) for detail;
    nothing about the actual anti-hallucination guarantee changed.

## Scope boundary

- Rate limiting is per-process, per-IP, fixed-window — not distributed. A
  Coolify deployment scaled to more than one api container would let each
  instance enforce its own independent limit rather than one shared one.
  Moving to a Redis-backed limiter (the broker is already there) would close
  this gap, but was judged unnecessary for a single-instance deployment,
  which is what this phase actually targets.
- No endpoint has its own stricter limit yet — one global
  `RATE_LIMIT_PER_MINUTE` applies to every route uniformly. Tightening
  specific expensive endpoints (export/batch creation, document upload)
  individually is not implemented.
- Request logging is unstructured text (`key=value` pairs in one line), not
  JSON — matches the existing service-layer logging convention rather than
  introducing a second format. No log shipping/aggregation is configured.
- No monitoring/alerting, backup strategy, or additional security hardening
  (beyond what Phases 0–7 already had) exists yet; these remain open, see
  below.
- Google sign-in has no native/Android counterpart; a user on the APK build
  (once one exists) only sees email/password. Account linking between a
  pre-existing email/password account and a Google sign-in on the same
  address is handled by Firebase itself returning
  `auth/account-exists-with-different-credential`, surfaced as a plain
  message — no in-app credential-linking flow was built.

## Local verification

- Backend suite: **113 passed, 4 skipped** (same unchanged skip reasons).
  New coverage: `test_identity.py` (3 tests: raw JSON, base64-encoded JSON,
  and a rejected garbage value) and `test_rate_limit.py` (2 tests: disabled
  by default allows many requests; enabled with a limit of 3/minute returns
  exactly 3×200 then 2×429 across 5 requests).
- Backend Ruff and mypy (40 source files) passed.
- `npm run build:admin` passed, confirming the new `/api/admin/health` route
  compiles and is listed in the build's route table.
- After adding Google sign-in: `npm run typecheck`, `npm run build:admin`,
  `npm run build:pwa` and `npm test` (26 tests, unchanged — no new
  automated coverage of the Google flow itself, since it needs a live
  Firebase project and a real browser) all passed. `npm run lint` surfaces
  the same two pre-existing, unrelated findings as before.
- The nested-`node_modules` admin Dockerfile bug and the IPv6 healthcheck
  bug were both diagnosed from Coolify's own build/runtime logs plus a
  local `package-lock.json` read (confirming the two separate `tailwindcss`
  resolution entries) — not from an actual `docker build`, since Docker's
  engine stayed unreachable here all session.

## Acceptance still required

- The user is deploying the current images to Coolify directly and
  reporting back errors as they appear; no `docker build`/deploy has been
  run from this session itself. Several real bugs have already surfaced and
  been fixed this way across both rounds (admin Turbopack/nested-
  node_modules, IPv6 healthchecks, standalone-server cache permissions,
  automatic migrations on boot, the proxied same-origin check, and the
  worker resource's healthcheck — see above) — none of them were, or could
  have been, caught by the local test/build/lint suite, since they only
  manifest against the real Coolify proxy and a real container
  filesystem/user.
- The worker resource did not exist as a separate Coolify resource at all
  until this stretch — only api and pwa (plus the managed redis/postgres)
  were deployed, so queued extraction/identification jobs sat forever with
  nothing consuming them. Confirmed fixed live: a new resource running
  `--entrypoint "sh -c 'celery -A app.workers.celery_app:celery_app worker
  --loglevel=info --concurrency=2 --hostname=worker@%h'"` (via Coolify's
  Custom Docker options field — Dockerfile-based apps have no separate
  "start command" field), same env vars as api, now processes jobs; its
  `inspect ping` replies, and it's successfully run real `process_document`
  tasks.
- Google sign-in has not been exercised against a live Firebase project or
  a real browser from this session — the user enabled the provider in the
  Firebase console but it has not yet been clicked through end to end.
- Monitoring/alerting, a documented Postgres backup approach, and
  PWA/APK device acceptance are all still outstanding from Phase 8's scope
  per `docs/progress.md`.
- A per-endpoint or Redis-backed rate limit has not been built; only the
  single global in-memory limit described above.
