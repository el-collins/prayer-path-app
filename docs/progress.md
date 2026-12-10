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
| 6 — AI/hybrid programmes | Not started                                                                                             | Provider-specific generation, hybrid allocation, labels, usage/versioning        |
| 7 — Export/history       | Not started                                                                                             | PDF/DOCX, selected days, export storage, history/archive                         |
| 8 — Release              | Deployment Dockerfiles for admin/PWA (backend's already existed)                                        | `docker build`-test each image, Coolify deploy, security, rate limits, monitoring, backups, PWA/APK verification |

Remaining cross-phase administration: user/role management UI, full dashboard
metrics, operational job/audit views, settings and content retention. Offline
programme reading and notifications are optional later enhancements.

Current local evidence: full backend run passed 83 tests with four infrastructure/OCR
skips; the programme suite alone passed 20 tests, covering batch creation, dispatch
failure/retry recovery, duplicate delivery, partial mid-batch failure and resumption,
stale-lease recovery, and multi-batch sequencing. All 21 JavaScript tests passed.
Backend Ruff and mypy (35 source files), shared API client TypeScript, SQLite
migration round trips (including the new batches/plan migration) and PostgreSQL
offline migration SQL passed. `npm install` succeeded this session, refreshing
`package-lock.json`; with it, member/admin/api-client/auth type checks, `npm run
build:admin`, `npm run build:pwa` and `npm test` all pass. `npm run lint` now runs
and surfaces two pre-existing, unrelated findings (`apps/mobile/metro.config.cjs`,
`apps/mobile/tests/secure-storage.test.mjs`). Docker Desktop's engine was not
running this session, so live PostgreSQL/Redis/worker and device/browser UI
acceptance remain pending.

A new `OllamaIdentifier` adapter (`backend/app/services/extraction/identifier.py`)
lets `AI_PROVIDER=ollama` call a self-hosted Ollama server's native `/api/chat`
with `x-api-key` auth, as an alternative to the `json_http` gateway contract;
covered by a new test and the full suite above. `apps/admin/Dockerfile` and
`apps/mobile/Dockerfile` (with `apps/mobile/nginx.conf`) now exist for
production deployment, plus a root `.dockerignore`; see
[deployment](deployment.md). Their underlying build steps (`next build` with
`output:"standalone"`, `expo export --platform web`) passed locally, but the
Dockerfiles themselves are untested — this session's Docker engine was
unreachable.

Detailed reports: [Foundation](phase-0.md), [Accounts](phase-1.md),
[Library](phase-2.md), [Extraction and review](phase-3.md),
[Original programmes](phase-4.md), [Programme batches](phase-5.md).
Setup: [Firebase](firebase-setup.md), [R2](r2-setup.md),
[PWA and APK distribution](pwa-and-apk.md), [Deployment](deployment.md).

Continuation brief: [Claude handoff](claude-handoff.md) covers the current baseline,
known blockers and the proposed Phase 5 implementation sequence.
