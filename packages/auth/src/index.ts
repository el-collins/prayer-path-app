import {
  getApps,
  initializeApp,
  type FirebaseApp,
  type FirebaseOptions,
} from "firebase/app";
import {
  onIdTokenChanged,
  sendPasswordResetEmail as firebasePasswordReset,
  type Auth,
  type User,
} from "firebase/auth";
import { useEffect, useState } from "react";

export {
  createUserWithEmailAndPassword,
  getAuth,
  getRedirectResult,
  GoogleAuthProvider,
  initializeAuth,
  onIdTokenChanged,
  signInWithEmailAndPassword,
  signInWithPopup,
  signInWithRedirect,
  sendEmailVerification,
  signOut,
} from "firebase/auth";
export type { Auth, User } from "firebase/auth";

export async function sendPasswordResetEmail(
  auth: Auth,
  email: string,
): Promise<void> {
  try {
    await firebasePasswordReset(auth, email);
  } catch (error) {
    // Keep the same response even if enumeration protection has not been enabled yet.
    if (
      typeof error === "object" &&
      error !== null &&
      "code" in error &&
      error.code === "auth/user-not-found"
    )
      return;
    throw error;
  }
}

export function configuredApp(options: FirebaseOptions): FirebaseApp | null {
  if (
    !options.apiKey ||
    !options.authDomain ||
    !options.projectId ||
    !options.appId
  )
    return null;
  return (
    getApps().find((app) => app.name === "[DEFAULT]") ?? initializeApp(options)
  );
}

export function useAuthState(auth: Auth | null) {
  const [state, setState] = useState<{ user: User | null; ready: boolean }>({
    user: null,
    ready: !auth,
  });
  useEffect(() => {
    if (!auth) return;
    return onIdTokenChanged(
      auth,
      (user) => setState({ user, ready: true }),
      () => setState({ user: null, ready: true }),
    );
  }, [auth]);
  return state;
}

export function authErrorMessage(error: unknown): string {
  const code =
    typeof error === "object" && error !== null && "code" in error
      ? error.code
      : "";
  switch (code) {
    case "auth/invalid-email":
      return "Enter a valid email address.";
    case "auth/weak-password":
    case "auth/password-does-not-meet-requirements":
      return "Choose a stronger password that meets the account requirements.";
    case "auth/too-many-requests":
      return "Too many attempts. Please wait and try again.";
    case "auth/network-request-failed":
      return "Unable to connect. Check your internet connection.";
    case "auth/email-already-in-use":
      return "Unable to create this account. Try signing in or resetting your password.";
    case "auth/invalid-credential":
    case "auth/user-not-found":
    case "auth/wrong-password":
      return "The email or password is incorrect.";
    case "auth/user-disabled":
      return "This account is unavailable. Contact the administrator.";
    case "auth/popup-closed-by-user":
    case "auth/cancelled-popup-request":
      return "Sign-in was cancelled.";
    case "auth/popup-blocked":
      return "Your browser blocked the sign-in popup. Allow popups and try again.";
    case "auth/account-exists-with-different-credential":
      return "An account already exists with this email using a different sign-in method.";
    default:
      return "Sign-in is unavailable. Please try again later.";
  }
}
