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
            className="min-h-12 w-full rounded-lg border border-[#143b33]/30 px-5 py-3 font-semibold disabled:opacity-60"
          >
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
