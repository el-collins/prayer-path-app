"use client";
import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  authErrorMessage,
  GoogleAuthProvider,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  useAuthState,
  type User,
} from "@prayerpath/auth";
import { clientAuth } from "@/lib/firebase";
function GoogleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M17.64 9.2045c0-.6381-.0573-1.2518-.1636-1.8409H9v3.4814h4.8436c-.2086 1.125-.8427 2.0782-1.7959 2.7164v2.2581h2.9087c1.7018-1.5668 2.6836-3.874 2.6836-6.615z"
      />
      <path
        fill="#34A853"
        d="M9 18c2.43 0 4.4673-.8059 5.9564-2.1818l-2.9087-2.2581c-.8059.54-1.8368.8591-3.0477.8591-2.3441 0-4.3282-1.5831-5.0359-3.7104H.9573v2.3318C2.4382 15.9832 5.4818 18 9 18z"
      />
      <path
        fill="#FBBC05"
        d="M3.9641 10.71c-.18-.54-.2823-1.1168-.2823-1.71s.1023-1.17.2823-1.71V4.9582H.9573A8.996 8.996 0 000 9c0 1.4523.3477 2.8268.9573 4.0418L3.9641 10.71z"
      />
      <path
        fill="#EA4335"
        d="M9 3.5795c1.3214 0 2.5077.4541 3.4405 1.346l2.5818-2.5818C13.4632.8918 11.4259 0 9 0 5.4818 0 2.4382 2.0168.9573 4.9582L3.9641 7.29C4.6718 5.1627 6.6559 3.5795 9 3.5795z"
      />
    </svg>
  );
}
export function SignInForm() {
  const [auth] = useState(clientAuth);
  const { user, ready } = useAuthState(auth);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  async function openDashboard(current: User) {
    const response = await fetch("/api/session", {
      method: "POST",
      headers: { Authorization: `Bearer ${await current.getIdToken(true)}` },
    });
    if (!response.ok) {
      const body = await response.json();
      setMessage(body.error ?? "Unable to open administration.");
      return;
    }
    router.replace("/");
    router.refresh();
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!auth || busy) return;
    setBusy(true);
    setMessage("");
    try {
      await openDashboard(
        user ??
          (await signInWithEmailAndPassword(auth, email.trim(), password)).user,
      );
    } catch (error) {
      setMessage(authErrorMessage(error));
    } finally {
      setPassword("");
      setBusy(false);
    }
  }
  async function signInWithGoogle() {
    if (!auth || busy) return;
    setBusy(true);
    setMessage("");
    try {
      await openDashboard((await signInWithPopup(auth, new GoogleAuthProvider())).user);
    } catch (error) {
      setMessage(authErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }
  async function resetPassword() {
    if (!auth || busy) return;
    if (!email.trim()) {
      setMessage("Enter your email address first.");
      return;
    }
    setBusy(true);
    try {
      await sendPasswordResetEmail(auth, email.trim());
      setMessage(
        "If that address has an account, a password reset email will arrive shortly.",
      );
    } catch (error) {
      setMessage(authErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }
  if (!auth)
    return (
      <p className="rounded-2xl border border-[#143b33]/20 bg-white p-6">
        Sign-in is not configured yet. Please return once PrayerPath is ready.
      </p>
    );
  if (!ready) return <p role="status">Restoring your session…</p>;
  return (
    <form
      onSubmit={submit}
      className="space-y-5 rounded-2xl border border-[#143b33]/15 bg-white p-6 sm:p-8"
    >
      {user ? (
        <>
          <p>
            Signed in as <strong>{user.email}</strong>.
          </p>
          <p className="text-sm">
            Only an authorized administrator with a verified email can continue.
          </p>
        </>
      ) : (
        <>
          <button
            type="button"
            disabled={busy}
            onClick={() => void signInWithGoogle()}
            className="flex min-h-12 w-full items-center justify-center gap-3 rounded-lg border border-[#143b33]/30 px-5 py-3 font-semibold disabled:opacity-60"
          >
            <GoogleIcon />
            Sign in with Google
          </button>
          <p className="text-center text-sm text-[#143b33]/60">or</p>
          <label className="block font-semibold">
            Email
            <input
              className="mt-2 block min-h-12 w-full rounded-lg border border-[#143b33]/30 px-3"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              disabled={busy}
            />
          </label>
          <label className="block font-semibold">
            Password
            <input
              className="mt-2 block min-h-12 w-full rounded-lg border border-[#143b33]/30 px-3"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              disabled={busy}
            />
          </label>
        </>
      )}
      <p role="status" aria-live="polite" className="text-sm">
        {message}
      </p>
      <button
        type="submit"
        disabled={busy}
        className="min-h-12 w-full rounded-lg bg-[#143b33] px-5 py-3 font-semibold text-white disabled:opacity-60"
      >
        {busy ? "Please wait…" : user ? "Open administration" : "Sign in"}
      </button>
      {user ? (
        <button
          type="button"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            try {
              const response = await fetch("/api/session", {
                method: "DELETE",
              });
              if (!response.ok) throw new Error();
              await signOut(auth);
              setMessage("");
            } catch {
              setMessage("Unable to sign out. Please try again.");
            } finally {
              setBusy(false);
            }
          }}
          className="min-h-12 underline"
        >
          Use another account
        </button>
      ) : (
        <button
          type="button"
          disabled={busy}
          onClick={() => void resetPassword()}
          className="min-h-12 underline"
        >
          Forgot your password?
        </button>
      )}
    </form>
  );
}
