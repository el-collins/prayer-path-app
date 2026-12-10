# Set up PrayerPath sign-in

The member PWA, Android app and admin dashboard use the same Firebase project.
Firebase handles passwords. The API verifies ID tokens and stores profiles and
roles in PostgreSQL. No Firebase project has been created for you yet.

## 1. Create the Firebase project

1. Open the [Firebase console](https://console.firebase.google.com/) and create a
   project for PrayerPath.
2. Register a **Web app** in Project settings. The Firebase JavaScript SDK also
   serves our Expo Android app; native Google sign-in is not part of this phase.
3. Under Authentication, enable **Email/Password** sign-in. Configure a password
   policy and enable email enumeration protection.
3b. Also enable the **Google** sign-in provider (used on the web PWA and admin
    dashboard only — see [Phase 8](phase-8.md)). No extra Google Cloud Console
    OAuth client is needed for the web flow; Firebase provisions one itself.
4. Add `localhost` and your eventual PWA/admin hostnames to Authentication's
   authorized domains. Use HTTPS for deployed sites. Google sign-in in
   particular will fail on any hostname not in this list.
5. Copy the web app's `apiKey`, `authDomain`, `projectId` and `appId`. These are
   public client configuration, not the private service-account key.

References: [Firebase password authentication](https://firebase.google.com/docs/auth/web/password-auth),
[Firebase setup](https://firebase.google.com/docs/web/setup),
[Expo Firebase integration](https://docs.expo.dev/guides/using-firebase/).

## 2. Configure the two clients

Copy each `.env.example` only if its local environment file does not already
exist. Preserve any API URL you have already configured.

| Firebase field | `apps/mobile/.env`                 | `apps/admin/.env.local`            |
| -------------- | ---------------------------------- | ---------------------------------- |
| `apiKey`       | `EXPO_PUBLIC_FIREBASE_API_KEY`     | `NEXT_PUBLIC_FIREBASE_API_KEY`     |
| `authDomain`   | `EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN` | `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN` |
| `projectId`    | `EXPO_PUBLIC_FIREBASE_PROJECT_ID`  | `NEXT_PUBLIC_FIREBASE_PROJECT_ID`  |
| `appId`        | `EXPO_PUBLIC_FIREBASE_APP_ID`      | `NEXT_PUBLIC_FIREBASE_APP_ID`      |

Restart Expo/Next.js after changing these values. Rebuild production exports after
changing client configuration because public variables are embedded at build time.
Until all four values exist, both apps show a setup message and offer no fake login.

## 3. Configure the backend

In the root `.env`, set `FIREBASE_PROJECT_ID` to the same project ID.

For a host API, use Application Default Credentials with a service-account JSON
file stored outside the repository. Download it from the Firebase project's
service-account settings. Keep it private and do not paste it into chat.
In the PowerShell terminal that will start the API:

```powershell
$env:GOOGLE_APPLICATION_CREDENTIALS = 'C:\path\outside-the-repository\prayerpath-service-account.json'
```

For the Compose API, `GOOGLE_APPLICATION_CREDENTIALS` on the host is not enough:
the container cannot read that path. Set `FIREBASE_SERVICE_ACCOUNT_JSON` in the
root `.env` to the compact JSON wrapped in **single quotes**, preserving JSON's
escaped newlines. This variable is loaded only by backend services. Leave it blank
when using host Application Default Credentials.

A platform whose env var UI mangles multiline/quote-heavy values (Coolify's,
for example) can instead be given the **base64** encoding of the same JSON —
`base64 -w0 service-account.json` — and the backend accepts either form
automatically (`app/services/identity.py`'s `parse_service_account` tries raw
JSON first, then falls back to base64-decoding).

Never put this JSON in a `NEXT_PUBLIC_` or `EXPO_PUBLIC_` variable. The repository
ignores `.env` files. Do not commit the downloaded JSON file either.

Verification checks token validity and revocation. Missing credentials or provider
outages fail closed. This implementation intentionally refuses
`FIREBASE_AUTH_EMULATOR_HOST`; automated API tests override the verifier only in
the test process. See [Firebase token verification](https://firebase.google.com/docs/auth/admin/verify-id-tokens)
and [revocation checks](https://firebase.google.com/docs/auth/admin/manage-sessions).

## 4. Install and migrate

From the repository root, run these individually. They work in Windows PowerShell
without `&&`:

```powershell
npm install
uv sync --locked --project backend
docker compose --profile monitoring up --build --wait postgres redis worker flower
uv run --project backend alembic -c backend/alembic.ini upgrade head
uv run --project backend uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

If using the Compose API instead of the host API, run
`docker compose run --rm api alembic upgrade head` followed by
`docker compose up --build --wait api`. Stop any host API already using port 8000.
Migrations are explicit; API startup does not modify the schema.

In separate terminals, start `npm run dev -- --max-workers 1` and
`npm run dev:admin`. Configure `CORS_ORIGINS` for the actual PWA/admin origins.

## 5. Create the first administrator

1. Create your account in the member PWA.
2. Send a verification email from your account screen, follow its link, and tap
   **Check verification**. This refreshes Firebase and your stored backend profile.
3. Find that account's UID in Firebase Authentication's user list.
4. From `backend/`, run this explicit local bootstrap command:

```powershell
uv run python -m app.bootstrap_admin --firebase-uid YOUR_FIREBASE_UID
```

For a Compose backend, use
`docker compose run --rm api python -m app.bootstrap_admin --firebase-uid YOUR_FIREBASE_UID`
from the repository root.

Bootstrap accepts an existing active, verified account, records an audit entry,
and refuses to run once a superadmin exists. Signing up never grants an admin
role. There is no public role-editing endpoint. Sign into the admin site with the
same account. Later admin-management features will need superadmin authorization.

## 6. Verify the live flow

- Create two ordinary member accounts. Each must see and update only its own profile.
- Sign out and reload. Then sign in again and confirm the saved name.
- Test password reset and email verification with real inboxes.
- Confirm ordinary users cannot open administration.
- Confirm the bootstrap account can open the dashboard and see real counts.
- Deactivate an account in the database or revoke its Firebase sessions and confirm
  access is rejected on the next protected request.
- Check native sign-in persistence and sign-out on an Android device. Native
  session data uses SecureStore; web persistence is managed by the Firebase SDK.

Firebase configuration, native persistence and live email delivery still require
your project and devices. Unit tests do not substitute for these checks.
