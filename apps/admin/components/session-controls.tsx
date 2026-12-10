"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { onIdTokenChanged, signOut } from "@prayerpath/auth";
import { useQueryClient } from "@tanstack/react-query";
import { clientAuth } from "@/lib/firebase";
import { syncAdminSession } from "@/lib/browser-session";
export function SessionControls() {
  const [auth] = useState(clientAuth);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const queries = useQueryClient();
  const router = useRouter();
  useEffect(() => {
    if (!auth) return;
    return onIdTokenChanged(auth, async (user) => {
      if (!user) {
        const response = await syncAdminSession(null).catch(() => null);
        if (response?.ok) {
          queries.clear();
          router.replace("/sign-in");
          router.refresh();
        } else setMessage("Unable to end this session. Please retry sign out.");
        return;
      }
      try {
        const response = await syncAdminSession(user);
        if (response.status === 401 || response.status === 403) {
          queries.clear();
          router.replace("/sign-in");
          router.refresh();
        } else if (!response.ok)
          setMessage(
            "Session verification is unavailable. Please try again later.",
          );
      } catch {
        setMessage("Check your connection to keep your session up to date.");
      }
    });
  }, [auth, queries, router]);
  return (
    <div>
      <button
        disabled={busy}
        className="min-h-12 rounded-lg border border-[#143b33]/30 px-5 disabled:opacity-60"
        onClick={async () => {
          setBusy(true);
          try {
            if (auth) await signOut(auth);
            const response = await syncAdminSession(null);
            if (!response.ok) throw new Error();
            queries.clear();
            router.replace("/sign-in");
            router.refresh();
          } catch {
            setMessage("Unable to sign out. Please try again.");
            setBusy(false);
          }
        }}
      >
        {busy ? "Signing out…" : "Sign out"}
      </button>
      <p role="status" className="mt-2 text-sm">
        {message}
      </p>
    </div>
  );
}
