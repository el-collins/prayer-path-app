// Native builds never render the Google sign-in button (web-only, see
// auth-form.tsx's Platform.OS check), so there is nothing to draw here.
// google-icon.web.tsx supplies the real icon for the web/PWA build.
export function GoogleIcon() {
  return null;
}
