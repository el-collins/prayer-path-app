# PrayerPath build progress

Updated: 2026-12-10. “Implemented” means code exists; acceptance requires the live
checks listed in each phase report. No production release has been deployed.

| Phase                    | Implementation                                                                                          | Acceptance / remaining work                                                      |
| ------------------------ | ------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| 0 — Foundation           | Monorepo, API, clients, Docker, CI, branding, PWA shell                                                 | Historical client checks passed; live infrastructure checks remain pending       |
| 1 — Accounts             | Firebase integration, profile, role checks, protected admin                                             | Real Firebase flows and current client builds pending                            |
| 2 — Library              | Guides/categories, private PDF uploads, retries, document screens                                       | Live R2 privacy/CORS and end-to-end upload checks pending                        |
| 3 — Extraction/review    | Page extraction, OCR fallback, durable jobs, adapter contract, manual/AI draft review, publication APIs | Real OCR, live worker/R2/Firebase, browser checks and chosen AI provider pending |
| 4 — Original programmes  | Creation, random/balanced selection, immutable snapshots, overview, reader, completion                  | Backend/client tests pass; live database and member UI acceptance pending        |
| 5 — Programme batches    | Planning/plan table split from generation, durable batches, lease/retry, progress APIs and member UI   | Backend/client tests pass; live PostgreSQL/Redis/worker and device UI acceptance pending |
| 6 — AI/hybrid programmes | AI-assisted/hybrid generation, adapter pair (json_http/ollama), provenance, labels, usage tracking     | Backend/client tests pass; no live AI provider test, device UI acceptance pending |
| 7 — Export/history       | PDF/DOCX export jobs, content-version reuse, incomplete-export notes, archive/delete                    | Backend/client tests pass; no live worker/R2 test, device UI acceptance pending |
| 8 — Release              | Docker healthchecks, base64 Firebase credential support, rate limiting, request logging, Google sign-in (web, with icon), 5 real Coolify-deploy bugs found and fixed (2 by me, 3 directly by the user), category hard-delete, combined guide-create+upload UX, visible approved/total prayer counts, AI-extracted points now auto-approved (not one-by-one), identify now auto-chains after extract, a real stuck-Celery-worker production incident diagnosed and fixed (no worker resource deployed, then its healthcheck needed to be CMD-based not HTTP, then a worker-healthcheck timeout/app-ref bug fixed in code), identification's literal-match check made whitespace-insensitive (self-hosted Ollama model reformats line breaks when quoting text, was failing real pages) | Confirming all 3 resources are fully up end-to-end, security, monitoring, backups, PWA/APK verification, Google sign-in not yet exercised live |

Remaining cross-phase administration: user/role management UI, full dashboard
metrics, operational job/audit views, settings and content retention. Offline
programme reading and notifications are optional later enhancements.

Current local evidence: full backend run passed 116 tests with four infrastructure/OCR
skips; new coverage since Phase 7 includes `test_identity.py` (3 tests, for the
new base64-fallback Firebase credential parsing) and `test_rate_limit.py`
(2 tests, proving the new in-memory limiter is a no-op by default and
enforces correctly once enabled). All 26 JavaScript tests passed (unchanged —
Google sign-in has no automated coverage, since it needs a live Firebase
project and a real browser). Backend Ruff and mypy (40 source files), shared
API client TypeScript, SQLite migration round trips passed. `npm run typecheck`
(admin/mobile/api-client/auth), `npm run build:admin`, `npm run build:pwa` and
`npm test` all pass. `npm run lint` surfaces the same two pre-existing,
unrelated findings as before (`apps/mobile/metro.config.cjs`,
`apps/mobile/tests/secure-storage.test.mjs`). Docker Desktop's engine was not
running this session, so live PostgreSQL/Redis/worker, R2, a real AI provider
and device/browser UI acceptance remain pending; the user is deploying the
current images to Coolify directly and reporting back errors as they appear —
two real bugs (a nested-`node_modules` admin Dockerfile copy, and an
IPv6/`localhost` healthcheck failure on Alpine) were found and fixed this way,
neither reproducible without an actual deploy.

Google sign-in (`packages/auth`, admin's `sign-in-form.tsx`, the PWA's
`auth-form.tsx`) is web-only, added alongside the existing email/password
form per the user's choice — see [Phase 8](phase-8.md) for the popup-vs-
redirect split between admin and the PWA, and why. No native Android/iOS
support exists; that needs a separate OAuth client per platform.

Export rendering uses two new pure-Python dependencies, `reportlab` (PDF) and
`python-docx` (DOCX) — both pip-installable with no system binary, unlike
`ocrmypdf`'s Tesseract/Ghostscript requirement from Phase 3. Exported files are
written to the existing R2 bucket via a new `upload_bytes` storage method and
served back through the existing presigned-download method.

A new `OllamaIdentifier` adapter (`backend/app/services/extraction/identifier.py`)
and matching `OllamaGenerator` (`backend/app/services/generation/generator.py`)
let `AI_PROVIDER=ollama` call a self-hosted Ollama server's native `/api/chat`
with `x-api-key` auth, as an alternative to the `json_http` gateway contract for
both extraction and generation. `apps/admin/Dockerfile` and
`apps/mobile/Dockerfile` (with `apps/mobile/nginx.conf`) exist for production
deployment, plus a root `.dockerignore`; see [deployment](deployment.md). Their
underlying build steps (`next build` with `output:"standalone"`, `expo export
--platform web`) passed locally, but the Dockerfiles themselves are untested —
this session's Docker engine was unreachable.

Detailed reports: [Foundation](phase-0.md), [Accounts](phase-1.md),
[Library](phase-2.md), [Extraction and review](phase-3.md),
[Original programmes](phase-4.md), [Programme batches](phase-5.md),
[AI/hybrid programmes](phase-6.md), [Export and history](phase-7.md),
[Release hardening](phase-8.md).
Setup: [Firebase](firebase-setup.md), [R2](r2-setup.md),
[PWA and APK distribution](pwa-and-apk.md), [Deployment](deployment.md).

Continuation brief: [Claude handoff](claude-handoff.md) covers the current baseline,
known blockers and the rest of Phase 8's remaining work.
