# PWA and direct APK distribution

PrayerPath's member app has one Expo codebase. Android users can use an APK or the PWA. iPhone users can use the PWA without an App Store release. The Next.js application is only for administration.

## Build the PWA

Configure `EXPO_PUBLIC_API_BASE_URL` to the public HTTPS backend URL, then run:

```bash
npm run build:pwa
```

The static site is exported to `apps/mobile/dist`. Deploy that directory at the root of an HTTPS domain on a static host. For a local production preview:

```bash
python -m http.server 8082 --directory apps/mobile/dist
```

Add `http://localhost:8082` to backend `CORS_ORIGINS` for the local preview connection check. Do not expect Python's basic static server to handle future deep links. The deployed host must serve real static files first and rewrite other navigation paths to `index.html`; the included `_redirects` supports hosts using that format. `_headers` disables stale service-worker and manifest caching on hosts supporting that format. Configure equivalent rules on other providers.

This is a single-page export because member programmes will have private, dynamically created URLs. Do not prerender member data into static public pages.

## Install

- **iPhone:** open the HTTPS site in Safari, tap Share, then Add to Home Screen (enable Open as Web App if offered).
- **Android:** use the browser's Install app / Add to Home screen menu.
- **Desktop:** use the install option in a supported browser.

The manifest defines a standalone window, app identity, colors and a square icon. The icon declares its actual generated size; browsers scale it for the device. Its generous margins support system masks. Safari receives an explicit Apple touch icon.

## Offline behavior in Phase 0

The service worker stores only an informational offline page. Online navigation goes to the network; failed navigation shows that page. It does not store member data, API responses, tokens or programmes. The connection check reports network failure honestly. Offline prayer reading requires a separate design for per-user storage, logout cleanup, content versioning and progress synchronization in a later phase.

Service-worker registration skips Metro development scripts. Test installation and offline handling against the production export. A newly installed worker controls subsequent navigation; reload once before checking offline mode. Worker updates take over after existing controlled tabs close, avoiding a forced refresh during reading.

## Android APK

`apps/mobile/eas.json` includes an `apk` profile using internal distribution and `android.buildType=apk`. Once native features are ready, set the Android package identifier, link an Expo project and configure signing, then build through EAS or a local Android build environment. EAS usage and quotas depend on the selected account plan; the PWA does not depend on EAS.

Keep the signing key safe and reuse it for updates. Host the signed release APK on an HTTPS download page with a version and checksum. Direct APK distribution requires users to allow installation from their browser. No APK has been built, signed or uploaded during Phase 0.

## Release verification still required

1. Build and serve the actual Expo production export over HTTPS.
2. Install on a physical iPhone and Android device; check icon, title and standalone launch.
3. Close and reopen the installed app; check deep links and login once implemented.
4. Disconnect networking and verify the offline page; reconnect and retry.
5. Deploy a changed worker, close existing windows and verify the new version activates.
6. Confirm the API permits only the intended frontend origins.

References: [Expo PWA guide](https://docs.expo.dev/guides/progressive-web-apps/), [Expo Router installation](https://docs.expo.dev/router/installation/), [NativeWind installation](https://www.nativewind.dev/docs/getting-started/installation).
