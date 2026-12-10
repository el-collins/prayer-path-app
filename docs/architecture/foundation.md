# Foundation architecture

The imported brief called the project Kingdom Prayers. The owner renamed it PrayerPath and added a member PWA and direct APK distribution during Phase 0.

The member app uses Expo Router for both native and web screens. NativeWind styles both platforms; TanStack Query handles API state. The web export adds a manifest, install icons and an offline navigation page. The Next.js dashboard remains a separate application. Shared API contracts live in `packages/api-client` so client error handling is consistent.

FastAPI exposes liveness separately from dependency readiness. The readiness service uses psycopg for a bounded `SELECT 1` and Redis PING, executing independent checks concurrently. No schema must exist for this probe. Phase 1 adds ORM models for users, prayer categories and administrative audits, with an explicit Alembic migration and category seeds. Celery has a single harmless smoke task and JSON serialization; no product generation exists yet. Redis result storage is temporary, and future job records must be authoritative in PostgreSQL as the brief specifies.

The Compose stack uses PostgreSQL 17 and Redis 7.4, a shared backend image for the API and workers, and optional Flower monitoring bound to localhost. These are development defaults, not a production deployment.

Expo SDK 57 was selected with the package versions in its official compatibility map and NativeWind 4.2.7, whose documentation explicitly supports SDK 57. Next.js uses the 16.x line. Python dependencies are locked. The owner installed the Phase 0 frontend dependencies and generated its lockfile. Phase 1 introduces Firebase and SecureStore; their installation and the corresponding lockfile refresh still require the owner's terminal because npm registry requests are denied in this session.

Firebase identity verification is isolated behind a backend provider interface. Each protected request verifies the token and its revocation state, then resolves the authoritative local role. New users are provisioned by Firebase UID. Profile updates expose no user ID or role fields. The first superadmin is created with an explicit local command and an audit entry.

The admin server exchanges a verified administrator ID token for a short-lived HttpOnly cookie; it rechecks identity and authorization through the API for each protected render. The cookie carries a Firebase ID token, not a Firebase session cookie. Client-side refresh keeps it current. The member app passes Firebase tokens as bearer credentials. Native SDK persistence uses SecureStore, while web persistence stays with Firebase.

See [Phase 1 status](../phase-1.md) for verification limits and [Firebase setup](../firebase-setup.md) for local configuration. AI, document storage and durable business jobs remain future work.

Sources: [Expo SDK 57 package compatibility map](https://github.com/expo/expo/blob/sdk-57/packages/expo/bundledNativeModules.json), [NativeWind setup](https://www.nativewind.dev/docs/getting-started/installation), [Next.js setup](https://nextjs.org/docs/app/getting-started/installation), [Celery startup](https://docs.celeryq.dev/en/stable/getting-started/first-steps-with-celery.html).
